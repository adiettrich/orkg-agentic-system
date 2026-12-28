from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from orkg_system.services.relevance_validation import (
    RelevanceAssessment,
    ValidationSource,
    validate_relevance_assessment,
)


@pytest.fixture
def source() -> dict[str, Any]:
    return {
        "resource_id": "R1",
        "resource_version": "v1",
        "context_id": "KGQA",
        "context_version": "2.0",
        "expected_model_version": "example-model-v1",
        "expected_prompt_version": "prompt-v1",
        "sections": [
            {
                "source_id": "paper-v1",
                "locator": "abstract",
                "kind": "abstract",
                "text": "We study question answering over knowledge graphs.\nResults vary.",
            },
            {
                "source_id": "paper-v1",
                "locator": "title",
                "kind": "title",
                "text": "Knowledge graphs",
            },
            {
                "source_id": "paper-v2",
                "locator": "section 1",
                "kind": "full_text",
                "text": "A different section.",
            },
        ],
    }


@pytest.fixture
def candidate() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "resource_id": "R1",
        "resource_version": "v1",
        "context_id": "KGQA",
        "context_version": "2.0",
        "label": "relevant",
        "score": 0.75,
        "evidence": [
            {
                "source_id": "paper-v1",
                "locator": "abstract",
                "quote": "question answering over knowledge graphs",
            }
        ],
        "rationale": "The abstract discusses question answering on graphs.",
        "uncertainty": "Context fit has not been reviewed.",
        "model_version": "example-model-v1",
        "prompt_version": "prompt-v1",
    }


@pytest.mark.parametrize("label", ["relevant", "irrelevant", "uncertain"])
@pytest.mark.parametrize("score", [0.0, 0.5, 1.0])
def test_assessable_labels_need_matching_evidence(
    candidate: dict[str, Any], source: dict[str, Any], label: str, score: float
) -> None:
    candidate.update(label=label, score=score)
    result = validate_relevance_assessment(candidate, source)
    assert result.label == label
    assert result.score == score
    assert result.evidence[0].quote == candidate["evidence"][0]["quote"]


