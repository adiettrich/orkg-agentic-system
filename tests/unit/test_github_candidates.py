"""Offline CLI tests using real adapters and injected transports."""

import json
import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest

from orkg_system.adapters.arxiv import ArxivClient
from orkg_system.adapters.openalex import OpenAlexClient
from orkg_system.adapters.orkg import OrkgPaperClient
from orkg_system.workflows import github_candidates as cli

QUERY = "knowledge graph"
SECRET = "PRIVATE_DESCRIPTION_SECRET"
FEED = """<feed xmlns="http://www.w3.org/2005/Atom"
 xmlns:o="http://a9.com/-/spec/opensearch/1.1/">
 <o:totalResults>2</o:totalResults><o:startIndex>0</o:startIndex><o:itemsPerPage>1</o:itemsPerPage>
 <entry><id>http://arxiv.org/abs/2401.01234v2</id><title>Fixture arXiv</title>
 <summary>DO_NOT_EXPORT_ABSTRACT</summary><author><name>Example</name></author>
 <published>2024-01-01T00:00:00Z</published><updated>2024-02-01T00:00:00Z</updated>
 </entry></feed>"""


def orkg_page() -> dict[str, Any]:
    return {
        "content": [{"id": "R123", "title": "Fixture ORKG", "authors": [{"name": "A"}],
                     "identifiers": {"doi": ["10.1234/example"]},
                     "publication_info": {"url": None}, "abstract": "DO_NOT_EXPORT_ABSTRACT"}],
        "page": {"number": 0, "size": 1, "total_elements": 2, "total_pages": 2},
    }


def openalex_page() -> dict[str, Any]:
    return {
        "meta": {"count": 1, "page": 1, "per_page": 5},
        "results": [{"id": "https://openalex.org/W123", "title": "Fixture OpenAlex",
                     "abstract_inverted_index": {"DO_NOT_EXPORT_ABSTRACT": [0]},
                     "unmapped_private_field": "RAW_BODY_SECRET"}],
    }


class MockSources:
    def __init__(self, failure: str = "") -> None:
        self.requests: list[httpx.Request] = []
        self.settings: list[tuple[str, dict[str, Any]]] = []
        self.failure = failure
        self.orkg_data = orkg_page()
        self.arxiv_data = FEED
        self.openalex_data = openalex_page()

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host = request.url.host
        if host == self.failure:
            return httpx.Response(503, text="RAW_ERROR_SECRET")
        if host == "orkg.org":
            return httpx.Response(200, json=self.orkg_data)
        if host == "export.arxiv.org":
            return httpx.Response(200, text=self.arxiv_data)
        if host == "api.openalex.org":
            return httpx.Response(200, json=self.openalex_data)
        pytest.fail("Unexpected request")

    def orkg(self, **kwargs: Any) -> OrkgPaperClient:
        self.settings.append(("orkg", kwargs))
        return OrkgPaperClient(transport=httpx.MockTransport(self.handler), **kwargs)

    def arxiv(self, **kwargs: Any) -> ArxivClient:
        self.settings.append(("arxiv", kwargs))
        return ArxivClient(transport=httpx.MockTransport(self.handler), **kwargs)

    def openalex(self, **kwargs: Any) -> OpenAlexClient:
        self.settings.append(("openalex", kwargs))
        return OpenAlexClient(transport=httpx.MockTransport(self.handler), **kwargs)

    def run(self, path: Path, env: dict[str, str] | None = None) -> int:
        return cli.main(["--output", str(path)], env=env if env is not None else {
            "RESEARCH_QUERY": QUERY, "RESEARCH_DESCRIPTION": SECRET, "OPENALEX_API_KEY": SECRET,
        }, orkg_factory=self.orkg, arxiv_factory=self.arxiv, openalex_factory=self.openalex)


