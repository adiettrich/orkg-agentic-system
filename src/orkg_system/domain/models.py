"""Core domain models used by the initial contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class Evidence(BaseModel):
    """A source-backed span or pointer supporting an assertion."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)
    locator: str | None = None


class OrkgResource(BaseModel):
    """Normalized read-only representation of an ORKG resource."""

    model_config = ConfigDict(extra="forbid")

    resource_id: str = Field(min_length=1)
    doi: str | None = None
    title: str = Field(min_length=1)
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    source_url: HttpUrl | None = None
    retrieved_at: datetime
    raw_payload_sha256: str | None = Field(default=None, min_length=64, max_length=64)


class SearchQuery(BaseModel):
    """Bounded query for ORKG read operations."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=500)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class ResearchContext(BaseModel):
    """Versioned context against which relevance is assessed."""

    model_config = ConfigDict(extra="forbid")

    context_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    version: str = Field(min_length=1)


class RelevanceAssessment(BaseModel):
    """Evidence-based relevance output."""

    model_config = ConfigDict(extra="forbid")

    resource_id: str = Field(min_length=1)
    label: Literal["relevant", "irrelevant", "uncertain"]
    score: float = Field(ge=0.0, le=1.0)
    evidence: list[Evidence] = Field(default_factory=list)
    uncertainty: str | None = None
    model_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)


class Extraction(BaseModel):
    """A structured statement linked to evidence."""

    model_config = ConfigDict(extra="forbid")

    resource_id: str = Field(min_length=1)
    field: str = Field(min_length=1)
    value: str = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    uncertainty: str | None = None
    schema_version: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)


class Taxonomy(BaseModel):
    """Versioned taxonomy placeholder."""

    model_config = ConfigDict(extra="forbid")

    taxonomy_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    categories: list[str] = Field(min_length=1)


class Classification(BaseModel):
    """Classification proposal tied to one taxonomy version."""

    model_config = ConfigDict(extra="forbid")

    resource_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    score: float = Field(ge=0.0, le=1.0)
    taxonomy_id: str = Field(min_length=1)
    taxonomy_version: str = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    uncertainty: str | None = None
    model_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)


class Review(BaseModel):
    """Human review decision for a proposed result."""

    model_config = ConfigDict(extra="forbid")

    review_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    decision: Literal["approved", "rejected", "needs_changes"]
    reviewer_id: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    reviewed_at: datetime


class AgentRun(BaseModel):
    """Auditable execution metadata."""

    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    workflow_name: str = Field(min_length=1)
    status: Literal["running", "completed", "needs_review", "failed", "aborted"]
    model_version: str | None = None
    prompt_version: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    cost_cents: float | None = Field(default=None, ge=0)


class ToolCall(BaseModel):
    """Auditable tool invocation without storing secret arguments."""

    model_config = ConfigDict(extra="forbid")

    tool_call_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    argument_hash: str = Field(min_length=64, max_length=64)
    authorization: Literal["allowed", "denied"]
    status: Literal["succeeded", "failed", "timed_out", "aborted"]
    duration_ms: int = Field(ge=0)
    error_class: str | None = None
