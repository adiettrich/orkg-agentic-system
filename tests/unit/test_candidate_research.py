"""Offline workflow tests, including real adapters behind HTTP mock transports."""

import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError

from orkg_system.adapters.arxiv import ArxivClient
from orkg_system.adapters.openalex import OpenAlexClient, OpenAlexRateLimitError
from orkg_system.adapters.orkg import OrkgPaperClient
from orkg_system.workflows import candidate_research as workflow

_DESCRIPTION = "Sensitive local research question: kg question answering"
_PHRASE = "knowledge graph"
_FEED = """<feed xmlns="http://www.w3.org/2005/Atom"
 xmlns:arxiv="http://arxiv.org/schemas/atom" xmlns:o="http://a9.com/-/spec/opensearch/1.1/">
 <o:totalResults>2</o:totalResults><o:startIndex>0</o:startIndex>
 <o:itemsPerPage>1</o:itemsPerPage>
 <entry><id>http://arxiv.org/abs/2401.01234v2</id><title>Fixture preprint</title>
 <summary>First line\n  second line</summary><author><name>Example author</name></author>
 <published>2024-01-01T00:00:00Z</published><updated>2024-02-01T00:00:00Z</updated>
 <arxiv:doi>10.1234/example</arxiv:doi></entry></feed>"""


def orkg_json() -> dict[str, Any]:
    return {
        "content": [{
            "id": "R123", "title": "Fixture ORKG paper", "authors": [{"name": "A"}],
            "identifiers": {"doi": ["10.1234/example"]}, "publication_info": {"url": None},
            "abstract": "Ignored by ORKG adapter",
        }],
        "page": {"number": 0, "size": 1, "total_elements": 2, "total_pages": 2},
    }


def openalex_json() -> dict[str, Any]:
    return {
        "meta": {"count": 1, "page": 1, "per_page": 5},
        "results": [{
            "id": "https://openalex.org/W123",
            "doi": "https://doi.org/10.1234/example",
            "title": "Fixture OpenAlex paper",
            "authorships": [{"author": {"display_name": "Example author"}}],
            "is_authors_truncated": False,
            "publication_date": "2024-03-01",
            "publication_date_precision": "month",
            "publication_year": 2024,
            "abstract_inverted_index": {"Graph": [0, 2], "knowledge": [1]},
            "unmapped_private_field": "RAW_OPENALEX_SECRET",
        }],
    }


class MockSources:
    def __init__(
        self, *, orkg_status: int = 200, arxiv_status: int = 200, openalex_status: int = 200
    ) -> None:
        self.requests: list[httpx.Request] = []
        self.orkg_status = orkg_status
        self.arxiv_status = arxiv_status
        self.openalex_status = openalex_status
        self.openalex_data = openalex_json()
        self.orkg_headers: dict[str, str] = {}
        self.arxiv_headers: dict[str, str] = {}
        self.openalex_headers: dict[str, str] = {}
        self.settings: list[tuple[str, dict[str, Any]]] = []

    def _handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "orkg.org":
            return httpx.Response(self.orkg_status, json=orkg_json(), headers=self.orkg_headers)
        if request.url.host == "export.arxiv.org":
            return httpx.Response(
                self.arxiv_status, text=_FEED if self.arxiv_status == 200 else "SECRET",
                headers=self.arxiv_headers,
            )
        if request.url.host == "api.openalex.org":
            if self.openalex_status != 200:
                return httpx.Response(
                    self.openalex_status, text="SECRET", headers=self.openalex_headers
                )
            return httpx.Response(200, json=self.openalex_data)
        pytest.fail(f"Unexpected mock request host: {request.url.host}")

    def orkg(self, **kwargs: Any) -> OrkgPaperClient:
        self.settings.append(("orkg", kwargs))
        return OrkgPaperClient(transport=httpx.MockTransport(self._handler), **kwargs)

    def arxiv(self, **kwargs: Any) -> ArxivClient:
        self.settings.append(("arxiv", kwargs))
        return ArxivClient(transport=httpx.MockTransport(self._handler), **kwargs)

    def openalex(self, **kwargs: Any) -> OpenAlexClient:
        self.settings.append(("openalex", kwargs))
        return OpenAlexClient(transport=httpx.MockTransport(self._handler), **kwargs)

    def main(self, argv: list[str]) -> int:
        return workflow.main(
            argv, orkg_factory=self.orkg, arxiv_factory=self.arxiv,
            openalex_factory=self.openalex,
        )