def test_success_no_sensitive_inputs_or_abstracts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    def no_prompt(*args: object) -> str:
        pytest.fail("interactive input used")

    monkeypatch.setattr("builtins.input", no_prompt)
    monkeypatch.setenv("OPENALEX_API_KEY", SECRET)
    path = tmp_path / "result.json"
    mock = MockSources()
    assert mock.run(path, {"RESEARCH_QUERY": "  knowledge   graph ",
                           "RESEARCH_DESCRIPTION": SECRET}) == 0
    raw = path.read_text()
    result = json.loads(raw)
    assert result["schema_version"] == "1.0" and result["search_phrase"] == QUERY
    assert result["relevance_assessment"] == result["ranking"] == "not_performed"
    assert [s["system"] for s in result["sources"]] == ["ORKG", "arXiv", "OpenAlex"]
    assert [s["candidates"][0]["relevance"] for s in result["sources"]] == [
        "not_assessable", "not_assessed", "not_assessed",
    ]
    assert [s["candidates"][0]["url"] for s in result["sources"]] == [
        None, "https://arxiv.org/abs/2401.01234v2", "https://openalex.org/W123",
    ]
    assert [s["total_results"] for s in result["sources"]] == [2, 2, 1]
    assert [s["returned_page_size"] for s in result["sources"]] == [1, 1, 5]
    assert [s["has_next"] for s in result["sources"]] == [True, True, False]
    assert [s["actual_query"] for s in result["sources"]] == [
        QUERY, '(ti:"knowledge graph" OR abs:"knowledge graph")', QUERY,
    ]
    assert [(req.method, req.url.host) for req in mock.requests] == [
        ("GET", "orkg.org"), ("GET", "export.arxiv.org"), ("GET", "api.openalex.org"),
    ]
    assert [dict(req.url.params) for req in mock.requests] == [
        {"title": QUERY, "page": "0", "size": "5"},
        {"search_query": '(ti:"knowledge graph" OR abs:"knowledge graph")', "start": "0",
         "max_results": "5", "sortBy": "submittedDate", "sortOrder": "descending"},
        {"search": QUERY, "page": "1", "per_page": "5", "sort": "publication_date:desc"},
    ]
    assert mock.settings == [("orkg", {"base_url": "https://orkg.org", "max_retries": 0}),
                             ("arxiv", {"max_retries": 0}), ("openalex", {"max_retries": 0})]
    for request in mock.requests:
        assert SECRET not in str(request.url) + str(request.headers)
        assert "authorization" not in request.headers and "cookie" not in request.headers
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""
    for forbidden in (SECRET, "DO_NOT_EXPORT_ABSTRACT", "RAW_BODY_SECRET",
                      '"abstract"', '"research_description"', '"uncertainty"'):
        assert forbidden not in raw
    assert path.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in tmp_path.iterdir()] == ["result.json"]


