"""Offline validation of relevance proposals, not a relevance assessment service.

Source sections and expected identifiers must be supplied by a trusted caller.
A matched quotation does not establish that a claim is supported or true.
"""

from typing import Annotated, Any, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator


def _non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value


def _substantive(value: str) -> bool:
    # A minimal mechanical check, not a measure of informativeness.
    return any(character.isalnum() for character in value)


def _substantive_quote(value: str) -> str:
    if not _substantive(value):
        raise ValueError("quote must contain at least one letter or digit")
    return value


def _to_tuple(value: Any) -> Any:
    # JSON arrays and Python lists/tuples are accepted, not sets or generators.
    if isinstance(value, list):
        return tuple(value)
    return value


NonBlank = Annotated[str, AfterValidator(_non_blank)]
Quote = Annotated[str, AfterValidator(_substantive_quote)]


class _StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, revalidate_instances="always"
    )


class SourceSection(_StrictModel):
    """A caller-supplied section; kind and identity are not independently verified."""

    source_id: NonBlank
    locator: NonBlank
    kind: Literal["abstract", "full_text", "title", "metadata"]
    text: str


class ValidationSource(_StrictModel):
    """Trusted expected resource/context identity and untrusted source content."""

    resource_id: NonBlank
    resource_version: NonBlank
    context_id: NonBlank
    context_version: NonBlank
    expected_model_version: NonBlank
    expected_prompt_version: NonBlank
    sections: tuple[SourceSection, ...]

    _sections_tuple = field_validator("sections", mode="before")(_to_tuple)

    @model_validator(mode="after")
    def unique_section_identifiers(self) -> Self:
        keys = [(section.source_id, section.locator) for section in self.sections]
        if len(keys) != len(set(keys)):
            raise ValueError("source_id and locator must uniquely identify a section")
        return self


class RelevanceEvidence(_StrictModel):
    source_id: NonBlank
    locator: NonBlank
    quote: Quote


class RelevanceAssessment(_StrictModel):
    """A proposed assessment; source validation must still be performed separately."""

    schema_version: Literal["1.0"]
    resource_id: NonBlank
    resource_version: NonBlank
    context_id: NonBlank
    context_version: NonBlank
    label: Literal["relevant", "irrelevant", "uncertain", "not_assessable"]
    score: float | None = Field(ge=0, le=1, allow_inf_nan=False)
    evidence: tuple[RelevanceEvidence, ...]
    rationale: NonBlank
    uncertainty: NonBlank
    model_version: NonBlank
    prompt_version: NonBlank

    _evidence_tuple = field_validator("evidence", mode="before")(_to_tuple)

    @model_validator(mode="after")
    def label_invariants(self) -> Self:
        if self.label == "not_assessable":
            if self.score is not None or self.evidence:
                raise ValueError("not_assessable must have null score and no evidence")
        elif self.score is None or not self.evidence:
            raise ValueError("assessable labels require a score and evidence")
        return self


def validate_relevance_assessment(
    candidate: RelevanceAssessment | dict[str, Any],
    source: ValidationSource | dict[str, Any],
) -> RelevanceAssessment:
    """Reject malformed or ungrounded proposals; never establish relevance.

    Raises pydantic.ValidationError for invalid structures and ValueError for
    cross-input inconsistencies. No calls, persistence or retries are performed.
    """
    assessment = RelevanceAssessment.model_validate(candidate)
    source_data = ValidationSource.model_validate(source)
    if (
        assessment.resource_id != source_data.resource_id
        or assessment.resource_version != source_data.resource_version
        or assessment.context_id != source_data.context_id
        or assessment.context_version != source_data.context_version
        or assessment.model_version != source_data.expected_model_version
        or assessment.prompt_version != source_data.expected_prompt_version
    ):
        raise ValueError("resource or context identity/version does not match")

    sections = {(section.source_id, section.locator): section for section in source_data.sections}
    has_content = any(
        section.kind in {"abstract", "full_text"} and _substantive(section.text)
        for section in source_data.sections
    )
    if assessment.label != "not_assessable" and not has_content:
        raise ValueError("no substantive source content; assessment must be not_assessable")

    for evidence in assessment.evidence:
        section = sections.get((evidence.source_id, evidence.locator))
        if section is None or section.kind not in {"abstract", "full_text"}:
            raise ValueError("evidence must reference an abstract or full-text section")
        if evidence.quote not in section.text:
            raise ValueError("evidence quote does not occur exactly in its source section")

    return assessment
