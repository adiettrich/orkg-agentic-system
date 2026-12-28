"""Offline contract tests for the independent, allowlisted GitHub artifact."""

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
from orkg_system.workflows.github_candidates import (
    GitHubCandidate,
    GitHubCandidateArtifact,
    project_result,
)

NOW = datetime(2025, 1, 1, tzinfo=UTC)


def original() -> CandidateResearchArtifact:
    configs = [
        ("ORKG", "https://orkg.org/api/papers", "title", "upstream_default", "graph"),
        ("arXiv", "https://export.arxiv.org/api/query", "title_or_abstract",
         "submitted_date_descending", '(ti:"graph" OR abs:"graph")'),
        ("OpenAlex", "https://api.openalex.org/works", "title_abstract_fulltext_keywords",
         "publication_date:desc", "graph"),
    ]
    sources = []
    for system, endpoint, field, order, query in configs:
        present = system != "ORKG"
        candidate = Candidate.model_validate({
            "source": system, "orkg_paper_id": "R1" if system == "ORKG" else None,
            "arxiv_id": "2401.01234" if system == "arXiv" else None,
            "arxiv_version": "v1" if system == "arXiv" else None,
            "openalex_id": "W1" if system == "OpenAlex" else None,
            "url": "https://openalex.org/W1" if system == "OpenAlex" else None,
            "doi": "10.1234/fixture", "title": "Fixture", "authors": None,
            "abstract": "INJECTED_SECRET_ABSTRACT" if present else None,
            "abstract_origin": ("reconstructed_index" if system == "OpenAlex" else "source")
            if present else None,
            "retrieved_at": NOW, "relevance": "not_assessed" if present else "not_assessable",
            "uncertainty": "INJECTED_SECRET_UNCERTAINTY",
        })
        sources.append(SourceResult.model_validate({
            "system": system, "endpoint": endpoint, "search_field": field,
            "source_order": order, "actual_query": query, "retrieved_at": NOW,
            "returned_page_size": 5 if system == "OpenAlex" else 1, "total_results": 1,
            "total_pages": 1 if system == "ORKG" else None, "has_next": False,
            "candidates": [candidate],
        }))
    return CandidateResearchArtifact(
        run_id=UUID("00000000-0000-0000-0000-000000000001"), started_at=NOW, generated_at=NOW,
        research_description="INJECTED_SECRET_DESCRIPTION", search_phrase="graph", sources=sources,
        notices=["INJECTED_SECRET_NOTICE"],
    )


def test_projection_json_contract_and_abstract_removal() -> None:
    result = project_result(original())
    raw = result.model_dump_json()
    data = json.loads(raw)
    assert GitHubCandidateArtifact.model_validate_json(raw) == result
    assert data["schema_version"] == "1.0"
    assert data["workflow"] == "github_manual_candidate_discovery"
    assert data["run_id"] and data["generated_at"] and data["search_phrase"] == "graph"
    assert data["relevance_assessment"] == data["ranking"] == "not_performed"
    assert [s["system"] for s in data["sources"]] == ["ORKG", "arXiv", "OpenAlex"]
    assert [s["candidates"][0]["relevance"] for s in data["sources"]] == [
        "not_assessable", "not_assessed", "not_assessed",
    ]
    assert [s["source_order"] for s in data["sources"]] == [
        "upstream_default", "submitted_date_descending", "publication_date:desc",
    ]
    assert all(s["requested_page_size"] == 5 and s["pages_fetched"] == 1 for s in data["sources"])
    assert [s["candidates"][0]["orkg_paper_id"] for s in data["sources"]] == ["R1", None, None]
    assert data["sources"][1]["candidates"][0]["arxiv_version"] == "v1"
    assert data["sources"][2]["candidates"][0]["openalex_id"] == "W1"
    for forbidden in ("INJECTED_SECRET", '"abstract"', '"abstract_origin"',
                      '"research_description"', '"uncertainty"', '"raw_body"', '"score"'):
        assert forbidden not in raw


@pytest.mark.parametrize(("location", "field", "value"), [
    ("artifact", "research_description", "SECRET"),
    ("artifact", "schema_version", "2.0"),
    ("artifact", "ranking", "performed"),
    ("source", "raw_body", "SECRET"),
    ("source", "actual_query", "incorrect"),
    ("source", "source_order", "publication_date:desc"),
    ("source", "total_pages", 2),
    ("candidate", "abstract", "SECRET"),
    ("candidate", "abstract_origin", "source"),
    ("candidate", "relevance", "relevant"),
    ("candidate", "score", 0.9),
    ("candidate", "source", "OpenAlex"),
])
def test_rejects_unsupported_fields_and_states(location: str, field: str, value: object) -> None:
    data = project_result(original()).model_dump(mode="json")
    target = {"artifact": data, "source": data["sources"][0],
              "candidate": data["sources"][0]["candidates"][0]}[location]
    target[field] = value
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)


