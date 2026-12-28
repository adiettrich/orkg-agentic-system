import asyncio
import json
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest

from orkg_system.adapters.openalex import (
    OpenAlexClient,
    OpenAlexError,
    OpenAlexRateLimitError,
    OpenAlexResponseError,
    _delay,
)

WORK: dict[str, Any] = {
    "id": "https://openalex.org/W2741809807",
    "doi": "https://doi.org/10.1234/example.1",
    "title": "Graph paper",
    "publication_date": "2024-03-01",
    "publication_year": 2024,
    "publication_date_precision": "month",
    "abstract_inverted_index": {"Graph": [0, 2], "knowledge": [1]},
    "authorships": [{"author": {"display_name": "A. Author"}},
                    {"author": {"display_name": None}}],
    "is_authors_truncated": False,
}


def page(*, works: list[Any] | None = None, total: int = 1, per_page: int = 5) -> dict[str, Any]:
    return {"meta": {"count": total, "page": 1, "per_page": per_page},
            "results": [deepcopy(WORK)] if works is None else works}


def make_client(handler: Any, **kwargs: Any) -> OpenAlexClient:
    return OpenAlexClient(transport=httpx.MockTransport(handler), **kwargs)


async def test_query_and_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[httpx.Request] = []
    monkeypatch.setenv("OPENALEX_API_KEY", "private-key")
    monkeypatch.setenv("HTTPS_PROXY", "http://user:pass@invalid.example:99")
    data = page()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=data, headers={"Set-Cookie": "secret=cookie"})

    async with make_client(handler) as client:
        result = await client.search_works("knowledge   graph")
    request = requests[0]
    assert request.method == "GET"
    assert str(request.url.copy_with(query=None)) == "https://api.openalex.org/works"
    assert dict(request.url.params) == {"search": "knowledge graph", "page": "1", "per_page": "5",
                                        "sort": "publication_date:desc"}
    assert "authorization" not in request.headers and "cookie" not in request.headers
    assert request.headers["accept-encoding"] == "identity"
    assert result.search_phrase == "knowledge graph" and result.source == "OpenAlex"
    assert result.search_field == "title_abstract_fulltext_keywords"
    assert result.source_order == "publication_date:desc"
    assert result.total_results == 1 and result.page == 1 and result.per_page == 5
    assert not result.has_next and result.retrieved_at.tzinfo is not None
    work = result.works[0]
    assert work.openalex_id == "W2741809807" and work.source_url == WORK["id"]
    assert work.title == "Graph paper" and work.doi == "10.1234/example.1"
    assert work.publication_date == date(2024, 3, 1) and work.publication_date_precision == "month"
    assert work.publication_year == 2024
    assert work.abstract == "Graph knowledge Graph" and work.authors == ("A. Author", None)
    assert work.authors_truncated is False and work.retrieved_at == result.retrieved_at
    assert json.loads(result.raw_body) == data
    assert "Graph knowledge Graph" not in repr(result)
    assert "abstract_inverted_index" not in repr(result)


async def test_missing_optional_metadata_and_empty_page() -> None:
    work = {"id": "https://openalex.org/W1", "title": None, "doi": None,
            "publication_date": None, "publication_date_precision": None,
            "abstract_inverted_index": None}
    async with make_client(lambda _: httpx.Response(200, json=page(works=[work]))) as client:
        result = await client.search_works("rdf")
    assert result.works[0].title is None and result.works[0].abstract is None
    assert result.works[0].publication_date is None and result.works[0].authors is None
    assert result.works[0].publication_year is None
    async with make_client(lambda _: httpx.Response(200, json=page(works=[], total=0))) as client:
        result = await client.search_works("rdf")
    assert result.works == () and not result.has_next


@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize("seconds", [1, 60, 86400])
async def test_retry_after_is_reported(status: int, seconds: int) -> None:
    async with make_client(
        lambda _: httpx.Response(status, headers={"Retry-After": str(seconds)})
    ) as client:
        with pytest.raises(OpenAlexRateLimitError) as error:
            await client.search_works("rdf")
    assert error.value.retry_after_seconds == seconds


async def test_page_is_bounded_and_retains_has_next() -> None:
    async with make_client(lambda _: httpx.Response(200, json=page(total=999, per_page=1))) as c:
        result = await c.search_works("rdf", limit=1)
    assert result.has_next and len(result.works) == 1


@pytest.mark.parametrize("phrase", ["", "  ", "--", "x" * 201, 'graph OR "rdf"',
                                    "graph OR rdf", "AND", "a:b", "foo*", "foo/bar", "a\x1cb"])
async def test_query_validation_before_network(phrase: str) -> None:
    async with make_client(lambda _: pytest.fail("network")) as client:
        with pytest.raises(ValueError):
            await client.search_works(phrase)