def inputs(monkeypatch: pytest.MonkeyPatch, *values: str) -> None:
    iterator = iter(values)
    monkeypatch.setattr("builtins.input", lambda _: next(iterator))


def test_successful_cli_with_separate_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "results.json"
    inputs(monkeypatch, _DESCRIPTION, "  knowledge   graph ")
    monkeypatch.setenv("OPENALEX_API_KEY", "ENVIRONMENT_SECRET")
    mock = MockSources()
    assert mock.main(["--output", str(output)]) == 0
    output_text = output.read_text(encoding="utf-8")
    artifact = json.loads(output_text)
    assert artifact["schema_version"] == "2.0"
    assert artifact["research_description"] == _DESCRIPTION
    assert artifact["search_phrase"] == _PHRASE
    assert artifact["relevance_assessment"] == artifact["ranking"] == "not_performed"
    assert mock.settings == [("orkg", {"base_url": "https://orkg.org", "max_retries": 0}),
                             ("arxiv", {"max_retries": 0}),
                             ("openalex", {"max_retries": 0})]
    assert len(mock.requests) == 3
    orkg_req, arxiv_req, openalex_req = mock.requests
    assert [req.method for req in mock.requests] == ["GET"] * 3
    assert [str(req.url.copy_with(query=None)) for req in mock.requests] == [
        "https://orkg.org/api/papers", "https://export.arxiv.org/api/query",
        "https://api.openalex.org/works",
    ]
    assert dict(orkg_req.url.params) == {"title": _PHRASE, "page": "0", "size": "5"}
    assert dict(arxiv_req.url.params) == {
        "search_query": '(ti:"knowledge graph" OR abs:"knowledge graph")',
        "start": "0", "max_results": "5", "sortBy": "submittedDate", "sortOrder": "descending",
    }
    assert dict(openalex_req.url.params) == {
        "search": _PHRASE, "page": "1", "per_page": "5", "sort": "publication_date:desc",
    }
    for request in mock.requests:
        assert _DESCRIPTION not in str(request.url)
        assert _DESCRIPTION.encode() not in request.content
        assert "authorization" not in request.headers and "cookie" not in request.headers
        assert "ENVIRONMENT_SECRET" not in str(request.url) + str(request.headers)
    orkg, arxiv, openalex = artifact["sources"]
    assert [s["system"] for s in artifact["sources"]] == ["ORKG", "arXiv", "OpenAlex"]
    assert [s["endpoint"] for s in artifact["sources"]] == [
        str(req.url.copy_with(query=None)) for req in mock.requests
    ]
    assert [s["actual_query"] for s in artifact["sources"]] == [
        _PHRASE, arxiv_req.url.params["search_query"], _PHRASE,
    ]
    assert [s["search_field"] for s in artifact["sources"]] == [
        "title", "title_or_abstract", "title_abstract_fulltext_keywords",
    ]
    assert [s["source_order"] for s in artifact["sources"]] == [
        "upstream_default", "submitted_date_descending", "publication_date:desc",
    ]
    assert [s["returned_page_size"] for s in artifact["sources"]] == [1, 1, 5]
    assert [s["total_results"] for s in artifact["sources"]] == [2, 2, 1]
    assert [s["has_next"] for s in artifact["sources"]] == [True, True, False]
    assert all(s["requested_page_size"] == 5 and s["page_index"] == 0
               and s["pages_fetched"] == 1 and s["retrieved_at"] for s in artifact["sources"])
    first, second, third = (source["candidates"][0] for source in artifact["sources"])
    assert [c["orkg_paper_id"] for c in (first, second, third)] == ["R123", None, None]
    assert [c["arxiv_id"] for c in (first, second, third)] == [None, "2401.01234", None]
    assert [c["openalex_id"] for c in (first, second, third)] == [None, None, "W123"]
    assert [c["arxiv_version"] for c in (first, second, third)] == [None, "v2", None]
    assert all(c["doi"] == "10.1234/example" for c in (first, second, third))  # not merged
    assert first["relevance"] == "not_assessable" and first["abstract"] is None
    assert first["abstract_origin"] is None
    assert second["relevance"] == "not_assessed" and second["abstract_origin"] == "source"
    assert second["abstract"] == "First line\n  second line"
    assert second["published"].startswith("2024-01-01T00:00:00")
    assert second["updated"].startswith("2024-02-01T00:00:00")
    assert third["title"] == "Fixture OpenAlex paper" and third["authors"] == ["Example author"]
    assert third["authors_truncated"] is False and third["url"] == "https://openalex.org/W123"
    assert third["abstract"] == "Graph knowledge Graph"
    assert third["abstract_origin"] == "reconstructed_index"
    assert third["relevance"] == "not_assessed" and "rekonstruiert" in third["uncertainty"]
    assert third["publication_date"] == "2024-03-01"
    assert third["publication_date_precision"] == "month"
    assert all(c["retrieved_at"] == s["retrieved_at"] for c, s in zip(
        (first, second, third), (orkg, arxiv, openalex), strict=True
    ))
    for forbidden in ("raw_body", "abstract_inverted_index", "Ignored by ORKG adapter",
                      "RAW_OPENALEX_SECRET", "ENVIRONMENT_SECRET", '"score"', '"evidence"'):
        assert forbidden not in output_text
    terminal = capsys.readouterr().out
    assert "Keine Relevanzbewertung" in terminal
    assert '"R123"' in terminal and '"2401.01234v2"' in terminal and '"W123"' in terminal
    assert '"10.1234/example"' in terminal and "weitere Seite: True" in terminal
    assert "RAW_OPENALEX_SECRET" not in terminal and _DESCRIPTION not in terminal
    assert any("untrusted" in notice for notice in artifact["notices"])
    assert any("rekonstruiert" in notice for notice in artifact["notices"])


