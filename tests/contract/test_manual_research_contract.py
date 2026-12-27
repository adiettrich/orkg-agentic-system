import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from orkg_system.adapters.orkg.papers import PaperPage, RawResponse
from orkg_system.domain import OrkgResource, SearchQuery
from orkg_system.workflows.manual_research import run_manual_research


class FakeClient:
    def __init__(self, page: PaperPage, **kwargs: Any) -> None:
        self.page = page
        self.kwargs = kwargs
        self.queries: list[SearchQuery] = []

    async def __aenter__(self) -> "FakeClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def search_papers(self, query: SearchQuery) -> PaperPage:
        self.queries.append(query)
        return self.page


class Factory:
    def __init__(self, page: PaperPage) -> None:
        self.page = page
        self.instances: list[FakeClient] = []

    def __call__(self, **kwargs: Any) -> FakeClient:
        instance = FakeClient(page=self.page, **kwargs)
        self.instances.append(instance)
        return instance


async def test_manual_research_json_contract_is_stable(tmp_path: Path) -> None:
    output = tmp_path / "manual-research.json"
    research_page = PaperPage(
        resources=(
            OrkgResource(
                resource_id="R100",
                doi="10.1000/example",
                title="Knowledge Graph Search",
                authors=["Ada Lovelace"],
                source_url="https://example.org/paper",
                retrieved_at=datetime(2025, 1, 1, 12, 0, tzinfo=UTC),
            ),
        ),
        page=1,
        page_size=20,
        total_pages=1,
        total_elements=1,
        raw=RawResponse(
            body=b'{"content": []}',
            request_url="https://orkg.org/api/papers?title=knowledge+graph&page=0&size=20",
            retrieved_at=datetime(2025, 1, 1, 12, 0, tzinfo=UTC),
            content_type="application/vnd.orkg.paper.v2+json",
            status_code=200,
        ),
    )
    client_factory = Factory(research_page)

    await run_manual_research(
        query_text="knowledge graph",
        output_path=str(output),
        client_factory=client_factory,
    )

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert set(payload) == {
        "schema_version",
        "workflow",
        "generated_at",
        "query",
        "source",
        "result_count",
        "results",
        "notices",
    }
    assert set(payload["query"]) == {"text", "page", "page_size", "semantics"}
    assert set(payload["query"]["semantics"]) == {
        "search_field",
        "pages_fetched",
        "relevance_assessment",
    }
    assert set(payload["source"]) == {
        "system",
        "access",
        "endpoint",
        "retrieved_at",
        "returned_results",
        "returned_page_size",
        "total_elements",
        "total_pages",
        "has_next",
    }
    assert set(payload["results"][0]) == {
        "orkg_paper_id",
        "doi",
        "title",
        "authors",
        "publication_url",
        "retrieved_at",
    }
    serialized = output.read_text(encoding="utf-8")
    assert "request_url" not in serialized
    assert '"raw"' not in serialized
    assert payload["query"]["semantics"] == {
        "search_field": "title",
        "pages_fetched": 1,
        "relevance_assessment": "not_performed",
    }
    assert client_factory.instances[0].queries == [
        SearchQuery(text="knowledge graph", page=1, page_size=20)
    ]
