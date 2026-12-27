"""Versioned artifact contract using synthetic data only; no network."""

import json
from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from orkg_system.workflows.candidate_research import (
    Candidate,
    CandidateResearchArtifact,
    SourceResult,
)

_NOW = datetime(2025, 1, 1, tzinfo=UTC)


def candidate(source: str, abstract: str | None) -> Candidate:
    return Candidate.model_validate({
        "source": source, "orkg_paper_id": "R1" if source == "ORKG" else None,
        "arxiv_id": "2401.01234" if source == "arXiv" else None,
        "arxiv_version": "v1" if source == "arXiv" else None,
        "openalex_id": "W1" if source == "OpenAlex" else None,
        "url": "https://openalex.org/W1" if source == "OpenAlex" else None,
        "doi": "10.1234/fixture", "title": "Fixture", "authors": ["Example"],
        "abstract": abstract,
        "abstract_origin": ("reconstructed_index" if source == "OpenAlex" else "source")
        if abstract is not None else None,
        "retrieved_at": _NOW,
        "relevance": "not_assessed" if abstract and abstract.strip() else "not_assessable",
        "uncertainty": "Not reviewed.",
    })


def source(system: str, paper: Candidate) -> SourceResult:
    settings = {
        "ORKG": ("https://orkg.org/api/papers", "title", "upstream_default", "graph"),
        "arXiv": ("https://export.arxiv.org/api/query", "title_or_abstract",
                  "submitted_date_descending", '(ti:"graph" OR abs:"graph")'),
        "OpenAlex": ("https://api.openalex.org/works", "title_abstract_fulltext_keywords",
                     "publication_date:desc", "graph"),
    }
    endpoint, field, order, query = settings[system]
    return SourceResult.model_validate({
        "system": system, "endpoint": endpoint, "search_field": field,
        "source_order": order, "actual_query": query,
        "retrieved_at": _NOW, "returned_page_size": 5 if system == "OpenAlex" else 1,
        "total_results": 1, "total_pages": 1 if system == "ORKG" else None,
        "has_next": False, "candidates": [paper],
    })


def artifact() -> CandidateResearchArtifact:
    return CandidateResearchArtifact(
        run_id=UUID("00000000-0000-0000-0000-000000000001"), started_at=_NOW, generated_at=_NOW,
        research_description="local context", search_phrase="graph", notices=["No ranking."],
        sources=[source("ORKG", candidate("ORKG", None)),
                 source("arXiv", candidate("arXiv", "A\n  B")),
                 source("OpenAlex", candidate("OpenAlex", "A B"))],
    )


def test_versioned_json_round_trip_and_separate_identity() -> None:
    result = artifact()
    raw = result.model_dump_json()
    assert CandidateResearchArtifact.model_validate_json(raw) == result
    data = json.loads(raw)
    assert data["schema_version"] == "2.0"
    assert data["run_id"] and data["started_at"] and data["generated_at"]
    assert [s["system"] for s in data["sources"]] == ["ORKG", "arXiv", "OpenAlex"]
    assert [s["candidates"][0]["relevance"] for s in data["sources"]] == [
        "not_assessable", "not_assessed", "not_assessed"
    ]
    assert data["sources"][2]["candidates"][0]["abstract_origin"] == "reconstructed_index"
    assert data["sources"][1]["candidates"][0]["abstract"] == "A\n  B"
    assert all(s["requested_page_size"] == 5 and s["pages_fetched"] == 1 for s in data["sources"])
    assert "raw_body" not in raw and '"score"' not in raw and '"evidence"' not in raw


@pytest.mark.parametrize("mutation", [
    {"relevance": "relevant"}, {"relevance": "not_assessed"},
    {"arxiv_id": "2401.01234"}, {"orkg_paper_id": None}, {"score": 0.9},
])
def test_candidate_rejects_invented_assessment_or_identity(mutation: dict[str, object]) -> None:
    data = candidate("ORKG", None).model_dump()
    data.update(mutation)
    with pytest.raises(ValidationError):
        Candidate.model_validate(data)


