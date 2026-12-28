import asyncio
import traceback
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from typing import Any

import httpx
import pytest

from orkg_system.adapters.arxiv import (
    ArxivClient,
    ArxivError,
    ArxivRateLimitError,
    ArxivResponseError,
    _delay,
)

ENTRY = """<entry>
<id>http://arxiv.org/abs/2401.01234v2</id><title>Graph paper</title>
<summary>Knowledge graph question answering.</summary><author><name>A. Author</name></author>
<published>2024-01-01T00:00:00Z</published><updated>2024-02-01T00:00:00Z</updated>
<arxiv:doi>10.1234/example</arxiv:doi></entry>"""


def feed(entry: str = ENTRY, *, total: int = 1, start: int = 0, size: int = 1) -> str:
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom"
 xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
<opensearch:totalResults>{total}</opensearch:totalResults>
<opensearch:startIndex>{start}</opensearch:startIndex>
<opensearch:itemsPerPage>{size}</opensearch:itemsPerPage>{entry}</feed>'''


def make_client(handler: Any, **kwargs: Any) -> ArxivClient:
    return ArxivClient(transport=httpx.MockTransport(handler), **kwargs)


async def test_query_and_mapping() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text=feed(total=25))

    async with make_client(handler) as client:
        page = await client.search_papers("knowledge   graph", limit=5)
    request = requests[0]
    assert str(request.url.copy_with(query=None)) == "https://export.arxiv.org/api/query"
    assert request.method == "GET" and "authorization" not in request.headers
    assert request.url.params["search_query"] == '(ti:"knowledge graph" OR abs:"knowledge graph")'
    assert request.url.params["max_results"] == "5"
    assert request.url.params["sortBy"] == "submittedDate"
    assert page.total_results == 25 and page.has_next
    paper = page.papers[0]
    assert (paper.arxiv_id, paper.version) == ("2401.01234", "v2")
    assert paper.doi == "10.1234/example"
    assert paper.abstract == "Knowledge graph question answering."
    assert paper.abstract_url == "https://arxiv.org/abs/2401.01234v2"
    assert paper.authors == ("A. Author",) and paper.retrieved_at.tzinfo is not None
    assert page.raw_body.startswith(b"<?xml") and "Knowledge graph" not in repr(page)


async def test_empty_page_and_old_identifier() -> None:
    async with make_client(lambda _: httpx.Response(200, text=feed("", total=0, size=0))) as client:
        page = await client.search_papers("graph")
    assert page.papers == () and not page.has_next
    old = ENTRY.replace("2401.01234v2", "hep-ex/0307015v1")
    async with make_client(lambda _: httpx.Response(200, text=feed(old))) as client:
        page = await client.search_papers("graph")
    assert page.papers[0].arxiv_id == "hep-ex/0307015"


@pytest.mark.parametrize("query", ["", "   ", 'graph" OR all:x', "foo:bar", "--", "a" * 201])
async def test_unsafe_queries_are_rejected_before_network(query: str) -> None:
    async with make_client(lambda _: pytest.fail("network must not be called")) as client:
        with pytest.raises(ValueError):
            await client.search_papers(query)


@pytest.mark.parametrize("limit", [0, 21, True, -1])
async def test_invalid_limit(limit: int) -> None:
    async with make_client(lambda _: pytest.fail("network must not be called")) as client:
        with pytest.raises(ValueError):
            await client.search_papers("graph", limit=limit)


@pytest.mark.parametrize("body", [
    "<not-xml>",
    '<!DOCTYPE x [<!ENTITY x "bad">]><feed>&x;</feed>',
    feed(ENTRY.replace("http://arxiv.org/abs/2401.01234v2", "http://arxiv.org/api/errors#bad")),
    feed(ENTRY.replace("http://arxiv.org/abs/2401.01234v2", "https://evil.example/abs/2401.01234v2")),
    feed(ENTRY.replace("<summary>Knowledge graph question answering.</summary>", "")),
    feed(ENTRY.replace("2024-01-01T00:00:00Z", "not-a-date")),
    feed(ENTRY.replace("<arxiv:doi>10.1234/example</arxiv:doi>", "<arxiv:doi>invalid</arxiv:doi>")),
    feed(ENTRY + ENTRY, total=2, size=2),
    feed(ENTRY, total=10, size=5),
    feed(ENTRY.replace("http://arxiv.org/abs/2401.01234v2", "http://[broken/abs/id")),
    feed(ENTRY.replace("2401.01234v2", "2400.00000v1")),
    feed(ENTRY.replace("2401.01234v2", "2401.1234v1")),
    feed(ENTRY.replace("2401.01234v2", "0703.1234v1")),
    feed(ENTRY.replace("2401.01234v2", "2401.01234v0")),
    feed(start=1),
    feed(total=0),
    feed(size=21),
])
async def test_invalid_pages_are_rejected(body: str) -> None:
    async with make_client(lambda _: httpx.Response(200, text=body)) as client:
        with pytest.raises(ArxivResponseError):
            await client.search_papers("graph")


@pytest.mark.parametrize("status", [301, 400, 403, 404])
async def test_http_error_no_redirect(status: int) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, headers={"Location": "https://evil.example"})

    async with make_client(handler) as client:
        with pytest.raises(ArxivError, match=f"HTTP {status}"):
            await client.search_papers("graph")
    assert len(calls) == 1


async def test_unversioned_id_uses_alternate_and_rejects_conflicts() -> None:
    entry = ENTRY.replace("2401.01234v2</id>", "2401.01234</id>")
    link = '<link rel="alternate" href="http://arxiv.org/abs/2401.01234v2" />'
    entry = entry.replace("</entry>", link + "</entry>")
    async with make_client(lambda _: httpx.Response(200, text=feed(entry))) as client:
        page = await client.search_papers("graph")
    assert page.papers[0].version == "v2"
    assert page.papers[0].abstract_url.endswith("2401.01234v2")
    conflict = entry.replace("2401.01234v2\"", "2401.01235v1\"")
    async with make_client(lambda _: httpx.Response(200, text=feed(conflict))) as client:
        with pytest.raises(ArxivResponseError, match="conflicting"):
            await client.search_papers("graph")
    conflict = entry.replace("2401.01234</id>", "2401.01234v3</id>")
    async with make_client(lambda _: httpx.Response(200, text=feed(conflict))) as client:
        with pytest.raises(ArxivResponseError, match="conflicting"):
            await client.search_papers("graph")


async def test_rate_limit_and_concurrent_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    calls: list[float] = []
    sleeps: list[float] = []

    async def sleep(delay: float) -> None:
        nonlocal now
        sleeps.append(delay)
        now += delay
        await original_sleep(0)

    original_sleep = asyncio.sleep
    monkeypatch.setattr("orkg_system.adapters.arxiv.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.arxiv.asyncio.sleep", sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(now)
        return httpx.Response(200, text=feed())

    async with make_client(handler) as client:
        await asyncio.gather(client.search_papers("graph"), client.search_papers("rdf"))
    assert calls == [100.0, 103.0] and sleeps == [3.0]


@pytest.mark.parametrize("status", [429, 503])
async def test_retry_and_retry_after(status: int, monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay

    monkeypatch.setattr("orkg_system.adapters.arxiv.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.arxiv.asyncio.sleep", sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(now)
        if len(calls) == 1:
            return httpx.Response(status, headers={"Retry-After": "5"})
        return httpx.Response(200, text=feed())

    async with make_client(handler) as client:
        await client.search_papers("graph")
    assert calls == [100.0, 105.0]
    async with make_client(lambda _: httpx.Response(429, headers={"Retry-After": "99"})) as client:
        with pytest.raises(ArxivRateLimitError):
            await client.search_papers("graph")


async def test_timeout_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    calls = 0

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay

    monkeypatch.setattr("orkg_system.adapters.arxiv.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.arxiv.asyncio.sleep", sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("secret input", request=request)

    async with make_client(handler, max_retries=2) as client:
        with pytest.raises(ArxivError, match="transport") as exc:
            await client.search_papers("graph")
    assert calls == 3 and "secret input" not in str(exc.value)


async def test_compressed_and_oversized_response() -> None:
    async with make_client(
        lambda _: httpx.Response(200, headers={"Content-Encoding": "gzip"})
    ) as c:
        with pytest.raises(ArxivResponseError, match="encoding"):
            await c.search_papers("graph")
    async with make_client(lambda _: httpx.Response(200, content=b"a" * 2_000_001)) as c:
        with pytest.raises(ArxivResponseError, match="large"):
            await c.search_papers("graph")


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

    async with make_client(handler, max_retries=0) as client:
        with pytest.raises(ArxivRateLimitError) as exc:
            await client.search_papers("graph")
    assert isinstance(exc.value, ArxivError)
    assert exc.value.retry_after_seconds == expected
    assert requests == 1
    assert "SECRET" not in "".join(traceback.format_exception(exc.value))


async def test_future_http_date_cooldown() -> None:
    header = format_datetime(datetime.now(UTC) + timedelta(seconds=60))
    async with make_client(
        lambda _: httpx.Response(503, headers={"Retry-After": header}), max_retries=0,
    ) as client:
        with pytest.raises(ArxivRateLimitError) as exc:
            await client.search_papers("graph")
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
    monkeypatch.setattr("orkg_system.adapters.arxiv.time.monotonic", lambda: now)

    async def no_sleep(_: float) -> None:
        pytest.fail("unknown cooldown must not be retried or slept away")

    monkeypatch.setattr("orkg_system.adapters.arxiv.asyncio.sleep", no_sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        if requests > 1:
            return httpx.Response(200, text=feed())
        return httpx.Response(status, headers={"Retry-After": header} if header is not None else {})

    async with make_client(handler, max_retries=max_retries) as client:
        with pytest.raises(ArxivRateLimitError) as exc:
            await client.search_papers("graph")
        assert exc.value.retry_after_seconds is None
        now += 1_000_000
        with pytest.raises(ArxivRateLimitError) as reused:
            await client.search_papers("rdf")
        assert reused.value.retry_after_seconds is None
    assert requests == 1
    # Recreation clears only local state; real callers must first resolve the server's policy.
    async with make_client(handler, max_retries=max_retries) as fresh:
        await fresh.search_papers("graph")
    assert requests == 2


@pytest.mark.parametrize("status", [500, 502, 504])
async def test_other_server_errors_without_header_still_retry(
    status: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 100.0
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay

    monkeypatch.setattr("orkg_system.adapters.arxiv.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.arxiv.asyncio.sleep", sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(now)
        return httpx.Response(status) if len(calls) == 1 else httpx.Response(200, text=feed())

    async with make_client(handler) as client:
        await client.search_papers("graph")
    assert calls == [100.0, 103.0]


@pytest.mark.parametrize("status", [429, 503])
async def test_server_cooldown_exceeds_budget_without_sleep_or_second_request(status: int) -> None:
    requests = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(status, headers={"Retry-After": "120"})

    async with make_client(handler, max_retries=2, max_wait_seconds=2) as client:
        with pytest.raises(ArxivRateLimitError) as first:
            await client.search_papers("graph")
        assert first.value.retry_after_seconds == 120
        with pytest.raises(ArxivRateLimitError) as second:
            await client.search_papers("graph")
        assert second.value.retry_after_seconds is not None
        assert 119 <= second.value.retry_after_seconds <= 120
    assert requests == 1


async def test_503_without_header_is_unknown_at_exhaustion() -> None:
    async with make_client(lambda _: httpx.Response(503), max_retries=0) as client:
        with pytest.raises(ArxivRateLimitError) as exc:
            await client.search_papers("graph")
    assert exc.value.retry_after_seconds is None


def test_retry_after_parser() -> None:
    assert _delay("0005") == 5
    assert _delay("9" * 30) == float("inf")
    assert _delay("invalid") is None
    assert _delay("Wed, 01 Jan 2020 00:00:00 GMT") == 0
    assert datetime.now(UTC).tzinfo is not None
