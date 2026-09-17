from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from orkg_system.domain import Evidence, OrkgResource, SearchQuery


def test_search_query_has_safe_page_bounds() -> None:
    query = SearchQuery(text="graph", page=1, page_size=20)

    assert query.text == "graph"
    assert query.page_size == 20


def test_search_query_rejects_unbounded_page_size() -> None:
    with pytest.raises(ValidationError):
        SearchQuery(text="graph", page_size=101)


def test_resource_requires_a_non_empty_title() -> None:
    with pytest.raises(ValidationError):
        OrkgResource(
            resource_id="R1",
            title="",
            retrieved_at=datetime.now(UTC),
        )


def test_evidence_requires_source_and_quote() -> None:
    with pytest.raises(ValidationError):
        Evidence(source_id="", quote="some quote")
