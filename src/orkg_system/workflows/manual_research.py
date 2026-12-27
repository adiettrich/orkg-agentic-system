"""Manual, single-page ORKG paper search that writes a bounded JSON artifact."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import tempfile
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from orkg_system.adapters.orkg import OrkgClientError, OrkgPaperClient, OrkgResponseError, PaperPage
from orkg_system.domain import OrkgResource, SearchQuery

_DEFAULT_BASE_URL = "https://orkg.org"
_DEFAULT_OUTPUT = "artifacts/manual-orkg-research.json"
_DEFAULT_QUERY_ENV = "ORKG_RESEARCH_QUERY"
_MAX_PAGE_SIZE = 20


class ManualResearchClient(Protocol):
    """Minimal async contract needed for the manual research workflow."""

    async def __aenter__(self) -> Self:
        """Open the client context."""
        ...

    async def __aexit__(self, *args: object) -> None:
        """Close the client context."""
        ...

    async def search_papers(self, query: SearchQuery) -> PaperPage:
        """Fetch one bounded page of ORKG papers."""
        ...


ManualResearchClientFactory = Callable[..., ManualResearchClient]


class SearchSemantics(BaseModel):
    """Stable semantics for the manual search artifact."""

    model_config = ConfigDict(extra="forbid")

    search_field: str = "title"
    pages_fetched: int = Field(default=1, ge=1, le=1)
    relevance_assessment: str = "not_performed"


class SearchRequestArtifact(BaseModel):
    """Query metadata kept with the artifact."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=500)
    page: int = Field(default=1, ge=1, le=1)
    page_size: int = Field(ge=1, le=_MAX_PAGE_SIZE)
    semantics: SearchSemantics = Field(default_factory=SearchSemantics)


class SearchSourceArtifact(BaseModel):
    """Bounded source metadata without raw response content."""

    model_config = ConfigDict(extra="forbid")

    system: str = "ORKG"
    access: str = "public-read-only"
    endpoint: str = Field(min_length=1)
    retrieved_at: datetime
    returned_results: int = Field(ge=0, le=_MAX_PAGE_SIZE)
    returned_page_size: int = Field(ge=1, le=_MAX_PAGE_SIZE)
    total_elements: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool


class SearchResultArtifact(BaseModel):
    """One normalized ORKG paper entry for the artifact."""

    model_config = ConfigDict(extra="forbid")

    orkg_paper_id: str = Field(min_length=1)
    doi: str | None = None
    title: str = Field(min_length=1)
    authors: list[str] = Field(default_factory=list)
    publication_url: str | None = None
    retrieved_at: datetime