@pytest.mark.parametrize("limit", [0, 6, -1, True, 1.2])
async def test_limit_validation_before_network(limit: Any) -> None:
    async with make_client(lambda _: pytest.fail("network")) as client:
        with pytest.raises(ValueError):
            await client.search_works("graph", limit=limit)


@pytest.mark.parametrize("kwargs", [{"max_retries": -1}, {"max_retries": 3},
                                    {"max_retries": True}, {"timeout_seconds": 0},
                                    {"timeout_seconds": float("nan")},
                                    {"max_wait_seconds": float("inf")},
                                    {"max_wait_seconds": -1}])
def test_invalid_configuration(kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        OpenAlexClient(**kwargs)


@pytest.mark.parametrize("index", [
    {}, {"a": []}, {"a": [1]}, {"a": [0, 2]}, {"a": [0, 0]},
    {"a": [0], "b": [0]}, {"a": [True]}, {"a": [-1]}, {"a": [50000]},
    {"a": [0.0]}, {"": [0]}, {"a b": [0]}, {"a": "0"}, [],
    {"a": list(range(50001))}, {"a" * 10001: [0]},
])
async def test_bad_abstract_rejects_whole_page(index: Any) -> None:
    work = {**WORK, "abstract_inverted_index": index}
    async with make_client(lambda _: httpx.Response(200, json=page(works=[work]))) as client:
        with pytest.raises(OpenAlexResponseError, match="abstract"):
            await client.search_works("graph")


@pytest.mark.parametrize("changes", [
    {"id": "https://evil.example/W1"}, {"id": "https://openalex.org/W0"},
    {"id": "https://openalex.org/W1?x=y"}, {"id": "http://openalex.org/W1"},
    {"doi": "https://evil.example/10.1234/x"}, {"doi": "https://doi.org/10.1234/x?y"},
    {"doi": "10.1234/x"},
    {"doi": "https://doi.org/10.1234/<script>"},
    {"publication_date": "2024-02-30"}, {"publication_date": "2024-2-01"},
    {"publication_year": 2023}, {"publication_year": True},
    {"publication_date": None, "publication_date_precision": "day"},
    {"publication_date": "2024-03-02", "publication_date_precision": "month"},
    {"publication_date": "2024-03-01", "publication_date_precision": "year"},
    {"publication_date_precision": "unknown"}, {"title": ""}, {"title": 123},
    {"authorships": [{"author": "bad"}]}, {"is_authors_truncated": "false"},
])
async def test_invalid_metadata(changes: dict[str, Any]) -> None:
    data = page(works=[{**WORK, **changes}])
    async with make_client(lambda _: httpx.Response(200, json=data)) as c:
        with pytest.raises(OpenAlexResponseError):
            await c.search_works("graph")


@pytest.mark.parametrize("mutation", [
    lambda d: d["meta"].update(count=-1), lambda d: d["meta"].update(count=True),
    lambda d: d["meta"].update(page=2), lambda d: d["meta"].update(per_page=2),
    lambda d: d["meta"].update(timed_out=True), lambda d: d["meta"].update(timed_out="false"),
    lambda d: d["meta"].update(count=0), lambda d: d.update(results=[]),
    lambda d: d.update(results=[WORK] * 6), lambda d: d.update(meta=[]),
])
async def test_invalid_pagination(mutation: Any) -> None:
    data = page()
    mutation(data)
    async with make_client(lambda _: httpx.Response(200, json=data)) as client:
        with pytest.raises(OpenAlexResponseError):
            await client.search_works("graph")


async def test_missing_title_is_none() -> None:
    data = page()
    del data["results"][0]["title"]
    async with make_client(lambda _: httpx.Response(200, json=data)) as client:
        assert (await client.search_works("graph")).works[0].title is None


@pytest.mark.parametrize(("url", "expected"), [
    ("https://doi.org/10.1002/(SICI)1097-4571(1998)49:4%3C290::AID-ASI3%3E3.0.CO;2-P",
     "10.1002/(SICI)1097-4571(1998)49:4<290::AID-ASI3>3.0.CO;2-P"),
    ("https://doi.org/10.1234/a%2Fb%23c%3Fd%25e", "10.1234/a/b#c?d%e"),
    ("https://doi.org/10.1234/a!$&'()*+,;=:@-._~", "10.1234/a!$&'()*+,;=:@-._~"),
    ("https://doi.org/10.1234/caf%C3%A9", "10.1234/café"),
    ("https://doi.org/10.1234/café", "10.1234/café"),
])
async def test_doi_paths_are_decoded_as_identifiers(url: str, expected: str) -> None:
    data = page(works=[{**WORK, "doi": url}])
    async with make_client(lambda _: httpx.Response(200, json=data)) as client:
        assert (await client.search_works("graph")).works[0].doi == expected


@pytest.mark.parametrize("doi", [
    "https://doi.org/10.1234/", "https://doi.org/10.1234/foo%",
    "https://doi.org/10.1234/foo%2", "https://doi.org/10.1234/foo%GG",
    "https://doi.org/10.1234/foo#fragment", "https://doi.org/10.1234/foo?query",
    "https://doi.org/10.1234/foo%0Ainjected", "https://doi.org/10.1234/foo%00bar",
    "https://doi.org/10.1234/foo%C2%85bar", "https://doi.org/10.1234/%FF",
    "https://doi.org/10.1234/a%5Cb", "https://doi.org/10.1234/https%3A%2F%2Fevil.test",
    "https://doi.org/10.1234/a%20b", "https://doi.org/10.1234/\ud800",
])
async def test_unsafe_doi_paths_are_rejected(doi: str) -> None:
    data = page(works=[{**WORK, "doi": doi}])
    content = json.dumps(data).encode("utf-8")
    async with make_client(lambda _: httpx.Response(200, content=content)) as client:
        with pytest.raises(OpenAlexResponseError, match="DOI"):
            await client.search_works("graph")


@pytest.mark.parametrize("year", [0, -1, 10000, True, "2024", 2024.0])
async def test_invalid_year_without_date(year: Any) -> None:
    data = page(works=[{**WORK, "publication_year": year, "publication_date": None,
                        "publication_date_precision": None}])
    async with make_client(lambda _: httpx.Response(200, json=data)) as client:
        with pytest.raises(OpenAlexResponseError, match="year"):
            await client.search_works("graph")


async def test_year_without_date_is_preserved_without_inventing_a_date() -> None:
    data = page(works=[{**WORK, "publication_year": 2024, "publication_date": None,
                        "publication_date_precision": None}])
    async with make_client(lambda _: httpx.Response(200, json=data)) as client:
        work = (await client.search_works("graph")).works[0]
    assert work.publication_year == 2024
    assert work.publication_date is None and work.publication_date_precision is None


@pytest.mark.parametrize("changes", [
    {"title": "bad\ud800title"},
    {"authorships": [{"author": {"display_name": "bad\udfffname"}}]},
    {"abstract_inverted_index": {"bad\ud800token": [0]}},
    {"doi": "https://doi.org/10.1234/bad\udfff"},
])
async def test_surrogates_in_returned_metadata_reject_page(changes: dict[str, Any]) -> None:
    content = json.dumps(page(works=[{**WORK, **changes}])).encode("utf-8")
    async with make_client(lambda _: httpx.Response(200, content=content)) as client:
        with pytest.raises(OpenAlexResponseError):
            await client.search_works("graph")


async def test_duplicate_work_and_timed_out_false() -> None:
    async with make_client(lambda _: httpx.Response(
        200, json=page(works=[WORK, WORK], total=2)
    )) as client:
        with pytest.raises(OpenAlexResponseError, match="duplicate"):
            await client.search_works("graph")
    data = page()
    data["meta"]["timed_out"] = False
    async with make_client(lambda _: httpx.Response(200, json=data)) as client:
        assert len((await client.search_works("graph")).works) == 1


@pytest.mark.parametrize("content", [b"{", b"\xff", b'{"meta":{},"meta":{}}',
                                    b'{"meta":{"count":NaN}}'])
async def test_invalid_json_is_sanitized(content: bytes) -> None:
    async with make_client(lambda _: httpx.Response(200, content=content)) as client:
        with pytest.raises(OpenAlexResponseError, match="JSON") as exc:
            await client.search_works("graph")
    assert not hasattr(exc.value, "raw") and "meta" not in str(exc.value)
    assert exc.value.__context__ is None and exc.value.__cause__ is None


@pytest.mark.parametrize("status", [301, 400, 401, 403, 404])
async def test_no_redirect_or_http_response_exposure(status: int) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, text="private response", headers={"Location": "https://evil"})

    async with make_client(handler, max_retries=2) as client:
        with pytest.raises(OpenAlexError) as exc:
            await client.search_works("graph")
    assert len(calls) == 1 and "private response" not in str(exc.value)
    assert not hasattr(exc.value, "raw")