def test_rejects_wrong_query_source_and_excess_results() -> None:
    data = artifact().model_dump(mode="json")
    data["sources"][1]["actual_query"] = "different"
    with pytest.raises(ValidationError):
        CandidateResearchArtifact.model_validate(data)
    data = artifact().model_dump(mode="json")
    data["sources"][1]["candidates"][0]["source"] = "ORKG"
    with pytest.raises(ValidationError):
        CandidateResearchArtifact.model_validate(data)
    data = artifact().model_dump(mode="json")
    data["sources"][0]["candidates"] *= 6
    with pytest.raises(ValidationError):
        CandidateResearchArtifact.model_validate(data)


@pytest.mark.parametrize(("location", "field"), [
    ("artifact", "started_at"), ("artifact", "generated_at"),
    ("source", "retrieved_at"), ("candidate", "retrieved_at"),
    ("candidate", "published"), ("candidate", "updated"),
])
def test_artifact_rejects_invalid_timestamp(location: str, field: str) -> None:
    data = artifact().model_dump(mode="json")
    target = {
        "artifact": data,
        "source": data["sources"][1],
        "candidate": data["sources"][1]["candidates"][0],
    }[location]
    target[field] = "2024-02-30T00:00:00Z"
    with pytest.raises(ValidationError):
        CandidateResearchArtifact.model_validate(data)


@pytest.mark.parametrize("mutation", [
    {"publication_date": "2024-02-30"}, {"publication_date": "2024-2-01"},
    {"publication_date": "2024-03-01T00:00:00"}, {"publication_date": "0000-01-01"},
    {"publication_year": 0}, {"publication_year": 10000}, {"publication_year": True},
    {"publication_year": "2024"},
    {"publication_date": "2024-03-01", "publication_year": 2023},
    {"publication_date_precision": "day"},
    {"publication_date": "2024-03-02", "publication_date_precision": "month"},
    {"publication_date": "2024-02-01", "publication_date_precision": "year"},
    {"publication_date": "2024-01-02", "publication_date_precision": "year"},
])
def test_openalex_rejects_invalid_publication_metadata(mutation: dict[str, object]) -> None:
    data = candidate("OpenAlex", None).model_dump()
    data.update(mutation)
    with pytest.raises(ValidationError):
        Candidate.model_validate(data)


@pytest.mark.parametrize("metadata", [
    {"publication_date": "2024-02-29", "publication_date_precision": "day"},
    {"publication_date": "2024-03-01", "publication_date_precision": "month"},
    {"publication_date": "2024-01-01", "publication_date_precision": "year"},
    {"publication_year": 2024}, {"publication_date": "2024-03-01"},
    {"publication_date": "2024-03-01", "publication_year": 2024},
])
def test_openalex_date_metadata_roundtrips_with_optional_year(
    metadata: dict[str, object],
) -> None:
    data = candidate("OpenAlex", None).model_dump()
    data.update(metadata)
    result = Candidate.model_validate(data)
    assert Candidate.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(("system", "mutation"), [
    ("ORKG", {"orkg_paper_id": "bad id"}), ("ORKG", {"orkg_paper_id": "R" * 257}),
    ("ORKG", {"arxiv_id": ""}), ("ORKG", {"publication_year": 2024}),
    ("arXiv", {"arxiv_id": "arbitrary"}), ("arXiv", {"arxiv_id": "2401.01234v1"}),
    ("arXiv", {"arxiv_id": "2413.01234"}), ("arXiv", {"arxiv_version": "v0"}),
    ("arXiv", {"arxiv_version": ""}), ("arXiv", {"openalex_id": ""}),
    ("OpenAlex", {"openalex_id": "W0"}), ("OpenAlex", {"openalex_id": "W01"}),
    ("OpenAlex", {"openalex_id": "https://openalex.org/W1"}),
    ("OpenAlex", {"openalex_id": "W" + "1" * 21}),
    ("OpenAlex", {"orkg_paper_id": ""}),
    ("OpenAlex", {"url": "https://example.org/W1"}),
    ("OpenAlex", {"published": "2024-01-01T00:00:00Z"}),
    ("arXiv", {"published": "2024-01-01T00:00:00"}),
])
def test_invalid_source_identifiers_and_metadata(
    system: str, mutation: dict[str, object],
) -> None:
    data = candidate(system, None).model_dump()
    data.update(mutation)
    with pytest.raises(ValidationError):
        Candidate.model_validate(data)