class ManualResearchArtifact(BaseModel):
    """Exact JSON artifact for the manual single-page search."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    workflow: str = "manual_orkg_title_search"
    generated_at: datetime
    query: SearchRequestArtifact
    source: SearchSourceArtifact
    result_count: int = Field(ge=0, le=_MAX_PAGE_SIZE)
    results: list[SearchResultArtifact]
    notices: list[str] = Field(min_length=5)


class _ParsedArgs(BaseModel):
    """Validated CLI arguments."""

    model_config = ConfigDict(extra="forbid")

    query_env: str = Field(min_length=1, max_length=128)
    output: str = Field(min_length=1)
    page_size: int = Field(default=_MAX_PAGE_SIZE, ge=1, le=_MAX_PAGE_SIZE)
    base_url: str = Field(min_length=1)
    timeout_seconds: float = Field(default=10.0, gt=0.0, le=120.0)
    max_retries: int = Field(default=2, ge=0, le=10)
    requests_per_second: float = Field(default=0.5, gt=0.0, le=10.0)
    max_wait_seconds: float = Field(default=30.0, ge=0.0, le=300.0)


def _normalize_query_text(raw_query: str) -> str:
    normalized = " ".join(raw_query.split())
    if not normalized:
        raise ValueError("query must not be blank")
    if len(normalized) > 500:
        raise ValueError("query must not exceed 500 characters")
    return normalized


def _read_query_from_env(name: str) -> str:
    value = os.environ.get(name)
    if value is None:
        raise ValueError(f"environment variable {name} is required")
    return _normalize_query_text(value)


def _resolve_output_path(raw_path: str) -> Path:
    path = Path(raw_path).expanduser()
    if path.suffix.casefold() != ".json":
        raise ValueError("output path must end with .json")
    if path.exists() and path.is_dir():
        raise ValueError("output path must be a file, not a directory")
    return path


def _paper_endpoint(base_url: str) -> str:
    if base_url != _DEFAULT_BASE_URL:
        raise ValueError("only the public ORKG origin is allowed")
    return f"{_DEFAULT_BASE_URL}/api/papers"


def _result_from_resource(resource: OrkgResource) -> SearchResultArtifact:
    return SearchResultArtifact(
        orkg_paper_id=resource.resource_id,
        doi=resource.doi,
        title=resource.title,
        authors=list(resource.authors),
        publication_url=str(resource.source_url) if resource.source_url is not None else None,
        retrieved_at=resource.retrieved_at,
    )


def _build_artifact(
    *,
    page: PaperPage,
    query_text: str,
    requested_page_size: int,
    endpoint: str,
) -> ManualResearchArtifact:
    results = [_result_from_resource(resource) for resource in page.resources]
    return ManualResearchArtifact(
        generated_at=datetime.now(UTC),
        query=SearchRequestArtifact(text=query_text, page=1, page_size=requested_page_size),
        source=SearchSourceArtifact(
            endpoint=endpoint,
            retrieved_at=page.raw.retrieved_at,
            returned_results=len(results),
            returned_page_size=page.page_size,
            total_elements=page.total_elements,
            total_pages=page.total_pages,
            has_next=page.has_next,
        ),
        result_count=len(results),
        results=results,
        notices=[
            "Ergebnisse sind ungeprüft.",
            (
                "Ergebnisse sind nicht vollständig; es wurde genau eine "
                "Titelsuchseite aus der öffentlichen ORKG-API abgefragt."
            ),
            "Es wurde keine automatische Relevanzbewertung durchgeführt.",
            (
                "ORKG-Paper-ID und DOI sind unterschiedliche Identifier und "
                "wurden nicht verwechselt oder zusammengeführt."
            ),
            "Rohantworten der ORKG-API werden nicht im Artefakt archiviert.",
        ],
    )


def _write_artifact(path: Path, artifact: ManualResearchArtifact) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(artifact.model_dump_json(indent=2))
            stream.write("\n")
        temp_path.replace(path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


async def run_manual_research(
    *,
    query_text: str,
    output_path: str,
    page_size: int = _MAX_PAGE_SIZE,
    base_url: str = _DEFAULT_BASE_URL,
    timeout_seconds: float = 10.0,
    max_retries: int = 2,
    requests_per_second: float = 0.5,
    max_wait_seconds: float = 30.0,
    client_factory: ManualResearchClientFactory = OrkgPaperClient,
) -> ManualResearchArtifact:
    """Run one bounded public ORKG title search and write one JSON artifact."""

    normalized_query = _normalize_query_text(query_text)
    artifact_path = _resolve_output_path(output_path)
    if not 1 <= page_size <= _MAX_PAGE_SIZE:
        raise ValueError(f"page_size must be between 1 and {_MAX_PAGE_SIZE}")
    endpoint = _paper_endpoint(base_url)
    search_query = SearchQuery(text=normalized_query, page=1, page_size=page_size)
    async with client_factory(
        base_url=base_url,
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        requests_per_second=requests_per_second,
        max_wait_seconds=max_wait_seconds,
    ) as client:
        page = await client.search_papers(search_query)
    artifact = _build_artifact(
        page=page,
        query_text=normalized_query,
        requested_page_size=page_size,
        endpoint=endpoint,
    )
    _write_artifact(artifact_path, artifact)
    return artifact


def _parse_args(argv: Sequence[str] | None) -> _ParsedArgs:
    parser = argparse.ArgumentParser(
        description="Run one manual, single-page ORKG title search and write a JSON artifact.",
    )
    parser.add_argument("--query-env", default=_DEFAULT_QUERY_ENV)
    parser.add_argument("--output", default=_DEFAULT_OUTPUT)
    parser.add_argument("--page-size", type=int, default=_MAX_PAGE_SIZE)
    parser.add_argument("--base-url", default=_DEFAULT_BASE_URL)
    parser.add_argument("--timeout-seconds", type=float, default=10.0)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--requests-per-second", type=float, default=0.5)
    parser.add_argument("--max-wait-seconds", type=float, default=30.0)
    namespace = parser.parse_args(argv)
    try:
        return _ParsedArgs.model_validate(vars(namespace))
    except ValidationError as exc:
        raise ValueError("invalid CLI arguments") from exc


def _print_error(message: str) -> None:
    print(message, file=sys.stderr)


def main(
    argv: Sequence[str] | None = None,
    *,
    client_factory: ManualResearchClientFactory = OrkgPaperClient,
) -> int:
    """CLI entry point."""

    try:
        args = _parse_args(argv)
        query_text = _read_query_from_env(args.query_env)
        asyncio.run(
            run_manual_research(
                query_text=query_text,
                output_path=args.output,
                page_size=args.page_size,
                base_url=args.base_url,
                timeout_seconds=args.timeout_seconds,
                max_retries=args.max_retries,
                requests_per_second=args.requests_per_second,
                max_wait_seconds=args.max_wait_seconds,
                client_factory=client_factory,
            )
        )
    except ValueError as exc:
        _print_error(f"manual research validation failed: {exc}")
        return 2
    except OrkgResponseError:
        _print_error("manual research failed: ORKG returned an invalid response")
        return 1
    except OrkgClientError:
        _print_error("manual research failed: ORKG request failed within local safety limits")
        return 1
    except OSError:
        _print_error("manual research failed: could not write JSON artifact")
        return 1
    except Exception:
        _print_error("manual research failed unexpectedly")
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