@pytest.mark.parametrize("url", [
    "https://example.org/paper?api_key=LINK_TOKEN_SECRET",
    "https://user:LINK_TOKEN_SECRET@example.org/paper",
    "https://example.org/paper#LINK_TOKEN_SECRET",
    "https://example.org/paper;LINK_TOKEN_SECRET",
    "https://example.org/paper%00LINK_TOKEN_SECRET",
    "https://example.org/paper\x00LINK_TOKEN_SECRET",
    "https://example.org/paper\nLINK_TOKEN_SECRET",
])
def test_orkg_unsafe_accepted_links_are_not_exported_or_logged(
    url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    mock.orkg_data["content"][0]["publication_info"]["url"] = url
    path = tmp_path / "result.json"
    assert mock.run(path) == 0
    raw = path.read_text()
    assert json.loads(raw)["sources"][0]["candidates"][0]["url"] is None
    logs = capsys.readouterr()
    assert "LINK_TOKEN_SECRET" not in raw + logs.out + logs.err


@pytest.mark.parametrize(("doi", "expected"), [
    ("10.1234/Example-1", "10.1234/Example-1"),
    ("https://doi.org/10.1234/Example-1", "10.1234/Example-1"),
    ("http://dx.doi.org/10.1234/A.B(1)/C", "10.1234/A.B(1)/C"),
    ("https://doi.org/10.1234/example?token=DOI_TOKEN_SECRET", None),
    ("https://doi.org/10.1234/example#DOI_TOKEN_SECRET", None),
    ("10.1234/example%00DOI_TOKEN_SECRET", None),
    ("https://doi.org/10.1234/example%3FDOI_TOKEN_SECRET", None),
    ("10.1234/example;DOI_TOKEN_SECRET", None),
    (None, None),
])
def test_orkg_doi_projection_offline(
    doi: str | None, expected: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    mock.orkg_data["content"][0]["identifiers"]["doi"] = [] if doi is None else [doi]
    path = tmp_path / "result.json"
    assert mock.run(path) == 0
    raw = path.read_text()
    assert json.loads(raw)["sources"][0]["candidates"][0]["doi"] == expected
    logs = capsys.readouterr()
    assert "DOI_TOKEN_SECRET" not in raw + logs.out + logs.err


@pytest.mark.parametrize("doi", [
    "https://name:DOI_TOKEN_SECRET@doi.org/10.1234/example",
    "HTTPS://DOI.ORG/10.1234/DOI_TOKEN_SECRET",
    "10.1234/example\nDOI_TOKEN_SECRET",
])
def test_rejected_upstream_orkg_doi_fails_closed_without_leaking(
    doi: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    mock.orkg_data["content"][0]["identifiers"]["doi"] = [doi]
    assert mock.run(tmp_path / "result.json") == 1
    assert not list(tmp_path.iterdir())
    logs = capsys.readouterr()
    assert "DOI_TOKEN_SECRET" not in logs.out + logs.err


@pytest.mark.parametrize(("source", "doi"), [
    ("arxiv", "10.1234/example?token=DOI_TOKEN_SECRET"),
    ("arxiv", "10.1234/example%0ADOI_TOKEN_SECRET"),
    ("openalex", "https://doi.org/10.1234/example%3FDOI_TOKEN_SECRET"),
    ("openalex", "https://doi.org/10.1234/example%23DOI_TOKEN_SECRET"),
])
def test_other_source_dois_are_sanitized_after_adapter_normalization(
    source: str, doi: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    if source == "arxiv":
        mock.arxiv_data = FEED.replace(
            "<summary>", '<doi xmlns="http://arxiv.org/schemas/atom">'
            f"{doi}</doi><summary>",
        )
        index = 1
    else:
        mock.openalex_data["results"][0]["doi"] = doi
        index = 2
    path = tmp_path / "result.json"
    assert mock.run(path) == 0
    raw = path.read_text()
    assert json.loads(raw)["sources"][index]["candidates"][0]["doi"] is None
    logs = capsys.readouterr()
    assert "DOI_TOKEN_SECRET" not in raw + logs.out + logs.err


def test_orkg_safe_link_is_omitted(tmp_path: Path) -> None:
    mock = MockSources()
    mock.orkg_data["content"][0]["publication_info"]["url"] = "https://example.org/paper/123"
    path = tmp_path / "result.json"
    assert mock.run(path) == 0
    candidate = json.loads(path.read_text())["sources"][0]["candidates"][0]
    assert candidate["url"] is None and candidate["orkg_paper_id"] == "R123"


@pytest.mark.parametrize("url", [
    "ftp://example.org/LINK_TOKEN_SECRET",
    "https://example.org:99999/LINK_TOKEN_SECRET",
])
def test_invalid_upstream_orkg_links_fail_closed(
    url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    mock.orkg_data["content"][0]["publication_info"]["url"] = url
    path = tmp_path / "result.json"
    assert mock.run(path) != 0
    assert not path.exists()
    logs = capsys.readouterr()
    assert "LINK_TOKEN_SECRET" not in logs.out + logs.err


@pytest.mark.parametrize("phrase", [None, "", "   ", "a" * 121, 'graph" OR all:x',
                                   "graph AND rdf", "$(touch evil)", "foo:bar"])
def test_invalid_query_fails_without_requests_or_leaks(
    phrase: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    env = {} if phrase is None else {"RESEARCH_QUERY": phrase}
    assert mock.run(tmp_path / "result.json", env) == 2
    assert not mock.settings and not list(tmp_path.iterdir())
    captured = capsys.readouterr()
    if phrase and phrase.strip():
        assert phrase not in captured.out + captured.err


@pytest.mark.parametrize(("host", "requests", "source"), [
    ("orkg.org", 1, "ORKG"), ("export.arxiv.org", 2, "arXiv"),
    ("api.openalex.org", 3, "OpenAlex"),
])
def test_source_error_no_file_no_untrusted_logs(
    host: str, requests: int, source: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources(failure=host)
    assert mock.run(tmp_path / "result.json") == 1
    assert len(mock.requests) == requests and not list(tmp_path.iterdir())
    logs = capsys.readouterr()
    for secret in (SECRET, "RAW_ERROR_SECRET", "Fixture", QUERY, "DO_NOT_EXPORT_ABSTRACT"):
        assert secret not in logs.out + logs.err
    assert logs.out == ""
    assert logs.err.startswith(f"{source}: Quellenabfrage fehlgeschlagen;")
    assert "Server-Wartezeit: unbekannt" in logs.err
    assert "Nicht erneut starten" in logs.err and "globale Limits" in logs.err


@pytest.mark.parametrize(("host", "requests", "source"), [
    ("orkg.org", 1, "ORKG"), ("export.arxiv.org", 2, "arXiv"),
    ("api.openalex.org", 3, "OpenAlex"),
])
@pytest.mark.parametrize(("header", "expected"), [
    ("9", "9 Sekunden"),
    ("86401", "mehr als 86400 Sekunden; genaue Wartezeit vor Neustart klären"),
    ("invalid-SECRET", "unbekannt"), (None, "unbekannt"),
])
def test_rate_limit_output_is_sanitized(
    host: str, requests: int, source: str, header: str | None, expected: str,
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources()
    original = mock.handler

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == host:
            mock.requests.append(request)
            headers = {"Retry-After": header} if header is not None else {}
            return httpx.Response(429, headers=headers, text="RAW_ERROR_SECRET")
        return original(request)

    mock.handler = handler
    assert mock.run(tmp_path / "result.json") == 1
    assert len(mock.requests) == requests and not list(tmp_path.iterdir())
    logs = capsys.readouterr()
    assert logs.out == "" and "SECRET" not in logs.err
    assert logs.err.startswith(f"{source}: Quellenabfrage fehlgeschlagen;")
    assert f"Server-Wartezeit: {expected}." in logs.err
    assert "Nicht erneut starten" in logs.err


def test_research_error_does_not_echo_message_or_untrusted_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    async def fail(*args: Any, **kwargs: Any) -> Any:
        error = cli.ResearchError("RAW_ERROR_SECRET", source="SOURCE_SECRET")
        error.retry_after_seconds = "DELAY_SECRET"  # type: ignore[assignment]
        raise error

    monkeypatch.setattr(cli, "research_candidates", fail)
    assert MockSources().run(tmp_path / "result.json") == 1
    logs = capsys.readouterr()
    assert logs.out == "" and "SECRET" not in logs.err
    assert logs.err.startswith("Unbekannt:") and "Server-Wartezeit: unbekannt" in logs.err
    assert not list(tmp_path.iterdir())


def test_result_from_no_matches_is_not_called_complete(tmp_path: Path) -> None:
    mock = MockSources()
    mock.orkg_data = {"content": [], "page": {"number": 0, "size": 5,
                                                "total_elements": 0, "total_pages": 0}}
    mock.arxiv_data = """<feed xmlns="http://www.w3.org/2005/Atom"
     xmlns:o="http://a9.com/-/spec/opensearch/1.1/"><o:totalResults>0</o:totalResults>
     <o:startIndex>0</o:startIndex><o:itemsPerPage>0</o:itemsPerPage></feed>"""
    mock.openalex_data = {"meta": {"count": 0, "page": 1, "per_page": 5}, "results": []}
    path = tmp_path / "empty.json"
    assert mock.run(path) == 0
    data = json.loads(path.read_text())
    assert all(s["candidates"] == [] and s["total_results"] == 0 for s in data["sources"])
    assert any("keine Vollständigkeit" in notice for notice in data["notices"])


@pytest.mark.parametrize("kind", ["existing", "broken_symlink", "extension", "missing_parent",
                                  "insecure_parent"])
def test_bad_output_preflight_never_contacts_sources(kind: str, tmp_path: Path) -> None:
    path = tmp_path / "result.json"
    if kind == "existing":
        path.write_text("original")
    elif kind == "broken_symlink":
        path.symlink_to(tmp_path / "missing")
    elif kind == "extension":
        path = tmp_path / "result.txt"
    elif kind == "missing_parent":
        path = tmp_path / "missing" / "result.json"
    else:
        tmp_path.chmod(0o777)
    mock = MockSources()
    assert mock.run(path) == 2
    assert not mock.settings
    if kind == "existing":
        assert path.read_text() == "original"
    if kind == "broken_symlink":
        assert path.is_symlink()


def test_race_never_overwrites_and_temp_is_cleaned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "result.json"
    target = tmp_path / "target"
    target.write_text("original")
    original = cli._write_new_json

    def raced(output: Path, artifact: cli.GitHubCandidateArtifact, *, parent_fd: int) -> None:
        output.symlink_to(target)
        original(output, artifact, parent_fd=parent_fd)

    monkeypatch.setattr(cli, "_write_new_json", raced)
    assert MockSources().run(path) == 1
    assert path.is_symlink() and target.read_text() == "original"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["result.json", "target"]


def test_only_query_is_read_and_constant_description_is_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    class QueryOnly(Mapping[str, str]):
        def __getitem__(self, key: str) -> str:
            assert key == "RESEARCH_QUERY"
            return QUERY

        def __iter__(self) -> Iterator[str]:
            return iter(["RESEARCH_QUERY"])

        def __len__(self) -> int:
            return 1

    original = cli.research_candidates

    async def check_label(description: str, phrase: str, **kwargs: Any) -> Any:
        assert description == "GitHub manual candidate discovery" and phrase == QUERY
        return await original(description, phrase, **kwargs)

    monkeypatch.setattr(cli, "research_candidates", check_label)
    mock = MockSources()
    assert cli.main(["--output", str(tmp_path / "result.json")], env=QueryOnly(),
                    orkg_factory=mock.orkg, arxiv_factory=mock.arxiv,
                    openalex_factory=mock.openalex) == 0


def test_publish_failure_cleans_temporary_file_and_does_not_leak(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise OSError("RAW_ERROR_SECRET")

    monkeypatch.setattr(cli.os, "link", fail)
    assert MockSources().run(tmp_path / "result.json") == 1
    assert not list(tmp_path.iterdir())
    assert "RAW_ERROR_SECRET" not in capsys.readouterr().err


def test_insecure_parent_after_research_does_not_publish(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = cli.research_candidates

    async def make_insecure(*args: Any, **kwargs: Any) -> Any:
        result = await original(*args, **kwargs)
        tmp_path.chmod(0o777)
        return result

    monkeypatch.setattr(cli, "research_candidates", make_insecure)
    assert MockSources().run(tmp_path / "result.json") != 0
    assert not list(tmp_path.iterdir())


def test_temp_collision_is_not_deleted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fixed = UUID("00000000-0000-0000-0000-000000000001")
    directory = tmp_path / f".github-candidates-{fixed.hex}"
    directory.mkdir()
    monkeypatch.setattr(cli, "uuid4", lambda: fixed)
    assert MockSources().run(tmp_path / "result.json") == 1
    assert directory.is_dir()


def test_parent_descriptor_opened_before_research(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = cli.research_candidates
    opened: list[int] = []
    real_open = os.open

    def record_open(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        fd = real_open(path, flags, *args, **kwargs)
        if path == tmp_path:
            opened.append(fd)
        return fd

    async def assert_open(*args: Any, **kwargs: Any) -> Any:
        assert opened and os.fstat(opened[0]).st_ino == tmp_path.stat().st_ino
        return await original(*args, **kwargs)

    monkeypatch.setattr(cli.os, "open", record_open)
    monkeypatch.setattr(cli, "research_candidates", assert_open)
    assert MockSources().run(tmp_path / "result.json") == 0


def test_argument_errors_sanitize_and_do_not_prompt(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--output", "SECRET.json", "--unknown=SECRET"], env={}) == 2
    assert "SECRET" not in capsys.readouterr().err
    assert cli.main([], env={}) == 2
    with pytest.raises(SystemExit) as error:
        cli.main(["--help"], env={})
    assert error.value.code == 0
    assert "RESEARCH_QUERY" in capsys.readouterr().out
