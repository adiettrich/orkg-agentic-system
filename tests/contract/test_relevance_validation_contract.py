import json

import pytest
from pydantic import ValidationError

from orkg_system.services.relevance_validation import (
    RelevanceAssessment,
    ValidationSource,
    validate_relevance_assessment,
)


@pytest.mark.contract
def test_json_contract_round_trip_and_source_binding() -> None:
    source_json = json.dumps(
        {
            "resource_id": "paper-1",
            "resource_version": "v1",
            "context_id": "research-profile",
            "context_version": "v1",
            "expected_model_version": "planned-model-1",
            "expected_prompt_version": "planned-prompt-1",
            "sections": [
                {
                    "source_id": "paper-1-v1",
                    "locator": "abstract",
                    "kind": "abstract",
                    "text": "We study RDF graphs and question answering.",
                }
            ],
        }
    )
    proposal_json = json.dumps(
        {
            "schema_version": "1.0",
            "resource_id": "paper-1",
            "resource_version": "v1",
            "context_id": "research-profile",
            "context_version": "v1",
            "label": "uncertain",
            "score": 0.5,
            "evidence": [
                {"source_id": "paper-1-v1", "locator": "abstract", "quote": "RDF graphs"}
            ],
            "rationale": "The abstract addresses graph question answering.",
            "uncertainty": "The fit needs human review.",
            "model_version": "planned-model-1",
            "prompt_version": "planned-prompt-1",
        }
    )
    result = validate_relevance_assessment(json.loads(proposal_json), json.loads(source_json))
    serialized = json.loads(result.model_dump_json())
    assert serialized == json.loads(proposal_json)
    assert set(serialized) == {
        "schema_version", "resource_id", "resource_version", "context_id", "context_version",
        "label", "score",
        "evidence", "rationale", "uncertainty", "model_version", "prompt_version",
    }
    assert set(serialized["evidence"][0]) == {"source_id", "locator", "quote"}
    assert "sections" not in serialized
    assert RelevanceAssessment.model_validate_json(result.model_dump_json()) == result
    assert ValidationSource.model_validate_json(source_json).sections[0].locator == "abstract"
    json_source = json.loads(source_json)
    json_source["sections"][0]["text"] = "Changed source version."
    with pytest.raises(ValueError, match="exactly"):
        validate_relevance_assessment(serialized, json_source)


@pytest.mark.contract
def test_schema_documents_required_fields_and_disallows_extras() -> None:
    schema = RelevanceAssessment.model_json_schema()
    assert set(schema["required"]) == {
        "schema_version", "resource_id", "resource_version", "context_id", "context_version",
        "label", "score",
        "evidence", "rationale", "uncertainty", "model_version", "prompt_version",
    }
    assert schema["additionalProperties"] is False
    assert schema["$defs"]["RelevanceEvidence"]["additionalProperties"] is False
    assert schema["properties"]["schema_version"]["const"] == "1.0"
    assert set(schema["properties"]["label"]["enum"]) == {
        "relevant", "irrelevant", "uncertain", "not_assessable"
    }


@pytest.mark.contract
def test_not_assessable_json_contract() -> None:
    proposal = {
        "schema_version": "1.0",
        "resource_id": "paper-1",
        "resource_version": "v1",
        "context_id": "profile",
        "context_version": "v1",
        "label": "not_assessable",
        "score": None,
        "evidence": [],
        "rationale": "There is no content to evaluate.",
        "uncertainty": "Only a title was supplied.",
        "model_version": "planned-model-1",
        "prompt_version": "planned-prompt-1",
    }
    source = {
        "resource_id": "paper-1",
        "resource_version": "v1",
        "context_id": "profile",
        "context_version": "v1",
        "expected_model_version": "planned-model-1",
        "expected_prompt_version": "planned-prompt-1",
        "sections": [{"source_id": "paper-1", "locator": "title", "kind": "title", "text": "KGQA"}],
    }
    result = validate_relevance_assessment(proposal, source)
    assert json.loads(result.model_dump_json()) == proposal
    proposal["score"] = 0
    with pytest.raises(ValidationError):
        validate_relevance_assessment(proposal, source)