@pytest.mark.parametrize(("doi", "expected"), [
    (None, None),
    ("10.1234/AbC-1", "10.1234/AbC-1"),
    ("10.1234.567/AbC.def_(1)+X/Y", "10.1234.567/AbC.def_(1)+X/Y"),
    ("https://doi.org/10.1234/AbC", "10.1234/AbC"),
    ("HTTP://DX.DOI.ORG/10.1234/AbC", "10.1234/AbC"),
    ("https://www.doi.org/10.1234/AbC", "10.1234/AbC"),
    ("https://doi.org/10.1234/example?token=DOI_TOKEN_SECRET", None),
    ("https://doi.org/10.1234/example?", None),
    ("https://doi.org/10.1234/example#DOI_TOKEN_SECRET", None),
    ("https://doi.org/10.1234/example#", None),
    ("https://DOI_TOKEN_SECRET@doi.org/10.1234/example", None),
    ("https://name:DOI_TOKEN_SECRET@doi.org/10.1234/example", None),
    ("https://doi.org:443/10.1234/example", None),
    ("https://doi.org.evil/10.1234/example", None),
    ("https://doi.org/10.1234/example%0aDOI_TOKEN_SECRET", None),
    ("https://doi.org/10.1234/example%3FDOI_TOKEN_SECRET", None),
    ("https://doi.org/10.1234/example%2523DOI_TOKEN_SECRET", None),
    ("10.1234/example\nDOI_TOKEN_SECRET", None),
    ("10.1234/example;DOI_TOKEN_SECRET", None),
    ("10.1234/example@DOI_TOKEN_SECRET", None),
    ("10.1234/", None),
    ("10.123/example", None),
    ("10.1234/é", None),
    ("10.1234/" + "A" * 2049, None),
    (123, None),
])
def test_orkg_doi_is_safely_normalized_or_omitted(doi: object, expected: str | None) -> None:
    result = original()
    # model_copy permits exercising the projection boundary with untrusted values.
    candidate = result.sources[0].candidates[0]
    result.sources[0].candidates[0] = candidate.model_copy(update={"doi": doi})
    projected = project_result(result)
    assert projected.sources[0].candidates[0].doi == expected
    assert "DOI_TOKEN_SECRET" not in projected.model_dump_json()

    data = projected.model_dump(mode="json")
    data["sources"][0]["candidates"][0]["doi"] = doi
    validated = GitHubCandidateArtifact.model_validate(data)
    assert validated.sources[0].candidates[0].doi == expected
    assert "DOI_TOKEN_SECRET" not in validated.model_dump_json()


@pytest.mark.parametrize("index", [0, 1, 2])
@pytest.mark.parametrize("doi", [
    "10.1234/example?token=DOI_TOKEN_SECRET", "10.1234/example#DOI_TOKEN_SECRET",
    "10.1234/example%00DOI_TOKEN_SECRET", "10.1234/example\x00DOI_TOKEN_SECRET",
])
def test_unsafe_dois_from_any_source_are_omitted(index: int, doi: str) -> None:
    result = original()
    result.sources[index].candidates[0].doi = doi
    projected = project_result(result)
    assert projected.sources[index].candidates[0].doi is None
    assert "DOI_TOKEN_SECRET" not in projected.model_dump_json()
    data = projected.model_dump(mode="json")
    data["sources"][index]["candidates"][0]["doi"] = doi
    validated = GitHubCandidateArtifact.model_validate(data)
    assert validated.sources[index].candidates[0].doi is None
    assert "DOI_TOKEN_SECRET" not in validated.model_dump_json()


def test_validation_error_does_not_render_untrusted_values() -> None:
    data = project_result(original()).sources[0].candidates[0].model_dump(mode="json")
    data.update(doi="https://doi.org/10.1234/x?DOI_TOKEN_SECRET", title=123)
    with pytest.raises(ValidationError) as error:
        GitHubCandidate.model_validate(data)
    assert "DOI_TOKEN_SECRET" not in str(error.value)


def test_projection_does_not_warn_with_invalid_doi(
    recwarn: pytest.WarningsRecorder,
) -> None:
    result = original()
    candidate = result.sources[0].candidates[0]
    result.sources[0].candidates[0] = candidate.model_copy(update={"doi": ["DOI_TOKEN_SECRET"]})
    assert project_result(result).sources[0].candidates[0].doi is None
    assert not recwarn.list


@pytest.mark.parametrize("url", [
    "https://example.org/paper?api_key=LINK_TOKEN_SECRET",
    "https://name:LINK_TOKEN_SECRET@example.org/paper",
    "https://example.org/paper#LINK_TOKEN_SECRET",
    "https://example.org/paper;LINK_TOKEN_SECRET",
    "https://example.org/paper%00LINK_TOKEN_SECRET",
    "https://example.org/paper\nLINK_TOKEN_SECRET",
    "https://example.org/paper%0aLINK_TOKEN_SECRET",
    "https://example.org:99999/LINK_TOKEN_SECRET",
    "https://example.org:bad/LINK_TOKEN_SECRET",
    "ftp://example.org/LINK_TOKEN_SECRET",
    "https://example.org/paper?",
    "https://example.org/paper#",
])
def test_unsafe_orkg_links_are_removed_in_projection_and_validation(url: str) -> None:
    original_result = original()
    original_result.sources[0].candidates[0].url = url
    projected = project_result(original_result)
    assert projected.sources[0].candidates[0].url is None
    assert "LINK_TOKEN_SECRET" not in projected.model_dump_json()

    data = projected.model_dump(mode="json")
    data["sources"][0]["candidates"][0]["url"] = url
    revalidated = GitHubCandidateArtifact.model_validate(data)
    assert revalidated.sources[0].candidates[0].url is None
    assert "LINK_TOKEN_SECRET" not in revalidated.model_dump_json()