class Chunks(httpx.AsyncByteStream):
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = chunks
        self.read_count = 0

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            self.read_count += 1
            yield chunk


async def test_stream_limits_before_decoding() -> None:
    compressed = Chunks([b"unsafe-compressed-data"])
    async with make_client(lambda _: httpx.Response(
        200, headers={"Content-Encoding": "gzip"}, stream=compressed
    )) as client:
        with pytest.raises(OpenAlexResponseError, match="encoding"):
            await client.search_works("graph")
    assert compressed.read_count == 0
    oversized = Chunks([b"a" * 1_000_000, b"b" * 1_000_001, b"not-read"])
    async with make_client(lambda _: httpx.Response(200, stream=oversized)) as client:
        with pytest.raises(OpenAlexResponseError, match="large"):
            await client.search_works("graph")
    assert oversized.read_count == 2


async def test_compressed_and_oversized_response() -> None:
    async with make_client(lambda _: httpx.Response(
        200, headers={"Content-Encoding": "gzip"}
    )) as client:
        with pytest.raises(OpenAlexResponseError, match="encoding"):
            await client.search_works("graph")
    async with make_client(lambda _: httpx.Response(200, content=b"a" * 2_000_001)) as client:
        with pytest.raises(OpenAlexResponseError, match="large"):
            await client.search_works("graph")


