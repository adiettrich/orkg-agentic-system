import asyncio
import traceback
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from typing import Any

import httpx
import pytest

from orkg_system.adapters.orkg.client import OrkgClientError, OrkgNotFoundError
from orkg_system.adapters.orkg.papers import (
    OrkgPaperClient,
    OrkgRateLimitError,
    OrkgResponseError,
    _retry_after,
)
from orkg_system.domain import SearchQuery


def paper(**overrides: Any) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": "R123",
        "title": "Knowledge graph paper",
        "authors": [{"name": "Ada Lovelace"}],
        "identifiers": {"doi": ["10.1000/example"]},
        "publication_info": {"url": "https://example.org/paper"},
    }
    result.update(overrides)
    return result


def page(content: list[Any], number: int = 0, size: int = 1, total: int = 3) -> dict[str, Any]:
    return {
        "content": content,
        "page": {"number": number, "size": size, "total_elements": total, "total_pages": total},
    }


def client(handler: Callable[[httpx.Request], httpx.Response], **kwargs: Any) -> OrkgPaperClient:
    return OrkgPaperClient(transport=httpx.MockTransport(handler), **kwargs)


async def test_search_maps_page_and_metadata_and_passes_raw_response() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=page([paper()], number=1, total=3))

    async with client(handler) as adapter:
        result = await adapter.search_papers(SearchQuery(text="graph & LLM", page=2, page_size=5))

    assert len(requests) == 1
    assert requests[0].method == "GET"
    assert requests[0].url.path == "/api/papers"
    assert dict(requests[0].url.params) == {"title": "graph & LLM", "page": "1", "size": "5"}
    assert requests[0].headers["accept"] == "application/vnd.orkg.paper.v2+json"
    assert "authorization" not in requests[0].headers
    assert result.page == 2 and result.page_size == 1 and result.has_next
    assert result.total_elements == 3 and result.total_pages == 3
    resource = result.resources[0]
    assert resource.resource_id == "R123" and resource.title == "Knowledge graph paper"
    assert resource.authors == ["Ada Lovelace"] and resource.doi == "10.1000/example"
    assert str(resource.source_url) == "https://example.org/paper"
    assert resource.abstract is None and resource.raw_payload_sha256 is None
    assert result.raw.body and result.raw.request_url == str(requests[0].url)
    assert result.raw.retrieved_at.tzinfo is not None and result.raw.status_code == 200


async def test_get_paper_and_missing_optional_metadata() -> None:
    data = paper(authors=[], identifiers={}, publication_info={})
    async with client(lambda _: httpx.Response(200, json=data)) as adapter:
        result = await adapter.get_paper("R123")
    assert result.resource.resource_id == "R123"
    assert result.resource.doi is None and result.resource.source_url is None
    assert result.resource.authors == [] and result.resource.abstract is None


@pytest.mark.parametrize("bad_id", ["", "../x", "R123/x", "R?x", " R1", "R#1"])
async def test_invalid_id_is_rejected_before_network(bad_id: str) -> None:
    def no_request(_: httpx.Request) -> httpx.Response:
        raise AssertionError("must not call transport")

    async with client(no_request) as adapter:
        with pytest.raises(ValueError):
            await adapter.get_paper(bad_id)


async def test_blank_search_rejected_before_network() -> None:
    async with client(lambda _: pytest.fail("must not call transport")) as adapter:
        with pytest.raises(ValueError):
            await adapter.search_papers(SearchQuery(text="   "))


@pytest.mark.parametrize("status", [400, 401, 403, 301])
async def test_non_retryable_status_and_redirect(status: int) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, headers={"Location": "https://example.org/evil"})

    async with client(handler) as adapter:
        with pytest.raises(OrkgClientError, match=f"HTTP {status}"):
            await adapter.get_paper("R123")
    assert len(requests) == 1


async def test_not_found() -> None:
    async with client(lambda _: httpx.Response(404)) as adapter:
        with pytest.raises(OrkgNotFoundError):
            await adapter.get_paper("R123")


@pytest.mark.parametrize("bad", [
    paper(title=""), paper(title="   "), paper(id="../../bad"), paper(authors=[{"name": " "}]),
    paper(identifiers={"doi": ["10.1/a", "10.1/b"]}),
    paper(identifiers={"doi": "10.1/a"}), paper(publication_info={"url": "bad"}),
])
async def test_invalid_paper_fails_entire_page_with_transient_raw(bad: dict[str, Any]) -> None:
    async with client(lambda _: httpx.Response(200, json=page([bad]))) as adapter:
        with pytest.raises(OrkgResponseError) as exc:
            await adapter.search_papers(SearchQuery(text="graph"))
    assert exc.value.raw is not None and exc.value.raw.body


