"""Explicit, bounded arXiv metadata search; no model calls or persistence."""

from __future__ import annotations

import asyncio
import math
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx

_ATOM = "{http://www.w3.org/2005/Atom}"
_OPEN = "{http://a9.com/-/spec/opensearch/1.1/}"
_ARXIV = "{http://arxiv.org/schemas/atom}"
_MAX_BYTES = 2_000_000
_IDENTIFIER = re.compile(
    r"(?P<base>\d{4}\.\d{4,5}|[a-z][a-z0-9-]*(?:\.[A-Z]{2})?/\d{7})"
    r"(?P<version>v[1-9]\d*)?\Z", re.ASCII
)


class ArxivError(Exception):
    """A request or response failed without exposing upstream data in the message."""


class ArxivResponseError(ArxivError):
    """Invalid, incomplete or unsafe response; no partial page is returned."""


class ArxivRateLimitError(ArxivError):
    """Rate limit or server cooldown; unknown delays are represented by None."""

    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class ArxivPaper:
    arxiv_id: str
    version: str | None
    title: str
    abstract: str = field(repr=False)
    authors: tuple[str, ...] = field(repr=False)
    doi: str | None
    published: datetime
    updated: datetime
    abstract_url: str
    retrieved_at: datetime


@dataclass(frozen=True)
class ArxivPage:
    papers: tuple[ArxivPaper, ...]
    total_results: int
    start_index: int
    items_per_page: int
    retrieved_at: datetime
    raw_body: bytes = field(repr=False)

    @property
    def has_next(self) -> bool:
        return self.start_index + len(self.papers) < self.total_results


