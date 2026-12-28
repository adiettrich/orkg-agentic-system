"""Bounded read-only ORKG paper API, with explicit raw response handoff."""

import asyncio
import math
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from orkg_system.adapters.orkg.client import OrkgClientError, OrkgNotFoundError
from orkg_system.domain import OrkgResource, SearchQuery

_MEDIA_TYPE = "application/vnd.orkg.paper.v2+json"
_ID = re.compile(r"[A-Za-z0-9:_-]{1,256}\Z")
_DOI = re.compile(
    r"(?:10(?:\.[1-9]\d*)+/\S+|https?://(?:dx\.|www\.)?doi\.org/10(?:\.[1-9]\d*)+/\S+)\Z"
)
_MAX_BYTES = 2_000_000


class OrkgResponseError(OrkgClientError):
    """The upstream response cannot be safely interpreted.

    When available, raw holds the transient response for inspection. It is not
    persisted by the client, and may contain personal or licensed data.
    """

    raw: "RawResponse | None" = None


class OrkgRateLimitError(OrkgClientError):
    """Rate limit or server cooldown; unknown delays are represented by None."""

    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class RawResponse:
    """Transient upstream bytes and request metadata; not an archive."""

    body: bytes = field(repr=False)
    request_url: str = field(repr=False)
    retrieved_at: datetime
    content_type: str | None
    status_code: int


@dataclass(frozen=True)
class PaperResult:
    resource: OrkgResource
    raw: RawResponse


@dataclass(frozen=True)
class PaperPage:
    resources: tuple[OrkgResource, ...]
    page: int  # One-indexed for callers.
    page_size: int  # Server-reported, possibly smaller than requested.
    total_pages: int
    total_elements: int
    raw: RawResponse

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages


class _Author(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str = Field(min_length=1)


class _PublicationInfo(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    url: str | None = None


class _Paper(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    id: str = Field(min_length=1, max_length=256)
    title: str = Field(min_length=1)
    authors: list[_Author]
    identifiers: dict[str, Any] = Field(default_factory=dict)
    publication_info: _PublicationInfo


class _PageInfo(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    number: int = Field(ge=0)
    size: int = Field(ge=1)
    total_elements: int = Field(ge=0)
    total_pages: int = Field(ge=0)


class _Page(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    content: list[_Paper]
    page: _PageInfo


def _retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    value = value.strip()
    if value.isascii() and value.isdigit():
        # Ignore leading zeros before applying the safe integer conversion limit.
        seconds = value.lstrip("0") or "0"
        return float(int(seconds)) if len(seconds) <= 9 else math.inf
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            return None
        return max(0.0, (date - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def _normalize(paper: _Paper, retrieved_at: datetime) -> OrkgResource:
    if not _ID.fullmatch(paper.id) or not paper.title.strip():
        raise OrkgResponseError("ORKG paper has an invalid ID or empty title")
    if any(not author.name.strip() for author in paper.authors):
        raise OrkgResponseError("ORKG paper has an empty author name")
    dois = paper.identifiers.get("doi")
    if dois is not None and (
        not isinstance(dois, list)
        or any(not isinstance(doi, str) or not _DOI.fullmatch(doi) for doi in dois)
    ):
        raise OrkgResponseError("ORKG returned invalid DOI metadata")
    # Do not silently pick or discard potentially conflicting identifiers.
    if isinstance(dois, list) and len(dois) > 1:
        raise OrkgResponseError("ORKG paper has multiple DOIs; review required")
    doi = dois[0] if isinstance(dois, list) and len(dois) == 1 else None
    url = paper.publication_info.url
    try:
        return OrkgResource.model_validate(
            {
                "resource_id": paper.id,
                "title": paper.title,
                "authors": [author.name for author in paper.authors],
                "doi": doi,
                "source_url": url,
                "retrieved_at": retrieved_at,
            }
        )
    except ValidationError:
        raise OrkgResponseError("ORKG returned invalid paper metadata") from None


class OrkgPaperClient:
    """Experimental client. Instantiate explicitly; only GET and no credentials.

    Each operation reads exactly one page or paper, with at most max_retries + 1
    requests. Rate limiting and server cooldown apply across this instance.
    An unknown server cooldown blocks this instance permanently. Closing and
    recreating it does not establish that another request is safe; the operator
    must first resolve the server's requirements across all clients.
    """

    def __init__(
        self,
        *,
        base_url: str = "https://orkg.org",
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
        requests_per_second: float = 0.5,
        max_wait_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        parts = urlsplit(base_url)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
            or parts.path not in ("", "/")
        ):
            raise ValueError("base_url must be an HTTPS origin without credentials or path")
        if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 120:
            raise ValueError("invalid timeout")
        if type(max_retries) is not int or not 0 <= max_retries <= 10:
            raise ValueError("invalid retry count")
        if not math.isfinite(requests_per_second) or not 0 < requests_per_second <= 10:
            raise ValueError("invalid rate limit")
        if not math.isfinite(max_wait_seconds) or not 0 <= max_wait_seconds <= 300:
            raise ValueError("invalid wait budget")
        self._http = httpx.AsyncClient(
            base_url=base_url,
            transport=transport,
            timeout=timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            headers={
                "Accept": _MEDIA_TYPE,
                "Accept-Encoding": "identity",
                "User-Agent": "orkg-agentic-system/0.1 (research)",
            },
        )
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._interval = 1 / requests_per_second
        self._max_wait = max_wait_seconds
        self._next_request = 0.0
        self._server_cooldown_until: float | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> "OrkgPaperClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def get_paper(self, paper_id: str) -> PaperResult:
        if not _ID.fullmatch(paper_id):
            raise ValueError("invalid ORKG paper ID")
        raw = await self._get(f"/api/papers/{paper_id}")
        try:
            paper = _Paper.model_validate_json(raw.body)
            if paper.id != paper_id:
                raise OrkgResponseError("ORKG paper ID does not match request")
            return PaperResult(_normalize(paper, raw.retrieved_at), raw)
        except ValidationError:
            error = OrkgResponseError("invalid ORKG paper response")
            error.raw = raw
            raise error from None
        except OrkgResponseError as exc:
            exc.raw = raw
            raise

    async def search_papers(self, query: SearchQuery) -> PaperPage:
        # Pydantic models are mutable; revalidate even if the caller changed one.
        try:
            query = SearchQuery.model_validate(query.model_dump())
        except ValidationError:
            raise ValueError("invalid search query") from None
        if not query.text.strip() or query.page > 2_147_483_648:
            raise ValueError("invalid search query")
        raw = await self._get(
            "/api/papers",
            params={"title": query.text, "page": query.page - 1, "size": query.page_size},
        )
        try:
            page = _Page.model_validate_json(raw.body)
            info = page.page
            if (
                info.number != query.page - 1
                or info.size > query.page_size
                or len(page.content) > info.size
                or len(page.content) > info.total_elements
                or (info.total_pages == 0 and info.total_elements != 0)
                or (info.total_elements == 0 and (info.total_pages != 0 or page.content))
                or (info.number >= info.total_pages and page.content)
            ):
                raise OrkgResponseError("inconsistent ORKG pagination metadata")
            # Fail the whole page rather than silently dropping incomplete papers.
            resources = tuple(_normalize(paper, raw.retrieved_at) for paper in page.content)
            return PaperPage(
                resources, page.page.number + 1, page.page.size,
                page.page.total_pages, page.page.total_elements, raw,
            )
        except ValidationError:
            error = OrkgResponseError("invalid ORKG paper page")
            error.raw = raw
            raise error from None
        except OrkgResponseError as exc:
            exc.raw = raw
            raise

    async def _get(self, path: str, *, params: dict[str, Any] | None = None) -> RawResponse:
        # Serializing requests allows a 429 to set a shared cooldown before any
        # other operation on this client starts its HTTP request.
        async with self._lock:
            for attempt in range(self._max_retries + 1):
                wait = max(0.0, self._next_request - time.monotonic())
                if wait > self._max_wait:
                    remaining = (
                        max(0.0, self._server_cooldown_until - time.monotonic())
                        if self._server_cooldown_until is not None else None
                    )
                    raise OrkgRateLimitError("ORKG cooldown exceeds local wait budget", remaining)
                if wait:
                    await asyncio.sleep(wait)
                self._server_cooldown_until = None
                self._next_request = time.monotonic() + self._interval
                try:
                    async with asyncio.timeout(self._timeout):
                        async with self._http.stream("GET", path, params=params) as response:
                            status = response.status_code
                            retry_header = response.headers.get("Retry-After")
                            if status == 200:
                                encoding = response.headers.get(
                                    "Content-Encoding", "identity"
                                ).lower()
                                if encoding != "identity":
                                    raise OrkgResponseError("unsupported ORKG content encoding")
                                body = bytearray()
                                async for chunk in response.aiter_bytes():
                                    if len(body) + len(chunk) > _MAX_BYTES:
                                        raise OrkgResponseError("ORKG response too large")
                                    body.extend(chunk)
                                return RawResponse(
                                    bytes(body), str(response.request.url), datetime.now(UTC),
                                    response.headers.get("Content-Type"), status,
                                )
                except (httpx.TimeoutException, httpx.TransportError, TimeoutError):
                    if attempt == self._max_retries:
                        raise OrkgClientError("ORKG transport failed") from None
                    self._next_request = max(self._next_request, time.monotonic() + 2**attempt)
                    continue
                if status == 404 and path != "/api/papers":
                    raise OrkgNotFoundError("ORKG paper not found")
                if status == 429 or status in (500, 502, 503, 504):
                    server_delay = _retry_after(retry_header)
                    # Unknown cooldowns must not become an implicit one-second retry.
                    if (retry_header is not None and server_delay is None) or (
                        status in (429, 503) and server_delay is None
                    ) or (server_delay is not None and not math.isfinite(server_delay)):
                        self._next_request = math.inf
                        self._server_cooldown_until = None
                        raise OrkgRateLimitError(f"ORKG returned HTTP {status}; cooldown unknown")
                    delay = max(float(2**attempt), server_delay or 0.0)
                    now = time.monotonic()
                    self._next_request = max(self._next_request, now + delay)
                    self._server_cooldown_until = (
                        now + server_delay if server_delay is not None else None
                    )
                    if delay > self._max_wait:
                        raise OrkgRateLimitError(
                            "ORKG retry delay exceeds local wait budget", server_delay
                        )
                    if attempt < self._max_retries:
                        continue
                    if status in (429, 503) or server_delay is not None:
                        raise OrkgRateLimitError(f"ORKG returned HTTP {status}", server_delay)
                raise OrkgClientError(f"ORKG returned HTTP {status}")
        raise OrkgClientError("ORKG retry budget exhausted")  # defensive