def test_multiple_evidence_sections_are_checked(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    candidate["evidence"].append(
        {"source_id": "paper-v2", "locator": "section 1", "quote": "different section"}
    )
    assert len(validate_relevance_assessment(candidate, source).evidence) == 2
    candidate["evidence"][1]["quote"] = "absent"
    with pytest.raises(ValueError, match="exactly"):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize(
    "field", ["resource_id", "resource_version", "context_id", "context_version",
              "expected_model_version", "expected_prompt_version"]
)
def test_identity_mismatch_rejected(
    candidate: dict[str, Any], source: dict[str, Any], field: str
) -> None:
    source[field] += "-other"
    with pytest.raises(ValueError, match="identity/version"):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize(
    ("field", "value"),
    [("source_id", "paper-v2"), ("locator", "section 1"), ("locator", "missing")],
)
def test_wrong_source_or_locator_rejected(
    candidate: dict[str, Any], source: dict[str, Any], field: str, value: str
) -> None:
    candidate["evidence"][0][field] = value
    with pytest.raises(ValueError, match="evidence"):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize(
    "quote",
    [
        "Question answering",
        "question  answering",
        "question answering over knowledge graphs ",
        "bogus",
    ],
)
def test_quote_requires_exact_case_sensitive_match(
    candidate: dict[str, Any], source: dict[str, Any], quote: str
) -> None:
    candidate["evidence"][0]["quote"] = quote
    with pytest.raises(ValueError, match="exactly"):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("quote", ["", "   ", "...", "—\n!"])
def test_non_substantive_quotes_rejected(
    candidate: dict[str, Any], source: dict[str, Any], quote: str
) -> None:
    candidate["evidence"][0]["quote"] = quote
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("kind", ["title", "metadata"])
def test_metadata_or_title_cannot_back_evidence_even_with_content_elsewhere(
    candidate: dict[str, Any], source: dict[str, Any], kind: str
) -> None:
    source["sections"][1]["kind"] = kind
    candidate["evidence"][0].update(locator="title", quote="Knowledge graphs")
    with pytest.raises(ValueError, match="abstract or full-text"):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("text", ["", " \n", "... -"])
def test_no_substantive_content_requires_not_assessable(
    candidate: dict[str, Any], source: dict[str, Any], text: str
) -> None:
    source["sections"] = [
        {"source_id": "paper", "locator": "abstract", "kind": "abstract", "text": text},
        {"source_id": "paper", "locator": "title", "kind": "title", "text": "A title"},
    ]
    with pytest.raises(ValueError, match="not_assessable"):
        validate_relevance_assessment(candidate, source)
    candidate.update(label="not_assessable", score=None, evidence=[], uncertainty="No abstract.")
    assert validate_relevance_assessment(candidate, source).label == "not_assessable"


def test_empty_source_and_not_assessable_with_content_are_allowed(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    candidate.update(label="not_assessable", score=None, evidence=[], uncertainty="Cannot assess.")
    assert validate_relevance_assessment(candidate, source).label == "not_assessable"
    source["sections"] = []
    assert validate_relevance_assessment(candidate, source).label == "not_assessable"


@pytest.mark.parametrize(
    "updates",
    [
        {"score": 0.5},
        {"evidence": [{"source_id": "a", "locator": "b", "quote": "c"}]},
    ],
)
def test_not_assessable_must_not_make_scored_or_evidenced_claim(
    candidate: dict[str, Any], source: dict[str, Any], updates: dict[str, Any]
) -> None:
    candidate.update(label="not_assessable", score=None, evidence=[], uncertainty="No text.")
    candidate.update(updates)
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("updates", [{"score": None}, {"evidence": []}])
def test_assessable_requires_score_and_evidence(
    candidate: dict[str, Any], source: dict[str, Any], updates: dict[str, Any]
) -> None:
    candidate.update(updates)
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("score", [-0.01, 1.01, float("nan"), float("inf"), "0.5", True])
def test_invalid_score_rejected(
    candidate: dict[str, Any], source: dict[str, Any], score: Any
) -> None:
    candidate["score"] = score
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize(
    "field",
    [
        "resource_id", "resource_version", "context_id", "context_version", "rationale",
        "uncertainty", "model_version", "prompt_version",
    ],
)
@pytest.mark.parametrize("value", ["", " \t\n", None, 7])
def test_required_nonblank_fields(
    candidate: dict[str, Any], source: dict[str, Any], field: str, value: Any
) -> None:
    candidate[field] = value
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize(
    "field",
    [
        "schema_version", "resource_id", "resource_version", "context_id", "context_version",
        "label", "score", "evidence", "rationale", "uncertainty", "model_version", "prompt_version",
    ],
)
def test_fields_are_required(
    candidate: dict[str, Any], source: dict[str, Any], field: str
) -> None:
    del candidate[field]
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize(
    "field", ["resource_version", "expected_model_version", "expected_prompt_version"]
)
@pytest.mark.parametrize("value", ["", " ", None, 7])
def test_trusted_source_versions_are_required_nonblank(
    candidate: dict[str, Any], source: dict[str, Any], field: str, value: Any
) -> None:
    source[field] = value
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)
    del source[field]
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("field,value", [("schema_version", "2.0"), ("label", "yes")])
def test_unknown_versions_and_labels_rejected(
    candidate: dict[str, Any], source: dict[str, Any], field: str, value: str
) -> None:
    candidate[field] = value
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


def test_invalid_nested_data_and_duplicate_section_keys_rejected(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    duplicate = deepcopy(source["sections"][0])
    duplicate["kind"] = "title"
    source["sections"].append(duplicate)
    with pytest.raises(ValidationError, match="uniquely"):
        validate_relevance_assessment(candidate, source)
    source["sections"].pop()
    source["sections"][0]["kind"] = "other"
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("field", ["source_id", "locator", "quote"])
@pytest.mark.parametrize("value", ["", "   ", None, 123])
def test_evidence_requires_strict_nonblank_fields(
    candidate: dict[str, Any], source: dict[str, Any], field: str, value: Any
) -> None:
    candidate["evidence"][0][field] = value
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


@pytest.mark.parametrize("field", ["source_id", "locator"])
@pytest.mark.parametrize("value", ["", " \t", None, 123])
def test_source_section_requires_strict_nonblank_identifiers(
    candidate: dict[str, Any], source: dict[str, Any], field: str, value: Any
) -> None:
    source["sections"][0][field] = value
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, source)


def test_quote_cannot_be_assembled_from_different_sections(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    source["sections"][0]["text"] = "question answering"
    source["sections"][2]["text"] = "over knowledge graphs"
    with pytest.raises(ValueError, match="exactly"):
        validate_relevance_assessment(candidate, source)


def test_constructed_source_model_is_revalidated(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    source["sections"].append(source["sections"][0])
    forged = ValidationSource.model_construct(**source)
    with pytest.raises(ValidationError):
        validate_relevance_assessment(candidate, forged)


def test_extra_fields_forbidden_at_each_level(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    for obj in (candidate, candidate["evidence"][0], source, source["sections"][0]):
        obj["unexpected"] = True
        with pytest.raises(ValidationError):
            validate_relevance_assessment(candidate, source)
        del obj["unexpected"]


def test_models_revalidated_and_result_immutable(
    candidate: dict[str, Any], source: dict[str, Any]
) -> None:
    result = validate_relevance_assessment(candidate, source)
    with pytest.raises(ValidationError):
        result.label = "irrelevant"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        result.evidence[0].quote = "forged"  # type: ignore[misc]
    assert isinstance(result.evidence, tuple)
    candidate["evidence"][0]["quote"] = "changed"
    assert result.evidence[0].quote != "changed"
    forged = RelevanceAssessment.model_construct(**{**candidate, "score": 99.0})
    with pytest.raises(ValidationError):
        validate_relevance_assessment(forged, ValidationSource.model_validate(source))