def _delay(value: str | None) -> float | None:
    if value is None:
        return None
    value = value.strip()
    if value.isascii() and value.isdigit():
        value = value.lstrip("0") or "0"
        return float(int(value)) if len(value) <= 9 else math.inf
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            return None
        return max(0.0, (date - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def _text(element: ET.Element, tag: str) -> str:
    nodes = element.findall(tag)
    if len(nodes) != 1 or len(nodes[0]):
        raise ArxivResponseError("invalid arXiv metadata")
    text = (nodes[0].text or "").strip()
    if not text:
        raise ArxivResponseError("invalid arXiv metadata")
    return text


def _number(element: ET.Element, tag: str) -> int:
    text = _text(element, tag)
    if not text.isascii() or not text.isdigit() or len(text) > 12:
        raise ArxivResponseError("invalid arXiv pagination")
    return int(text)


def _timestamp(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError
        return result
    except ValueError:
        raise ArxivResponseError("invalid arXiv timestamp") from None


def _identifier(url: str) -> tuple[str, str | None]:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ArxivResponseError("invalid arXiv identifier") from None
    if (
        parts.scheme not in ("http", "https")
        or parts.netloc != "arxiv.org"
        or not parts.path.startswith("/abs/")
        or parts.query or parts.fragment
    ):
        raise ArxivResponseError("invalid arXiv identifier")
    match = _IDENTIFIER.fullmatch(parts.path.removeprefix("/abs/"))
    if match is None:
        raise ArxivResponseError("invalid arXiv identifier")
    base = match.group("base")
    if "/" in base:
        date_sequence = base.split("/", 1)[1]
        date, sequence = date_sequence[:4], date_sequence[4:]
        year = int(date[:2])
        valid_date = 9107 <= int(date) <= 9912 if year >= 91 else 1 <= int(date) <= 703
    else:
        date, sequence = base.split(".")
        year = int(date[:2])
        valid_date = year < 7 or int(date) >= 704
        valid_date = valid_date and len(sequence) == (4 if 7 <= year < 15 else 5)
    if not valid_date or not 1 <= int(date[2:]) <= 12 or int(sequence) == 0:
        raise ArxivResponseError("invalid arXiv identifier")
    return base, match.group("version")


def _paper(entry: ET.Element, retrieved_at: datetime) -> ArxivPaper:
    base_id, version = _identifier(_text(entry, _ATOM + "id"))
    links = [link for link in entry.findall(_ATOM + "link") if link.get("rel") == "alternate"]
    if len(links) > 1:
        raise ArxivResponseError("multiple arXiv alternate links")
    if links:
        link_id, link_version = _identifier(links[0].get("href", ""))
        if link_id != base_id or (version and link_version and version != link_version):
            raise ArxivResponseError("conflicting arXiv identifiers")
        version = version or link_version
    identifier = base_id + (version or "")
    authors = tuple(_text(author, _ATOM + "name") for author in entry.findall(_ATOM + "author"))
    if not authors:
        raise ArxivResponseError("missing arXiv author")
    dois = entry.findall(_ARXIV + "doi")
    if len(dois) > 1:
        raise ArxivResponseError("multiple arXiv DOIs")
    doi = _text(entry, _ARXIV + "doi") if dois else None
    if doi is not None and (
        not doi.startswith("10.") or "/" not in doi or any(c.isspace() for c in doi)
    ):
        raise ArxivResponseError("invalid arXiv DOI")
    return ArxivPaper(
        arxiv_id=base_id,
        version=version,
        title=_text(entry, _ATOM + "title"),
        abstract=_text(entry, _ATOM + "summary"),
        authors=authors,
        doi=doi,
        published=_timestamp(_text(entry, _ATOM + "published")),
        updated=_timestamp(_text(entry, _ATOM + "updated")),
        abstract_url=f"https://arxiv.org/abs/{identifier}",
        retrieved_at=retrieved_at,
    )


def _parse(body: bytes, retrieved_at: datetime, requested: int) -> ArxivPage:
    try:
        xml = body.decode("utf-8")
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml, re.IGNORECASE):
            raise ArxivResponseError("arXiv XML declarations are not allowed")
        feed = ET.fromstring(xml)
    except (UnicodeDecodeError, ET.ParseError, ValueError):
        raise ArxivResponseError("invalid arXiv XML") from None
    if feed.tag != _ATOM + "feed":
        raise ArxivResponseError("invalid arXiv feed")
    total = _number(feed, _OPEN + "totalResults")
    start = _number(feed, _OPEN + "startIndex")
    size = _number(feed, _OPEN + "itemsPerPage")
    entries = feed.findall(_ATOM + "entry")
    if (
        start != 0 or size > requested or len(entries) != min(size, total)
        or (size == 0 and total > 0)
    ):
        raise ArxivResponseError("inconsistent arXiv pagination")
    # Error entries lack a valid abstract-page ID and are rejected as an invalid page.
    papers = tuple(_paper(entry, retrieved_at) for entry in entries)
    if len({(paper.arxiv_id, paper.version) for paper in papers}) != len(papers):
        raise ArxivResponseError("duplicate arXiv identifiers")
    return ArxivPage(papers, total, start, size, retrieved_at, body)


class ArxivClient:
    """Single-page search. Per-instance serialization is not a global rate limiter.

    An unknown server cooldown blocks this instance permanently. Closing and
    recreating it does not establish that another request is safe; the operator
    must first resolve the server's requirements across all clients.
    """

    def __init__(
        self,
        *,
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
        max_wait_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 120:
            raise ValueError("invalid timeout")
        if type(max_retries) is not int or not 0 <= max_retries <= 3:
            raise ValueError("invalid retry count")
        if not math.isfinite(max_wait_seconds) or not 0 <= max_wait_seconds <= 300:
            raise ValueError("invalid wait budget")
        self._http = httpx.AsyncClient(
            base_url="https://export.arxiv.org",
            transport=transport,
            timeout=timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept": "application/atom+xml", "Accept-Encoding": "identity",
                     "User-Agent": "orkg-agentic-system/0.1 (research)"},
        )
        self._timeout = timeout_seconds
        self._retries = max_retries
        self._max_wait = max_wait_seconds
        self._next_request = 0.0
        self._server_cooldown_until: float | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> ArxivClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def search_papers(self, phrase: str, *, limit: int = 20) -> ArxivPage:
        """Find a literal phrase in title or abstract, returning the first page only."""
        if not isinstance(phrase, str):
            raise ValueError("invalid search phrase")
        phrase = " ".join(phrase.split())
        if not phrase or len(phrase) > 200 or not re.fullmatch(r"[\w -]+", phrase):
            raise ValueError("invalid search phrase")
        if not any(char.isalnum() for char in phrase):
            raise ValueError("invalid search phrase")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("invalid page limit")
        params = {"search_query": f'(ti:"{phrase}" OR abs:"{phrase}")',
                  "start": "0", "max_results": str(limit),
                  "sortBy": "submittedDate", "sortOrder": "descending"}
        body, retrieved_at = await self._get(params)
        return _parse(body, retrieved_at, limit)

    async def _get(self, params: dict[str, str]) -> tuple[bytes, datetime]:
        async with self._lock:
            for attempt in range(self._retries + 1):
                wait = max(0.0, self._next_request - time.monotonic())
                if wait > self._max_wait:
                    remaining = (
                        max(0.0, self._server_cooldown_until - time.monotonic())
                        if self._server_cooldown_until is not None else None
                    )
                    raise ArxivRateLimitError("arXiv cooldown exceeds local wait budget", remaining)
                if wait:
                    await asyncio.sleep(wait)
                self._server_cooldown_until = None
                self._next_request = time.monotonic() + 3.0
                try:
                    async with asyncio.timeout(self._timeout):
                        async with self._http.stream(
                            "GET", "/api/query", params=params
                        ) as response:
                            status = response.status_code
                            retry_after = response.headers.get("Retry-After")
                            if status == 200:
                                encoding = response.headers.get(
                                    "Content-Encoding", "identity"
                                ).lower()
                                if encoding != "identity":
                                    raise ArxivResponseError("unsupported arXiv content encoding")
                                body = bytearray()
                                async for chunk in response.aiter_bytes():
                                    if len(body) + len(chunk) > _MAX_BYTES:
                                        raise ArxivResponseError("arXiv response too large")
                                    body.extend(chunk)
                                return bytes(body), datetime.now(UTC)
                except (httpx.TimeoutException, httpx.TransportError, TimeoutError):
                    if attempt == self._retries:
                        raise ArxivError("arXiv transport failed") from None
                    self._next_request = max(self._next_request, time.monotonic() + 2**attempt)
                    continue
                if status == 429 or status in (500, 502, 503, 504):
                    server_delay = _delay(retry_after)
                    # Unknown cooldowns must not become an implicit one-second retry.
                    if (retry_after is not None and server_delay is None) or (
                        status in (429, 503) and server_delay is None
                    ) or (server_delay is not None and not math.isfinite(server_delay)):
                        self._next_request = math.inf
                        self._server_cooldown_until = None
                        raise ArxivRateLimitError(f"arXiv returned HTTP {status}; cooldown unknown")
                    delay = max(float(2**attempt), server_delay or 0.0)
                    now = time.monotonic()
                    self._next_request = max(self._next_request, now + delay)
                    self._server_cooldown_until = (
                        now + server_delay if server_delay is not None else None
                    )
                    if delay > self._max_wait:
                        raise ArxivRateLimitError(
                            "arXiv retry delay exceeds local wait budget", server_delay
                        )
                    if attempt < self._retries:
                        continue
                    if status in (429, 503) or server_delay is not None:
                        raise ArxivRateLimitError(f"arXiv returned HTTP {status}", server_delay)
                raise ArxivError(f"arXiv returned HTTP {status}")
        raise ArxivError("arXiv retry budget exhausted")
