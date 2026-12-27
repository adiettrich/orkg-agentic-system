import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from orkg_system.adapters.orkg import OrkgClientError, OrkgResponseError
from orkg_system.adapters.orkg.papers import PaperPage, RawResponse
from orkg_system.domain import OrkgResource, SearchQuery
from orkg_system.workflows.manual_research import main, run_manual_research


class FakeClient:
    def __init__(
        self,
        page: PaperPage | None = None,
        error: Exception | None = None,
        **kwargs: Any,
    ) -> None:
        self.page = page
        self.error = error
        self.kwargs = kwargs
        self.queries: list[SearchQuery] = []

    async def __aenter__(self) -> "FakeClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def search_papers(self, query: SearchQuery) -> PaperPage:
        self.queries.append(query)
        if self.error is not None:
            raise self.error
        assert self.page is not None
        return self.page


class Factory:
    def __init__(self, page: PaperPage | None = None, error: Exception | None = None) -> None:
        self.page = page
        self.error = error
        self.instances: list[FakeClient] = []

    def __call__(self, **kwargs: Any) -> FakeClient:
        instance = FakeClient(page=self.page, error=self.error, **kwargs)
        self.instances.append(instance)
        return instance


def resource(
    resource_id: str,
    *,
    doi: str | None = None,
    publication_url: str | None = None,
) -> OrkgResource:
    return OrkgResource(
        resource_id=resource_id,
        doi=doi,
        title=f"Title for {resource_id}",
        abstract=None,
        authors=["Ada Lovelace", "Grace Hopper"],
        source_url=publication_url,
        retrieved_at=datetime(2025, 1, 1, 12, 0, tzinfo=UTC),
    )


def page(*resources: OrkgResource) -> PaperPage:
    return PaperPage(
        resources=tuple(resources),
        page=1,
        page_size=20,
        total_pages=3,
        total_elements=41,
        raw=RawResponse(
            body=b'{"redacted": true}',
            request_url="https://orkg.org/api/papers?title=knowledge+graph&page=0&size=20",
            retrieved_at=datetime(2025, 1, 1, 12, 0, tzinfo=UTC),
            content_type="application/vnd.orkg.paper.v2+json",
            status_code=200,
        ),
    )


async def test_run_manual_research_writes_expected_json(tmp_path: Path) -> None:
    output = tmp_path / "manual-research.json"
    client_factory = Factory(
        page=page(
            resource("R100", doi="10.1000/example", publication_url="https://example.org/paper"),
            resource("R200"),
        )
    )

    artifact = await run_manual_research(
        query_text="  knowledge\n graph  ",
        output_path=str(output),
        client_factory=client_factory,
    )

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert artifact.query.text == "knowledge graph"
    assert payload["schema_version"] == "1.0"
    assert payload["workflow"] == "manual_orkg_title_search"
    assert payload["query"] == {
        "text": "knowledge graph",
        "page": 1,
        "page_size": 20,
        "semantics": {
            "search_field": "title",
            "pages_fetched": 1,
            "relevance_assessment": "not_performed",
        },
    }
    assert payload["source"] == {
        "system": "ORKG",
        "access": "public-read-only",
        "endpoint": "https://orkg.org/api/papers",
        "retrieved_at": "2025-01-01T12:00:00Z",
        "returned_results": 2,
        "returned_page_size": 20,
        "total_elements": 41,
        "total_pages": 3,
        "has_next": True,
    }
    assert payload["result_count"] == 2
    assert payload["results"] == [
        {
            "orkg_paper_id": "R100",
            "doi": "10.1000/example",
            "title": "Title for R100",
            "authors": ["Ada Lovelace", "Grace Hopper"],
            "publication_url": "https://example.org/paper",
            "retrieved_at": "2025-01-01T12:00:00Z",
        },
        {
            "orkg_paper_id": "R200",
            "doi": None,
            "title": "Title for R200",
            "authors": ["Ada Lovelace", "Grace Hopper"],
            "publication_url": None,
            "retrieved_at": "2025-01-01T12:00:00Z",
        },
    ]
    assert "request_url" not in output.read_text(encoding="utf-8")
    assert "redacted" not in output.read_text(encoding="utf-8")
    assert any("ungeprüft" in notice for notice in payload["notices"])
    assert any("nicht vollständig" in notice for notice in payload["notices"])
    assert any("keine automatische Relevanzbewertung" in notice for notice in payload["notices"])
    assert any("ORKG-Paper-ID und DOI" in notice for notice in payload["notices"])
    assert any("nicht im Artefakt archiviert" in notice for notice in payload["notices"])

    instance = client_factory.instances[0]
    assert instance.kwargs == {
        "base_url": "https://orkg.org",
        "timeout_seconds": 10.0,
        "max_retries": 2,
        "requests_per_second": 0.5,
        "max_wait_seconds": 30.0,
    }
    assert instance.queries == [SearchQuery(text="knowledge graph", page=1, page_size=20)]