async def test_retry_after_and_concurrency(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    calls: list[float] = []
    cookies: list[str | None] = []
    original_sleep = asyncio.sleep

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay
        await original_sleep(0)

    monkeypatch.setattr("orkg_system.adapters.openalex.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.openalex.asyncio.sleep", sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(now)
        cookies.append(request.headers.get("cookie"))
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "5", "Set-Cookie": "s=secret"})
        return httpx.Response(200, json=page(), headers={"Set-Cookie": "s=secret"})

    async with make_client(handler, max_retries=1) as client:
        await asyncio.gather(client.search_works("graph"), client.search_works("rdf"))
    assert calls == [100.0, 105.0, 106.0] and cookies == [None, None, None]


async def test_retry_limits_and_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    calls = 0

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay

    monkeypatch.setattr("orkg_system.adapters.openalex.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.openalex.asyncio.sleep", sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("secret", request=request)

    async with make_client(handler, max_retries=2) as client:
        with pytest.raises(OpenAlexError, match="transport") as exc:
            await client.search_works("graph")
    assert calls == 3 and "secret" not in str(exc.value)
    assert exc.value.__context__ is None and exc.value.__cause__ is None
    calls = 0
    async with make_client(handler) as client:
        with pytest.raises(OpenAlexError):
            await client.search_works("graph")
    assert calls == 1
    async with make_client(lambda _: httpx.Response(429, headers={"Retry-After": "99"})) as client:
        with pytest.raises(OpenAlexRateLimitError):
            await client.search_works("graph")
        with pytest.raises(OpenAlexRateLimitError):
            await client.search_works("graph")


@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize("header", [None, "secret", "", "-1", "9" * 30])
@pytest.mark.parametrize("max_retries", [0, 2])
async def test_unknown_cooldown_fails_closed_on_reuse(
    status: int, header: str | None, max_retries: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 100.0
    calls = 0
    monkeypatch.setattr("orkg_system.adapters.openalex.time.monotonic", lambda: now)

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        headers = {"Retry-After": header} if header is not None else {}
        return httpx.Response(status, headers=headers)

    async with make_client(handler, max_retries=max_retries) as client:
        with pytest.raises(OpenAlexRateLimitError) as first:
            await client.search_works("graph")
        now += 1_000_000
        with pytest.raises(OpenAlexRateLimitError) as second:
            await client.search_works("rdf")
    assert first.value.retry_after_seconds is None
    assert second.value.retry_after_seconds is None
    assert "secret" not in str(first.value) + str(second.value)
    assert calls == 1


async def test_503_known_delay_with_retries_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 100.0
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay

    monkeypatch.setattr("orkg_system.adapters.openalex.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.openalex.asyncio.sleep", sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(now)
        return httpx.Response(503, headers={"Retry-After": "5"})

    async with make_client(handler, max_retries=2) as client:
        with pytest.raises(OpenAlexRateLimitError) as error:
            await client.search_works("graph")
    assert error.value.retry_after_seconds == 5
    assert calls == [100.0, 105.0, 110.0]


@pytest.mark.parametrize("status", [500, 502, 504])
async def test_other_server_errors_without_header_keep_bounded_retries(
    status: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 100.0
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        nonlocal now
        now += delay

    monkeypatch.setattr("orkg_system.adapters.openalex.time.monotonic", lambda: now)
    monkeypatch.setattr("orkg_system.adapters.openalex.asyncio.sleep", sleep)

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(now)
        return httpx.Response(status)

    async with make_client(handler, max_retries=2) as client:
        with pytest.raises(OpenAlexError, match=f"HTTP {status}") as error:
            await client.search_works("graph")
    assert not isinstance(error.value, OpenAlexRateLimitError)
    assert calls == [100.0, 101.0, 103.0]


def test_retry_after_parser() -> None:
    assert _delay("0005") == 5
    assert _delay("9" * 30) == float("inf")
    assert _delay("invalid") is None
    assert _delay("Wed, 01 Jan 2020 00:00:00 GMT") == 0
    assert datetime.now(UTC).tzinfo is not None