def test_openalex_missing_optional_metadata_stays_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "result.json"
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    mock.openalex_data["results"] = [{"id": "https://openalex.org/W9"}]
    assert mock.main(["--output", str(output)]) == 0
    candidate = json.loads(output.read_text())["sources"][2]["candidates"][0]
    for field in ("title", "authors", "authors_truncated", "doi", "abstract",
                  "abstract_origin", "publication_date", "publication_year",
                  "publication_date_precision"):
        assert candidate[field] is None
    assert candidate["openalex_id"] == "W9" and candidate["relevance"] == "not_assessable"
    assert candidate["url"] == "https://openalex.org/W9"


def test_openalex_date_without_year_keeps_year_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "result.json"
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    del mock.openalex_data["results"][0]["publication_year"]
    assert mock.main(["--output", str(output)]) == 0
    raw = output.read_text()
    artifact = workflow.CandidateResearchArtifact.model_validate_json(raw)
    result = artifact.sources[2].candidates[0]
    assert result.publication_date == "2024-03-01"
    assert result.publication_date_precision == "month" and result.publication_year is None
    restored = workflow.CandidateResearchArtifact.model_validate_json(artifact.model_dump_json())
    assert restored == artifact


def test_no_file_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    assert mock.main([]) == 0
    assert len(mock.requests) == 3
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(("bad", "expected_calls"), [("orkg", 1), ("arxiv", 2), ("openalex", 3)])
def test_failure_discards_all_sources_and_sanitizes(
    bad: str, expected_calls: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "result.json"
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources(orkg_status=503 if bad == "orkg" else 200,
                       arxiv_status=503 if bad == "arxiv" else 200,
                       openalex_status=503 if bad == "openalex" else 200)
    assert mock.main(["--output", str(output)]) == 1
    captured = capsys.readouterr()
    assert len(mock.requests) == expected_calls
    assert not output.exists() and not list(tmp_path.iterdir())
    for secret in ("SECRET", "Fixture ORKG paper", "Fixture preprint", "Fixture OpenAlex paper"):
        assert secret not in captured.out and secret not in captured.err
    assert "fehlgeschlagen" in captured.err
    assert "Keine Relevanzbewertung" not in captured.out


def test_openalex_invalid_page_discards_prior_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "result.json"
    mock = MockSources()
    mock.openalex_data["results"][0]["id"] = "https://invalid.example/W9"
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    assert mock.main(["--output", str(output)]) == 1
    captured = capsys.readouterr()
    assert len(mock.requests) == 3 and not list(tmp_path.iterdir())
    assert "OpenAlex-Abfrage fehlgeschlagen" in captured.err
    assert "RAW_OPENALEX_SECRET" not in captured.out + captured.err
    assert "Fixture ORKG paper" not in captured.out and "Fixture preprint" not in captured.out


@pytest.mark.parametrize("description,phrase", [
    ("", "graph"), (" " * 2001, "graph"), ("x" * 2001, "graph"),
    ("x", ""), ("x", "a" * 121), ("x", 'graph" OR all:x'),
    ("x", "--"), ("x", "gráph"), ("x", "foo:bar"),
    ("x", "graph AND rdf"), ("x", "AND"), ("x", "graph-AND-rdf"),
])
def test_invalid_input_never_calls_source(
    description: str, phrase: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs(monkeypatch, description, phrase)
    mock = MockSources()
    assert mock.main([]) == 2
    assert not mock.settings and not mock.requests


def test_artifact_validation_rejects_missing_unknown_and_ratings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "result.json"
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    assert MockSources().main(["--output", str(output)]) == 0
    data = json.loads(output.read_text())

    def validate_failure() -> None:
        with pytest.raises(ValidationError):
            workflow.CandidateResearchArtifact.model_validate(data)

    candidate = data["sources"][2]["candidates"][0]
    candidate["score"] = 0.9
    validate_failure()
    del candidate["score"]
    candidate["evidence"] = "invented"
    validate_failure()
    del candidate["evidence"]
    candidate["relevance"] = "relevant"
    validate_failure()
    candidate["relevance"] = "not_assessed"
    candidate["abstract_origin"] = "source"
    validate_failure()
    candidate["abstract_origin"] = "reconstructed_index"
    del candidate["title"]
    validate_failure()
    candidate["title"] = None  # explicitly unknown is different from absent
    workflow.CandidateResearchArtifact.model_validate(data)
    data["sources"][2]["unexpected"] = "value"
    validate_failure()
    del data["sources"][2]["unexpected"]
    data["unexpected"] = "value"
    validate_failure()
    del data["unexpected"]
    data["relevance_assessment"] = "performed"
    validate_failure()
    data["relevance_assessment"] = "not_performed"
    data["ranking"] = "performed"
    validate_failure()
    data["ranking"] = "not_performed"
    del data["sources"][2]
    validate_failure()


@pytest.mark.parametrize("name", ["exists.json", "broken.json", "wrong.txt"])
def test_output_validation_rejects_existing_files_symlinks_and_non_json(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / name
    target = tmp_path / "target"
    if name == "exists.json":
        path.write_text("keep")
    elif name == "broken.json":
        path.symlink_to(target)
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    assert mock.main(["--output", str(path)]) == 2
    assert not mock.settings
    if name == "exists.json":
        assert path.read_text() == "keep"
    if name == "broken.json":
        assert path.is_symlink() and not target.exists()


def test_race_never_clobbers_existing_or_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "result.json"
    target = tmp_path / "target"
    target.write_text("original")
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    original = workflow._write_new_json

    def raced(
        output: Path, artifact: workflow.CandidateResearchArtifact, *, parent_fd: int
    ) -> None:
        output.symlink_to(target)
        original(output, artifact, parent_fd=parent_fd)

    monkeypatch.setattr(workflow, "_write_new_json", raced)
    assert mock.main(["--output", str(path)]) == 1
    assert path.is_symlink() and target.read_text() == "original"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["result.json", "target"]


def test_output_failure_does_not_publish_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "result.json"
    mock = MockSources()
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)

    def fail_output(_: workflow.CandidateResearchArtifact) -> None:
        raise BrokenPipeError("closed terminal")

    monkeypatch.setattr(workflow, "_print_summary", fail_output)
    assert mock.main(["--output", str(path)]) == 1
    assert not path.exists()


def test_flush_failure_does_not_publish_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "result.json"
    mock = MockSources()
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)

    def fail_flush() -> None:
        raise BrokenPipeError("closed terminal")

    with monkeypatch.context() as patch:
        patch.setattr(workflow.sys.stdout, "flush", fail_flush)
        assert mock.main(["--output", str(path)]) == 1
    assert not path.exists()


def test_insecure_parent_rejected_before_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    tmp_path.chmod(0o777)
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    assert mock.main(["--output", str(tmp_path / "result.json")]) == 2
    assert not mock.settings


def test_existing_temp_directory_is_not_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixed = UUID("00000000-0000-0000-0000-000000000001")
    directory = tmp_path / f".candidate-research-{fixed.hex}"
    directory.mkdir()
    mock = MockSources()
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    monkeypatch.setattr(workflow, "uuid4", lambda: fixed)
    assert mock.main(["--output", str(tmp_path / "result.json")]) == 1
    assert directory.is_dir()


def test_parent_symlink_is_resolved_before_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent = tmp_path / "real"
    parent.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(parent, target_is_directory=True)
    mock = MockSources()
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    assert mock.main(["--output", str(alias / "result.json")]) == 0
    assert (parent / "result.json").is_file()


def test_rate_limit_aborts_and_warns_operator(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources(arxiv_status=429)
    assert mock.main([]) == 1
    assert len(mock.requests) == 2
    assert "nicht unmittelbar erneut starten" in capsys.readouterr().err


@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize(("header", "expected"), [
    ("4", "4 Sekunden"), ("86401", "mehr als 86400 Sekunden"),
    ("9999999999999999999999999", "unbekannt"), ("invalid-SECRET", "unbekannt"),
    (None, "unbekannt"),
])
def test_openalex_cooldown_is_sanitized_and_discards_all(
    status: int, header: str | None, expected: str, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "result.json"
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources(openalex_status=status)
    if header is not None:
        mock.openalex_headers["Retry-After"] = header
    assert mock.main(["--output", str(output)]) == 1
    captured = capsys.readouterr()
    assert len(mock.requests) == 3 and not list(tmp_path.iterdir())
    assert mock.settings[-1] == ("openalex", {"max_retries": 0})
    assert f"Server-Wartezeit: {expected}" in captured.err
    assert "Nicht unmittelbar erneut starten" in captured.err
    if expected == "unbekannt":
        assert "nicht erneut starten, bevor" in captured.err
    assert "SECRET" not in captured.out + captured.err
    assert "Fixture" not in captured.out + captured.err


@pytest.mark.parametrize(("seconds", "expected"), [
    (0.01, "1 Sekunden"), (1.1, "2 Sekunden"), (86400.0, "86400 Sekunden"),
    (86400.01, "mehr als 86400 Sekunden"), (float("inf"), "unbekannt"),
    (float("nan"), "unbekannt"), (-1.0, "unbekannt"), (None, "unbekannt"),
])
def test_openalex_cooldown_exception_rounds_and_handles_unknown(
    seconds: float | None, expected: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    async def fail(*args: object, **kwargs: object) -> None:
        raise OpenAlexRateLimitError("SECRET", retry_after_seconds=seconds)

    monkeypatch.setattr(OpenAlexClient, "search_works", fail)
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    mock = MockSources()
    assert mock.main(["--output", str(tmp_path / "result.json")]) == 1
    captured = capsys.readouterr()
    assert len(mock.requests) == 2 and not list(tmp_path.iterdir())
    assert f"Server-Wartezeit: {expected}" in captured.err
    assert "SECRET" not in captured.out + captured.err


@pytest.mark.parametrize(("source", "status", "header", "expected"), [
    (source, status, header, expected)
    for source in ("ORKG", "arXiv")
    for status in (429, 503)
    for header, expected in [
        ("0", "0 Sekunden"), ("5", "5 Sekunden"),
        ("9999999999999999999999999", "unbekannt"),
        ("invalid-SECRET", "unbekannt"), (None, "unbekannt"),
        ("Wed, 01 Jan 2020 00:00:00 GMT", "0 Sekunden"),
    ]
])
def test_orkg_arxiv_cooldown_cli_is_sanitized_and_aborts(
    source: str, status: int, header: str | None, expected: str, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mock = MockSources(orkg_status=status if source == "ORKG" else 200,
                       arxiv_status=status if source == "arXiv" else 200)
    if header is not None:
        (mock.orkg_headers if source == "ORKG" else mock.arxiv_headers)["Retry-After"] = header
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    assert mock.main(["--output", str(tmp_path / "result.json")]) == 1
    captured = capsys.readouterr()
    assert len(mock.requests) == (1 if source == "ORKG" else 2)
    assert not list(tmp_path.iterdir())
    assert f"{source}-Abfrage fehlgeschlagen" in captured.err
    assert f"Server-Wartezeit: {expected}" in captured.err
    assert "nicht unmittelbar erneut starten" in captured.err.lower()
    assert "SECRET" not in captured.out + captured.err
    if expected == "unbekannt":
        assert "nicht erneut starten, bevor" in captured.err


@pytest.mark.parametrize("source", ["ORKG", "arXiv"])
@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize("header", [None, "invalid-SECRET"])
async def test_research_error_contains_unknown_server_delay(
    source: str, status: int, header: str | None,
) -> None:
    mock = MockSources(orkg_status=status if source == "ORKG" else 200,
                       arxiv_status=status if source == "arXiv" else 200)
    if header is not None:
        (mock.orkg_headers if source == "ORKG" else mock.arxiv_headers)["Retry-After"] = header
    with pytest.raises(workflow.ResearchError) as exc:
        await workflow.research_candidates(
            _DESCRIPTION, _PHRASE, orkg_factory=mock.orkg, arxiv_factory=mock.arxiv,
            openalex_factory=mock.openalex,
        )
    assert exc.value.source == source and exc.value.retry_after_seconds is None
    assert "Server-Wartezeit: unbekannt" in str(exc.value)
    assert "nicht erneut starten, bevor" in str(exc.value)
    assert "SECRET" not in str(exc.value)
    assert len(mock.requests) == (1 if source == "ORKG" else 2)


@pytest.mark.parametrize("source", ["ORKG", "arXiv"])
async def test_research_error_contains_structured_source_and_future_delay(source: str) -> None:
    mock = MockSources(orkg_status=503 if source == "ORKG" else 200,
                       arxiv_status=503 if source == "arXiv" else 200)
    header = format_datetime(datetime.now(UTC) + timedelta(seconds=60))
    (mock.orkg_headers if source == "ORKG" else mock.arxiv_headers)["Retry-After"] = header
    with pytest.raises(workflow.ResearchError) as exc:
        await workflow.research_candidates(
            _DESCRIPTION, _PHRASE, orkg_factory=mock.orkg, arxiv_factory=mock.arxiv,
            openalex_factory=mock.openalex,
        )
    assert exc.value.source == source
    assert exc.value.retry_after_seconds is not None
    assert 58 <= exc.value.retry_after_seconds <= 60
    assert "Server-Wartezeit: " in str(exc.value) and header not in str(exc.value)
    assert len(mock.requests) == (1 if source == "ORKG" else 2)


def test_help_is_offline(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        workflow.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--output" in out and "arXiv" in out and "OpenAlex" in out
    assert "Relevanzbewertung" in out


def test_untrusted_title_is_escaped_in_terminal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    mock = MockSources()
    original = mock._handler

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "orkg.org":
            data = orkg_json()
            data["content"][0]["title"] = "\x1b[31mUnsafe"
            return httpx.Response(200, json=data)
        return original(request)

    monkeypatch.setattr(mock, "_handler", handler)
    inputs(monkeypatch, _DESCRIPTION, _PHRASE)
    assert mock.main([]) == 0
    assert "\x1b" not in capsys.readouterr().out