@pytest.mark.parametrize(
    ("query_text", "page_size", "message"),
    [
        ("   ", 20, "blank"),
        ("knowledge graph", 21, "page_size"),
        ("x" * 501, 20, "500 characters"),
    ],
)
async def test_run_manual_research_rejects_invalid_input(
    tmp_path: Path,
    query_text: str,
    page_size: int,
    message: str,
) -> None:
    output = tmp_path / "manual-research.json"

    with pytest.raises(ValueError, match=message):
        await run_manual_research(
            query_text=query_text,
            output_path=str(output),
            page_size=page_size,
            client_factory=Factory(page=page(resource("R100"))),
        )

    assert not output.exists()


async def test_run_manual_research_rejects_other_origins(tmp_path: Path) -> None:
    output = tmp_path / "manual-research.json"
    factory = Factory(page=page(resource("R100")))
    with pytest.raises(ValueError, match="only the public ORKG origin"):
        await run_manual_research(
            query_text="knowledge graph",
            output_path=str(output),
            base_url="https://example.org",
            client_factory=factory,
        )
    assert not output.exists()
    assert not factory.instances


async def test_run_manual_research_keeps_output_absent_on_client_error(tmp_path: Path) -> None:
    output = tmp_path / "manual-research.json"

    with pytest.raises(OrkgClientError):
        await run_manual_research(
            query_text="knowledge graph",
            output_path=str(output),
            client_factory=Factory(error=OrkgClientError("boom")),
        )

    assert not output.exists()


def test_main_reads_query_from_env_and_returns_zero(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "manual-research.json"
    monkeypatch.setenv("ORKG_RESEARCH_QUERY", "knowledge graph")

    exit_code = main(
        ["--output", str(output)],
        client_factory=Factory(page=page(resource("R100"))),
    )

    assert exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["query"]["text"] == "knowledge graph"


def test_main_returns_nonzero_without_exposing_raw_payload(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "manual-research.json"
    monkeypatch.setenv("ORKG_RESEARCH_QUERY", "knowledge graph")
    error = OrkgResponseError("invalid ORKG paper page")
    error.raw = RawResponse(
        body=b'secret-raw-response',
        request_url="https://orkg.org/api/papers?title=knowledge+graph&page=0&size=20",
        retrieved_at=datetime(2025, 1, 1, 12, 0, tzinfo=UTC),
        content_type="application/json",
        status_code=200,
    )

    exit_code = main(["--output", str(output)], client_factory=Factory(error=error))

    captured = capsys.readouterr()
    assert exit_code == 1
    assert not output.exists()
    assert "secret-raw-response" not in captured.err
    assert "invalid ORKG paper page" not in captured.err
    assert "invalid response" in captured.err


def test_main_returns_validation_error_for_missing_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "manual-research.json"
    monkeypatch.delenv("ORKG_RESEARCH_QUERY", raising=False)

    exit_code = main(["--output", str(output)], client_factory=Factory(page=page(resource("R100"))))

    captured = capsys.readouterr()
    assert exit_code == 2
    assert not output.exists()
    assert "environment variable ORKG_RESEARCH_QUERY is required" in captured.err
