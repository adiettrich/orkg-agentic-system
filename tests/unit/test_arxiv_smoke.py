"""The manual smoke test is tested with mock HTTP and no network access."""

import httpx
import pytest

from orkg_system.adapters.arxiv import ArxivClient
from orkg_system.workflows import arxiv_smoke

_FEED = """<feed xmlns="http://www.w3.org/2005/Atom"
 xmlns:o="http://a9.com/-/spec/opensearch/1.1/">
 <o:totalResults>1</o:totalResults><o:startIndex>0</o:startIndex>
 <o:itemsPerPage>1</o:itemsPerPage>
 <entry><id>http://arxiv.org/abs/2401.01234v1</id><title>Example paper</title>
 <summary>Example abstract</summary><author><name>Author</name></author>
 <published>2024-01-01T00:00:00Z</published><updated>2024-01-01T00:00:00Z</updated></entry>
 </feed>"""


def test_manual_smoke_search_with_mock(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text=_FEED)

    def client(*, max_retries: int) -> ArxivClient:
        assert max_retries == 0
        return ArxivClient(max_retries=max_retries, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(arxiv_smoke, "ArxivClient", client)
    assert arxiv_smoke.main([]) == 0
    assert len(requests) == 1
    assert requests[0].url.params["max_results"] == "5"
    out = capsys.readouterr().out
    assert "1 Treffer insgesamt, 1 angezeigt" in out
    assert "Example paper" in out and "https://arxiv.org/abs/2401.01234v1" in out
    assert "Relevanzbewertung" in out


def test_manual_smoke_reports_error_without_response_body(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def client(*, max_retries: int) -> ArxivClient:
        return ArxivClient(
            max_retries=max_retries,
            transport=httpx.MockTransport(lambda _: httpx.Response(503, text="sensitive body")),
        )

    monkeypatch.setattr(arxiv_smoke, "ArxivClient", client)
    assert arxiv_smoke.main([]) == 1
    output = capsys.readouterr()
    assert "HTTP 503" in output.err and "sensitive body" not in output.err
