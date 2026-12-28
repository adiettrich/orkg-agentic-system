"""Experimental, explicit keyless OpenAlex work search; no model or persistence.

One first page, ordered by publication_date descending, is returned. The raw
``search`` parameter is a simple user-entered term string, not an exact-phrase
search: OpenAlex searches titles, abstracts, indexed full text and keywords.
No full text is fetched. Abstracts are reconstructed by joining indexed tokens
with spaces; original whitespace and formatting cannot be recovered. Returned
metadata is untrusted. Raw bytes exist only on a successful page, in memory.

The lock and one-second spacing apply per instance only, not across processes,
clients or a shared network budget. An unknown 429/503 cooldown permanently
blocks this instance. Retry-After is not persisted across clients or runs:
operators must resolve unknown cooldowns and coordinate them themselves. No daily
budget is tracked. The free keyless budget is shared by the network. API terms, limits and
pricing can change; live compatibility and content rights require independent
review. Strict validation may reject a whole page.
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import time
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Literal
from unicodedata import category
from urllib.parse import unquote_to_bytes

import httpx

_MAX_BYTES = 2_000_000
_MAX_ABSTRACT_TOKENS = 50_000
_MAX_ABSTRACT_CHARS = 200_000
_ID = re.compile(r"https://openalex\.org/(W[1-9][0-9]{0,19})\Z", re.ASCII)
_DOI_PREFIX = re.compile(r"10\.[0-9]{4,9}/", re.ASCII)
_DOI_PATH_ASCII = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
                            "0123456789-._~!$&'()*+,;=:@/")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z", re.ASCII)
_SEARCH = re.compile(r"[\w]+(?:[ -][\w]+)*\Z", re.UNICODE)


class OpenAlexError(Exception):
    """A sanitized OpenAlex transport or HTTP failure."""


class OpenAlexResponseError(OpenAlexError):
    """Invalid or incomplete page; no partial response is returned."""


class OpenAlexRateLimitError(OpenAlexError):
    """Rate limit or server cooldown; unknown delays are represented by None."""

    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class OpenAlexWork:
    openalex_id: str
    source_url: str
    title: str | None
    doi: str | None
    publication_date: date | None
    publication_date_precision: Literal["day", "month", "year"] | None
    retrieved_at: datetime
    abstract: str | None = field(default=None, repr=False)
    authors: tuple[str | None, ...] | None = field(default=None, repr=False)
    authors_truncated: bool | None = None
    publication_year: int | None = None


@dataclass(frozen=True)
class OpenAlexPage:
    works: tuple[OpenAlexWork, ...]
    total_results: int
    page: int
    per_page: int
    search_phrase: str
    retrieved_at: datetime
    raw_body: bytes = field(repr=False)
    source: Literal["OpenAlex"] = "OpenAlex"
    source_order: Literal["publication_date:desc"] = "publication_date:desc"
    search_field: Literal["title_abstract_fulltext_keywords"] = "title_abstract_fulltext_keywords"

    @property
    def has_next(self) -> bool:
        return len(self.works) < self.total_results


def _delay(value: str | None) -> float | None:
    if value is None:
        return None
    value = value.strip()
    if value.isascii() and value.isdigit():
        value = value.lstrip("0") or "0"
        return float(int(value)) if len(value) <= 9 else math.inf
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            return None
        return max(0.0, (parsed - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError("invalid JSON constant")


def _unsafe_text(value: str) -> bool:
    return any(category(char) in ("Cc", "Cs") for char in value)


def _doi(value: Any) -> str | None:
    """Decode one validated DOI URL path to an identifier, not a reusable URL.

    Consumers must percent-encode the identifier when constructing a resolver URL.
    Reject URL components, malformed escapes, controls, whitespace and embedded URLs.
    """
    if value is None:
        return None
    prefix = "https://doi.org/"
    if not isinstance(value, str) or not value.startswith(prefix) or len(value) > 2048:
        raise OpenAlexResponseError("invalid OpenAlex DOI")
    path = value[len(prefix):]
    for index, char in enumerate(path):
        if char == "%":
            if not re.fullmatch(r"[0-9A-Fa-f]{2}", path[index + 1:index + 3]):
                raise OpenAlexResponseError("invalid OpenAlex DOI")
        elif ord(char) < 128 and char not in _DOI_PATH_ASCII:
            # Hex digits after an escape are part of the permitted ASCII set.
            raise OpenAlexResponseError("invalid OpenAlex DOI")
    try:
        doi = unquote_to_bytes(path).decode("utf-8", errors="strict")
    except UnicodeError:
        raise OpenAlexResponseError("invalid OpenAlex DOI") from None
    match = _DOI_PREFIX.match(doi)
    if (
        match is None or match.end() == len(doi)
        or any(c.isspace() or category(c).startswith("C") for c in doi)
        or "\\" in doi or "://" in doi
    ):
        raise OpenAlexResponseError("invalid OpenAlex DOI")
    return doi


def _abstract(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, dict) or not value or len(value) > _MAX_ABSTRACT_TOKENS:
        raise OpenAlexResponseError("invalid OpenAlex abstract index")
    positions: dict[int, str] = {}
    chars = 0
    for token, indexes in value.items():
        if (
            not isinstance(token, str) or not token or len(token) > 10_000
            or _unsafe_text(token) or any(c.isspace() for c in token)
            or not isinstance(indexes, list) or not indexes
        ):
            raise OpenAlexResponseError("invalid OpenAlex abstract index")
        if len(indexes) > _MAX_ABSTRACT_TOKENS - len(positions):
            raise OpenAlexResponseError("invalid OpenAlex abstract index")
        for index in indexes:
            if type(index) is not int or not 0 <= index < _MAX_ABSTRACT_TOKENS:
                raise OpenAlexResponseError("invalid OpenAlex abstract index")
            if index in positions:
                raise OpenAlexResponseError("invalid OpenAlex abstract index")
            positions[index] = token
            chars += len(token) + 1
            if chars > _MAX_ABSTRACT_CHARS:
                raise OpenAlexResponseError("invalid OpenAlex abstract index")
    if max(positions) != len(positions) - 1:
        raise OpenAlexResponseError("invalid OpenAlex abstract index")
    return " ".join(positions[i] for i in range(len(positions)))


def _optional_text(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise OpenAlexResponseError("invalid OpenAlex metadata")
    if _unsafe_text(value):
        raise OpenAlexResponseError("invalid OpenAlex metadata")
    return value


def _work(value: Any, retrieved_at: datetime) -> OpenAlexWork:
    if not isinstance(value, dict):
        raise OpenAlexResponseError("invalid OpenAlex work")
    raw_id = value.get("id")
    match = _ID.fullmatch(raw_id) if isinstance(raw_id, str) else None
    if match is None or not isinstance(raw_id, str):
        raise OpenAlexResponseError("invalid OpenAlex identifier")
    identifier = match.group(1)
    doi = _doi(value.get("doi"))
    raw_date = value.get("publication_date")
    published = None
    if raw_date is not None:
        if not isinstance(raw_date, str) or not _DATE.fullmatch(raw_date):
            raise OpenAlexResponseError("invalid OpenAlex publication date")
        with suppress(ValueError):
            published = date.fromisoformat(raw_date)
        if published is None:
            raise OpenAlexResponseError("invalid OpenAlex publication date")
    year = value.get("publication_year")
    if year is not None and (
        type(year) is not int or not 1 <= year <= 9999
        or (published is not None and year != published.year)
    ):
        raise OpenAlexResponseError("invalid OpenAlex publication year")
    precision = value.get("publication_date_precision")
    if precision is not None and precision not in ("day", "month", "year"):
        raise OpenAlexResponseError("invalid OpenAlex publication precision")
    if precision is not None and (
        published is None or (precision in ("month", "year") and published.day != 1)
        or (precision == "year" and published.month != 1)
    ):
        raise OpenAlexResponseError("invalid OpenAlex publication precision")
    authorships = value.get("authorships")
    authors: tuple[str | None, ...] | None = None
    if authorships is not None:
        if not isinstance(authorships, list) or len(authorships) > 100:
            raise OpenAlexResponseError("invalid OpenAlex authorships")
        names: list[str | None] = []
        for authorship in authorships:
            if not isinstance(authorship, dict) or not isinstance(authorship.get("author"), dict):
                raise OpenAlexResponseError("invalid OpenAlex authorships")
            names.append(_optional_text(authorship["author"].get("display_name"), 4096))
        authors = tuple(names)
    truncated = value.get("is_authors_truncated")
    if truncated is not None and type(truncated) is not bool:
        raise OpenAlexResponseError("invalid OpenAlex authorships")
    return OpenAlexWork(
        openalex_id=identifier, source_url=raw_id, title=_optional_text(value.get("title"), 10000),
        doi=doi, publication_date=published, publication_date_precision=precision,
        publication_year=year,
        retrieved_at=retrieved_at, abstract=_abstract(value.get("abstract_inverted_index")),
        authors=authors, authors_truncated=truncated,
    )


def _parse(body: bytes, retrieved_at: datetime, requested: int, phrase: str) -> OpenAlexPage:
    try:
        payload = json.loads(
            body.decode("utf-8"), object_pairs_hook=_object, parse_constant=_invalid_constant
        )
    except (UnicodeDecodeError, ValueError, RecursionError):
        payload = None
    if payload is None:
        raise OpenAlexResponseError("invalid OpenAlex JSON")
    if not isinstance(payload, dict) or not isinstance(payload.get("meta"), dict):
        raise OpenAlexResponseError("invalid OpenAlex pagination")
    meta = payload["meta"]
    timed_out = meta.get("timed_out", False)
    if type(timed_out) is not bool or timed_out:
        raise OpenAlexResponseError("incomplete OpenAlex search")
    total, page, per_page = meta.get("count"), meta.get("page"), meta.get("per_page")
    results = payload.get("results")
    if (
        type(total) is not int or total < 0 or total > 10**15
        or type(page) is not int or page != 1
        or type(per_page) is not int or per_page != requested
        or not isinstance(results, list) or len(results) != min(total, requested)
    ):
        raise OpenAlexResponseError("invalid OpenAlex pagination")
    works = tuple(_work(item, retrieved_at) for item in results)
    if len({work.openalex_id for work in works}) != len(works):
        raise OpenAlexResponseError("duplicate OpenAlex identifiers")
    return OpenAlexPage(works, total, page, per_page, phrase, retrieved_at, body)


class OpenAlexClient:
    """Explicit GET-only client with bounded retries and per-instance rate limiting."""

    def __init__(
        self, *, timeout_seconds: float = 15.0, max_retries: int = 0,
        max_wait_seconds: float = 30.0, transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 120:
            raise ValueError("invalid timeout")
        if type(max_retries) is not int or not 0 <= max_retries <= 2:
            raise ValueError("invalid retry count")
        if not math.isfinite(max_wait_seconds) or not 0 <= max_wait_seconds <= 300:
            raise ValueError("invalid wait budget")
        self._http = httpx.AsyncClient(
            base_url="https://api.openalex.org", transport=transport, timeout=timeout_seconds,
            follow_redirects=False, trust_env=False,
            headers={"Accept": "application/json", "Accept-Encoding": "identity",
                     "User-Agent": "orkg-agentic-system/0.1 (research)"},
        )
        self._timeout = timeout_seconds
        self._retries = max_retries
        self._max_wait = max_wait_seconds
        self._next_request = 0.0
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> OpenAlexClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def search_works(self, phrase: str, *, limit: int = 5) -> OpenAlexPage:
        """Search a simple term string, without interpreting it as a literal phrase."""
        if not isinstance(phrase, str) or len(phrase) > 200:
            raise ValueError("invalid search phrase")
        if any((ord(c) < 32 and c not in " \t\n\r") or ord(c) == 127 for c in phrase):
            raise ValueError("invalid search phrase")
        phrase = " ".join(phrase.split())
        if not _SEARCH.fullmatch(phrase) or not any(c.isalnum() for c in phrase):
            raise ValueError("invalid search phrase")
        if any(word in {"AND", "OR", "NOT"} for word in re.split(r"[ -]", phrase)):
            raise ValueError("invalid search phrase")
        if type(limit) is not int or not 1 <= limit <= 5:
            raise ValueError("invalid page limit")
        params = {"search": phrase, "per_page": str(limit), "page": "1",
                  "sort": "publication_date:desc"}
        body, retrieved_at = await self._get(params)
        return _parse(body, retrieved_at, limit, phrase)

    async def _get(self, params: dict[str, str]) -> tuple[bytes, datetime]:
        async with self._lock:
            for attempt in range(self._retries + 1):
                wait = max(0.0, self._next_request - time.monotonic())
                if wait > self._max_wait:
                    raise OpenAlexRateLimitError("OpenAlex cooldown exceeds wait budget")
                if wait:
                    await asyncio.sleep(wait)
                self._next_request = time.monotonic() + 1.0
                # Do not send upstream Set-Cookie values on a subsequent request.
                self._http.cookies.clear()
                try:
                    async with asyncio.timeout(self._timeout):
                        async with self._http.stream("GET", "/works", params=params) as response:
                            status = response.status_code
                            retry_after = response.headers.get("Retry-After")
                            if status == 200:
                                encoding = response.headers.get("Content-Encoding", "identity")
                                if encoding.strip().lower() != "identity":
                                    raise OpenAlexResponseError("unsupported OpenAlex encoding")
                                body = bytearray()
                                # Encoding was checked before httpx can decode a streamed body.
                                async for chunk in response.aiter_bytes():
                                    if len(body) + len(chunk) > _MAX_BYTES:
                                        raise OpenAlexResponseError("OpenAlex response too large")
                                    body.extend(chunk)
                                return bytes(body), datetime.now(UTC)
                except (httpx.HTTPError, httpx.StreamError, TimeoutError):
                    status = None
                if status is None:
                    if attempt == self._retries:
                        raise OpenAlexError("OpenAlex transport failed")
                    self._next_request = max(self._next_request, time.monotonic() + 2**attempt)
                    continue
                if status == 429 or status in (500, 502, 503, 504):
                    server_delay = _delay(retry_after)
                    # An unknown server cooldown cannot be replaced by local backoff.
                    if (retry_after is not None and server_delay is None) or (
                        status in (429, 503) and server_delay is None
                    ) or (
                        status in (429, 503) and server_delay is not None
                        and not math.isfinite(server_delay)
                    ):
                        self._next_request = math.inf
                        raise OpenAlexRateLimitError(
                            f"OpenAlex returned HTTP {status}; cooldown unknown"
                        )
                    delay = max(float(2**attempt), server_delay or 0.0)
                    self._next_request = max(self._next_request, time.monotonic() + delay)
                    if delay > self._max_wait:
                        raise OpenAlexRateLimitError(
                            "OpenAlex cooldown exceeds wait budget", server_delay
                        )
                    if attempt < self._retries:
                        continue
                    if status in (429, 503) or server_delay is not None:
                        raise OpenAlexRateLimitError(
                            "OpenAlex requests a cooldown", server_delay
                        )
                raise OpenAlexError(f"OpenAlex returned HTTP {status}")
        raise OpenAlexError("OpenAlex retry budget exhausted")