async def test_invalid_json_and_pagination() -> None:
    async with client(lambda _: httpx.Response(200, text="bad json")) as adapter:
        with pytest.raises(OrkgResponseError) as exc:
            await adapter.get_paper("R123")
        assert exc.value.raw is not None
    async with client(lambda _: httpx.Response(200, json=page([], number=2))) as adapter:
        with pytest.raises(OrkgResponseError):
            await adapter.search_papers(SearchQuery(text="graph"))


async def test_traceback_does_not_expose_untrusted_response() -> None:
    secret = "sensitive-untrusted-payload"
    data = paper(title=secret, authors=7)
    async with client(lambda _: httpx.Response(200, json=data)) as adapter:
        with pytest.raises(OrkgResponseError) as exc:
            await adapter.get_paper("R123")
    assert exc.value.raw is not None and secret.encode() in exc.value.raw.body
    assert secret not in "".join(traceback.format_exception(exc.value))


async def test_mutated_query_is_revalidated_before_network() -> None:
    query = SearchQuery(text="graph")
    query.page_size = 10000
    async with client(lambda _: pytest.fail("must not call transport")) as adapter:
        with pytest.raises(ValueError, match="invalid search query"):
            await adapter.search_papers(query)


async def test_wrong_single_paper_id() -> None:
    async with client(lambda _: httpx.Response(200, json=paper(id="R456"))) as adapter:
        with pytest.raises(OrkgResponseError):
            await adapter.get_paper("R123")


async def test_retry_count_and_timeout() -> None:
    requests = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        raise httpx.ReadTimeout("timeout", request=request)

    async with client(handler, max_retries=2, requests_per_second=10) as adapter:
        with pytest.raises(OrkgClientError, match="transport"):
            await adapter.get_paper("R123")
    assert requests == 3


@pytest.mark.parametrize("status", [500, 502, 504])
async def test_temporary_error_is_retried(status: int) -> None:
    requests = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(status) if requests == 1 else httpx.Response(200, json=paper())

    async with client(handler, requests_per_second=10) as adapter:
        assert (await adapter.get_paper("R123")).resource.resource_id == "R123"
    assert requests == 2


@pytest.mark.parametrize(
    "header",
    ["120", "9999999999999999999999", format_datetime(datetime.now(UTC) + timedelta(minutes=5))],
)
async def test_retry_after_over_budget_never_retries(header: str) -> None:
    requests = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(429, headers={"Retry-After": header})

    async with client(handler, max_wait_seconds=2) as adapter:
        with pytest.raises(OrkgRateLimitError):
            await adapter.get_paper("R123")
        with pytest.raises(OrkgRateLimitError):
            await adapter.get_paper("R123")
    assert requests == 1


async def test_concurrent_operations_and_retries_obey_same_rate() -> None:
    times: list[float] = []
    loop = asyncio.get_running_loop()

    def handler(_: httpx.Request) -> httpx.Response:
        times.append(loop.time())
        return httpx.Response(200, json=paper())

    async with client(handler, requests_per_second=10) as adapter:
        await asyncio.gather(adapter.get_paper("R123"), adapter.get_paper("R123"))
    assert len(times) == 2 and times[1] - times[0] >= 0.09


async def test_response_size_is_bounded() -> None:
    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield b"x" * 1_000_000
            yield b"x" * 1_000_001

    async with client(lambda _: httpx.Response(200, stream=Stream())) as adapter:
        with pytest.raises(OrkgResponseError, match="too large"):
            await adapter.get_paper("R123")


async def test_compressed_response_is_not_decoded() -> None:
    response = httpx.Response(200, headers={"Content-Encoding": "gzip"})
    async with client(lambda _: response) as adapter:
        with pytest.raises(OrkgResponseError, match="encoding"):
            await adapter.get_paper("R123")


@pytest.mark.parametrize(
    ("header", "expected"),
    [("0000000001", 1.0), ("0" * 5000, 0.0), ("0" * 5000 + "42", 42.0)],
)
def test_retry_after_leading_zeroes(header: str, expected: float) -> None:
    assert _retry_after(header) == expected