@pytest.mark.parametrize("url", ["https://example.org/paper/123", "http://example.org:8080/a"])
def test_orkg_links_are_omitted_even_if_safe(url: str) -> None:
    result = original()
    result.sources[0].candidates[0].url = url
    candidate = project_result(result).sources[0].candidates[0]
    assert candidate.url is None and candidate.orkg_paper_id == "R1"


@pytest.mark.parametrize(("index", "field", "value"), [
    (0, "orkg_paper_id", None),
    (0, "orkg_paper_id", "R1/secret"),
    (0, "arxiv_id", "2401.01234"),
    (0, "publication_year", 2024),
    (0, "published", "2024-01-01T00:00:00Z"),
    (1, "arxiv_id", "2401.01234v1"),
    (1, "arxiv_id", "bad"),
    (1, "arxiv_version", "v0"),
    (1, "openalex_id", "W1"),
    (1, "url", "https://arxiv.org/abs/2401.01234v2"),
    (1, "url", "http://arxiv.org/abs/2401.01234v1"),
    (1, "url", "https://arxiv.org/abs/2401.01234v1?token=secret"),
    (1, "published", "2024-01-01T00:00:00"),
    (2, "openalex_id", "W0"),
    (2, "url", "https://openalex.org/W2"),
    (2, "arxiv_version", "v1"),
    (2, "updated", "2024-01-01T00:00:00Z"),
    (2, "publication_year", True),
    (2, "publication_year", 10000),
    (2, "publication_date", "2024-02-30"),
    (2, "publication_date", "2024-2-01"),
    (2, "publication_date_precision", "year"),
    (0, "retrieved_at", "2025-01-01T00:00:00"),
])
def test_candidate_identity_and_source_specific_invariants(
    index: int, field: str, value: object,
) -> None:
    data = project_result(original()).model_dump(mode="json")
    data["sources"][index]["candidates"][0][field] = value
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)


@pytest.mark.parametrize(("date_value", "year", "precision"), [
    ("2023-01-01", 2024, "year"),
    ("2024-01-02", 2024, "month"),
    ("2024-02-01", 2024, "year"),
    (None, 2024, "day"),
])
def test_publication_date_consistency(
    date_value: str | None, year: int, precision: str,
) -> None:
    data = project_result(original()).model_dump(mode="json")
    candidate = data["sources"][2]["candidates"][0]
    candidate.update(publication_date=date_value, publication_year=year,
                     publication_date_precision=precision)
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)


@pytest.mark.parametrize(("date_value", "precision"), [
    ("2024-02-29", "day"), ("2024-02-01", "month"), ("2024-01-01", "year"),
    (None, None),
])
def test_valid_publication_dates_and_relevance_without_abstract(
    date_value: str | None, precision: str | None,
) -> None:
    data = project_result(original()).model_dump(mode="json")
    candidate = data["sources"][2]["candidates"][0]
    candidate.update(publication_date=date_value, publication_year=2024,
                     publication_date_precision=precision, relevance="not_assessable")
    validated = GitHubCandidateArtifact.model_validate(data)
    assert validated.sources[2].candidates[0].relevance == "not_assessable"


@pytest.mark.parametrize("index", [1, 2])
def test_duplicate_source_identity_rejected(index: int) -> None:
    data = project_result(original()).model_dump(mode="json")
    source = data["sources"][index]
    source["candidates"].append(source["candidates"][0].copy())
    source["returned_page_size"] = 5 if index == 2 else 2
    source["total_results"] = 2
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)


def test_canonical_arxiv_and_openalex_links_survive_projection() -> None:
    result = original()
    result.sources[1].candidates[0].url = "https://arxiv.org/abs/2401.01234v1"
    projected = project_result(result)
    assert projected.sources[1].candidates[0].url == "https://arxiv.org/abs/2401.01234v1"
    assert projected.sources[2].candidates[0].url == "https://openalex.org/W1"


def test_source_and_generation_timestamps_and_query_validated() -> None:
    data = project_result(original()).model_dump(mode="json")
    data["sources"][0]["retrieved_at"] = "2025-01-01T00:00:00"
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)
    data = project_result(original()).model_dump(mode="json")
    data["generated_at"] = "2025-01-01T00:00:00"
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)
    data = project_result(original()).model_dump(mode="json")
    data["search_phrase"] = "bad?secret"
    with pytest.raises(ValidationError):
        GitHubCandidateArtifact.model_validate(data)