@pytest.mark.parametrize(("system", "mutation"), [
    ("ORKG", {"total_pages": None}), ("ORKG", {"total_pages": 0}),
    ("ORKG", {"returned_page_size": 0}), ("ORKG", {"has_next": True}),
    ("ORKG", {"total_pages": 2, "has_next": False}),
    ("arXiv", {"total_pages": 1}), ("arXiv", {"total_results": 2, "has_next": False}),
    ("arXiv", {"has_next": True}), ("arXiv", {"returned_page_size": 2, "total_results": 2,
                                   "has_next": True}),
    ("OpenAlex", {"total_pages": 1}), ("OpenAlex", {"returned_page_size": 1}),
    ("OpenAlex", {"total_results": 2, "has_next": True}),
    ("OpenAlex", {"has_next": True}),
])
def test_source_rejects_inconsistent_page_metadata(
    system: str, mutation: dict[str, object],
) -> None:
    data = source(system, candidate(system, None)).model_dump()
    data.update(mutation)
    with pytest.raises(ValidationError):
        SourceResult.model_validate(data)


@pytest.mark.parametrize("system", ["arXiv", "OpenAlex"])
def test_source_rejects_duplicate_identity(system: str) -> None:
    data = source(system, candidate(system, None)).model_dump()
    data["candidates"] *= 2
    data.update(returned_page_size=5 if system == "OpenAlex" else 2, total_results=2)
    with pytest.raises(ValidationError):
        SourceResult.model_validate(data)


@pytest.mark.parametrize(("system", "mutation"), [
    ("ORKG", {"candidates": [], "total_results": 0, "total_pages": 1}),
    ("ORKG", {"candidates": [], "total_results": 1, "total_pages": 0}),
    ("arXiv", {"candidates": [], "total_results": 1, "returned_page_size": 0, "has_next": True}),
    ("OpenAlex", {"candidates": [], "total_results": 1, "has_next": True}),
])
def test_source_rejects_inconsistent_empty_page(system: str, mutation: dict[str, object]) -> None:
    data = source(system, candidate(system, None)).model_dump()
    data.update(mutation)
    with pytest.raises(ValidationError):
        SourceResult.model_validate(data)


def test_source_specific_pagination_empty_partial_and_next_pages() -> None:
    for system in ("ORKG", "arXiv", "OpenAlex"):
        data = source(system, candidate(system, None)).model_dump()
        data.update(candidates=[], total_results=0, has_next=False)
        data["total_pages"] = 0 if system == "ORKG" else None
        data["returned_page_size"] = {"ORKG": 1, "arXiv": 0, "OpenAlex": 5}[system]
        assert SourceResult.model_validate_json(SourceResult.model_validate(data).model_dump_json())
    # ORKG uses total_pages, even for a sparse first page, not count < total_results.
    data = source("ORKG", candidate("ORKG", None)).model_dump()
    data.update(total_results=10, total_pages=1, has_next=False)
    assert SourceResult.model_validate(data).has_next is False
    data.update(total_pages=2, has_next=True)
    assert SourceResult.model_validate(data).has_next is True
    # arXiv may report a smaller page than requested.
    data = source("arXiv", candidate("arXiv", None)).model_dump()
    data.update(total_results=2, has_next=True)
    assert SourceResult.model_validate(data).has_next is True
    data = source("OpenAlex", candidate("OpenAlex", None)).model_dump()
    data.update(candidates=[candidate("OpenAlex", None).model_dump() for _ in range(5)],
                total_results=6, has_next=True)
    for index, item in enumerate(data["candidates"], start=1):
        item["openalex_id"] = f"W{index}"
        item["url"] = f"https://openalex.org/W{index}"
    assert SourceResult.model_validate(data).has_next is True


@pytest.mark.parametrize("source_name", ["ORKG", "arXiv", "OpenAlex"])
def test_abstract_provenance_and_optional_title_doi(source_name: str) -> None:
    data = candidate(source_name, "Abstract").model_dump()
    data.update(title=None, doi=None)
    original = Candidate.model_validate(data)
    assert Candidate.model_validate_json(original.model_dump_json()) == original
    data["abstract_origin"] = "source" if source_name == "OpenAlex" else "reconstructed_index"
    with pytest.raises(ValidationError):
        Candidate.model_validate(data)
    data.update(abstract=None, abstract_origin="source", relevance="not_assessable")
    with pytest.raises(ValidationError):
        Candidate.model_validate(data)