@pytest.mark.parametrize("status", [429, 503])
async def test_retry_after_short_delay_is_respected(status: int) -> None:
    times: list[float] = []
    loop = asyncio.get_running_loop()

    def handler(_: httpx.Request) -> httpx.Response:
        times.append(loop.time())
        if len(times) == 1:
            return httpx.Response(status, headers={"Retry-After": "0000000001"})
        return httpx.Response(200, json=paper())

    async with client(handler, requests_per_second=10) as adapter:
        await adapter.get_paper("R123")
    assert len(times) == 2 and times[1] - times[0] >= 0.95


@pytest.mark.parametrize("status", [429, 503])
async def test_final_rate_limit_preserves_cooldown(status: int) -> None:
    requests = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(status, headers={"Retry-After": "120"})

    async with client(handler, max_retries=2, max_wait_seconds=2) as adapter:
        with pytest.raises(OrkgRateLimitError) as first:
            await adapter.get_paper("R123")
        assert first.value.retry_after_seconds == 120
        with pytest.raises(OrkgRateLimitError) as second:
            await adapter.get_paper("R123")
        assert second.value.retry_after_seconds is not None
        assert 119 <= second.value.retry_after_seconds <= 120
    assert requests == 1


@pytest.mark.parametrize("status", [429, 503, 500, 502, 504])
@pytest.mark.parametrize(("header", "expected"), [
    ("0", 0.0), ("5", 5.0), ("9" * 30, None), ("malformed-SECRET", None),
    ("Wed, 01 Jan 2020 00:00:00 GMT", 0.0),
])
async def test_zero_retry_propagates_sanitized_cooldown(
    status: int, header: str, expected: float | None,
) -> None:
    requests = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(status, headers={"Retry-After": header}, text="BODY-SECRET")

    async with client(handler, max_retries=0) as adapter:
        with pytest.raises(OrkgRateLimitError) as exc:
            await adapter.get_paper("R123")
    assert isinstance(exc.value, OrkgClientError)
    assert exc.value.retry_after_seconds == expected
    assert requests == 1
    assert "SECRET" not in "".join(traceback.format_exception(exc.value))


async def test_future_http_date_cooldown() -> None:
    header = format_datetime(datetime.now(UTC) + timedelta(seconds=60))
    async with client(
        lambda _: httpx.Response(503, headers={"Retry-After": header}), max_retries=0,
    ) as adapter:
        with pytest.raises(OrkgRateLimitError) as exc:
            await adapter.get_paper("R123")
    assert exc.value.retry_after_seconds is not None
    assert 58 <= exc.value.retry_after_seconds <= 60


@pytest.mark.parametrize(("status", "header"), [
    (429, None), (503, None),
    *((status, header) for status in (429, 503, 500, 502, 504)
      for header in ("", "bad-SECRET", "9" * 30)),
])
@pytest.mark.parametrize("max_retries", [0, 2])
async def test_unknown_cooldown_never_implicitly_retries(
    status: int, header: str | None, max_retries: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = 0
    now = 100.0
    monkeypatch.setattr("orkg_system.adapters.orkg.papers.time.monotonic", lambda: now)

    async def no_sleep(_: float) -> None:
        pytest.fail("unknown cooldown must not be retried or slept away")

    monkeypatch.setattr("orkg_system.adapters.orkg.papers.asyncio.sleep", no_sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        if requests > 1:
            return httpx.Response(200, json=paper())
        return httpx.Response(status, headers={"Retry-After": header} if header is not None else {})

    async with client(handler, max_retries=max_retries) as adapter:
        with pytest.raises(OrkgRateLimitError) as exc:
            await adapter.get_paper("R123")
        assert exc.value.retry_after_seconds is None
        now += 1_000_000
        with pytest.raises(OrkgRateLimitError) as reused:
            await adapter.search_papers(SearchQuery(text="graph"))
        assert reused.value.retry_after_seconds is None
    assert requests == 1
    # Recreation clears only local state; real callers must first resolve the server's policy.
    async with client(handler, max_retries=max_retries) as fresh:
        await fresh.get_paper("R123")
    assert requests == 2


async def test_503_without_header_is_unknown_at_exhaustion() -> None:
    async with client(lambda _: httpx.Response(503), max_retries=0) as adapter:
        with pytest.raises(OrkgRateLimitError) as exc:
            await adapter.get_paper("R123")
    assert exc.value.retry_after_seconds is None


@pytest.mark.parametrize(
    "url",
    ["http://example.org", "https://user:secret@example.org", "https://example.org/path", "https://example.org?q=x"],
)
def test_invalid_base_url(url: str) -> None:
    with pytest.raises(ValueError):
        OrkgPaperClient(base_url=url)
