"""Noninteractive, read-only candidate discovery for a manual GitHub run.

Run with a public RESEARCH_QUERY and --output pointing to a new JSON file.
No abstracts or research description are exported. The operator must coordinate
arXiv's global rate and connection limits, including across separate runs.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal, Never, Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orkg_system.adapters.arxiv import ArxivClient, ArxivResponseError, _identifier
from orkg_system.adapters.openalex import OpenAlexClient
from orkg_system.adapters.orkg import OrkgPaperClient
from orkg_system.workflows.candidate_research import (
    ArxivSearch,
    CandidateResearchArtifact,
    OpenAlexSearch,
    OrkgSearch,
    ResearchError,
    _arxiv_query,
    _openalex_cooldown,
    _output_path,
    _phrase,
    _sanitized_delay,
    research_candidates,
)

_DESCRIPTION = "GitHub manual candidate discovery"
_MAX_JSON_BYTES = 8_000_000
# Deliberately conservative ASCII subset: unsupported but valid DOIs are omitted.
_DOI = re.compile(r"10\.[0-9]{4,9}(?:\.[0-9]+)*/[A-Za-z0-9._()/+-]+\Z", re.ASCII)
_ORKG_DOI_RESOLVER = re.compile(r"https?://(?:dx\.|www\.)?doi\.org/", re.IGNORECASE | re.ASCII)


def _safe_doi(value: Any, source: Any) -> str | None:
    """Return a conservative bare identifier; never decode or repair unsafe input."""
    if not isinstance(value, str) or len(value) > 2048:
        return None
    if source == "ORKG":
        value = _ORKG_DOI_RESOLVER.sub("", value, count=1)
    return value if _DOI.fullmatch(value) else None


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class GitHubCandidate(_Model):
    source: Literal["ORKG", "arXiv", "OpenAlex"]
    orkg_paper_id: str | None
    arxiv_id: str | None
    arxiv_version: str | None
    openalex_id: str | None
    doi: str | None
    title: str | None = Field(min_length=1)
    authors: list[str | None] | None
    authors_truncated: bool | None
    url: str | None
    publication_date: str | None
    publication_year: int | None = Field(strict=True, ge=1, le=9999)
    publication_date_precision: Literal["day", "month", "year"] | None
    published: datetime | None
    updated: datetime | None
    retrieved_at: datetime
    relevance: Literal["not_assessed", "not_assessable"]

    @model_validator(mode="before")
    @classmethod
    def sanitize_untrusted_identifiers(cls, value: Any) -> Any:
        if isinstance(value, dict):
            value = value.copy()
            # HttpUrl normalization may erase controls before this projection.
            if value.get("source") == "ORKG" and "url" in value:
                value["url"] = None
            if "doi" in value:
                value["doi"] = _safe_doi(value["doi"], value.get("source"))
        return value

    @model_validator(mode="after")
    def check_identity_and_dates(self) -> Self:
        if self.source == "ORKG":
            if (not self.orkg_paper_id or not re.fullmatch(r"[A-Za-z0-9:_-]{1,256}",
                                                           self.orkg_paper_id)
                or self.arxiv_id is not None or self.arxiv_version is not None
                or self.openalex_id is not None):
                raise ValueError("invalid ORKG identity")
        elif self.source == "arXiv":
            if not self.arxiv_id or self.orkg_paper_id is not None or self.openalex_id is not None:
                raise ValueError("invalid arXiv identity")
            try:
                identity = _identifier(
                    f"https://arxiv.org/abs/{self.arxiv_id}{self.arxiv_version or ''}"
                )
                if identity != (self.arxiv_id, self.arxiv_version):
                    raise ValueError("invalid arXiv identity")
                if (self.url is not None and self.url !=
                    f"https://arxiv.org/abs/{self.arxiv_id}{self.arxiv_version or ''}"):
                    raise ValueError("invalid arXiv URL")
            except ArxivResponseError:
                raise ValueError("invalid arXiv identity or URL") from None
        elif (not self.openalex_id or not re.fullmatch(r"W[1-9][0-9]{0,19}", self.openalex_id)
              or self.orkg_paper_id is not None or self.arxiv_id is not None
              or self.arxiv_version is not None):
            raise ValueError("invalid OpenAlex identity")
        if self.source == "OpenAlex" and self.url != f"https://openalex.org/{self.openalex_id}":
            raise ValueError("OpenAlex URL does not match identity")
        if self.source != "OpenAlex" and any(value is not None for value in (
            self.publication_date, self.publication_year, self.publication_date_precision,
            self.authors_truncated,
        )):
            raise ValueError("invalid source-specific metadata")
        if self.source != "arXiv" and (self.published is not None or self.updated is not None):
            raise ValueError("invalid source-specific timestamps")
        if any(value is not None and value.utcoffset() is None
               for value in (self.published, self.updated, self.retrieved_at)):
            raise ValueError("timestamps must include a timezone")
        published = None
        if self.publication_date is not None:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", self.publication_date):
                raise ValueError("invalid publication date")
            try:
                published = date.fromisoformat(self.publication_date)
            except ValueError:
                raise ValueError("invalid publication date") from None
        if (self.publication_year is not None and published is not None
            and self.publication_year != published.year):
            raise ValueError("publication year does not match date")
        precision = self.publication_date_precision
        if precision is not None and (
            published is None or (precision in ("month", "year") and published.day != 1)
            or (precision == "year" and published.month != 1)
        ):
            raise ValueError("publication date does not match precision")
        # Relevance is copied as a status; the projected artifact has no abstract
        # from which to independently infer or verify it.
        return self


class GitHubSource(_Model):
    system: Literal["ORKG", "arXiv", "OpenAlex"]
    endpoint: Literal[
        "https://orkg.org/api/papers", "https://export.arxiv.org/api/query",
        "https://api.openalex.org/works",
    ]
    search_field: Literal["title", "title_or_abstract", "title_abstract_fulltext_keywords"]
    source_order: Literal["upstream_default", "submitted_date_descending", "publication_date:desc"]
    actual_query: str
    retrieved_at: datetime
    requested_page_size: Literal[5]
    returned_page_size: int = Field(ge=0, le=5)
    page_index: Literal[0]
    pages_fetched: Literal[1]
    total_results: int = Field(ge=0)
    total_pages: int | None = Field(ge=0)
    has_next: bool
    candidates: list[GitHubCandidate] = Field(max_length=5)

    @model_validator(mode="after")
    def check_metadata(self) -> Self:
        expected = {
            "ORKG": ("https://orkg.org/api/papers", "title", "upstream_default"),
            "arXiv": ("https://export.arxiv.org/api/query", "title_or_abstract",
                      "submitted_date_descending"),
            "OpenAlex": ("https://api.openalex.org/works", "title_abstract_fulltext_keywords",
                         "publication_date:desc"),
        }[self.system]
        if (self.endpoint, self.search_field, self.source_order) != expected:
            raise ValueError("invalid source metadata")
        if self.retrieved_at.utcoffset() is None:
            raise ValueError("source timestamp must include a timezone")
        if any(candidate.source != self.system for candidate in self.candidates):
            raise ValueError("candidate source mismatch")
        if self.system == "arXiv":
            identities = [(candidate.arxiv_id, candidate.arxiv_version)
                          for candidate in self.candidates]
            if len(set(identities)) != len(identities):
                raise ValueError("duplicate arXiv identity")
        elif self.system == "OpenAlex":
            identifiers = [candidate.openalex_id for candidate in self.candidates]
            if len(set(identifiers)) != len(identifiers):
                raise ValueError("duplicate OpenAlex identity")
        count = len(self.candidates)
        if count > self.returned_page_size or count > self.total_results:
            raise ValueError("invalid result count")
        if self.system == "ORKG":
            if (self.returned_page_size < 1 or self.total_pages is None
                or (self.total_pages == 0) != (self.total_results == 0)
                or self.has_next != (self.total_pages > 1)):
                raise ValueError("invalid ORKG pagination")
        elif self.system == "arXiv":
            if (self.total_pages is not None
                or count != min(self.returned_page_size, self.total_results)
                or (self.returned_page_size == 0 and self.total_results > 0)
                or self.has_next != (count < self.total_results)):
                raise ValueError("invalid arXiv pagination")
        elif (self.total_pages is not None or self.returned_page_size != 5
              or count != min(5, self.total_results)
              or self.has_next != (count < self.total_results)):
            raise ValueError("invalid OpenAlex pagination")
        return self


class GitHubCandidateArtifact(_Model):
    schema_version: Literal["1.0"] = "1.0"
    workflow: Literal["github_manual_candidate_discovery"] = "github_manual_candidate_discovery"
    run_id: UUID
    generated_at: datetime
    search_phrase: str = Field(min_length=1, max_length=120)
    relevance_assessment: Literal["not_performed"] = "not_performed"
    ranking: Literal["not_performed"] = "not_performed"
    sources: list[GitHubSource] = Field(min_length=3, max_length=3)
    notices: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def check_sources(self) -> Self:
        if self.generated_at.utcoffset() is None:
            raise ValueError("generation timestamp must include a timezone")
        if _phrase(self.search_phrase) != self.search_phrase:
            raise ValueError("invalid search phrase")
        if [source.system for source in self.sources] != ["ORKG", "arXiv", "OpenAlex"]:
            raise ValueError("invalid sources")
        if [source.actual_query for source in self.sources] != [
            self.search_phrase, _arxiv_query(self.search_phrase), self.search_phrase,
        ]:
            raise ValueError("invalid queries")
        if any(candidate.source != source.system for source in self.sources
               for candidate in source.candidates):
            raise ValueError("invalid candidate source")
        return self


def project_result(result: CandidateResearchArtifact) -> GitHubCandidateArtifact:
    """Project metadata only, omitting abstracts, raw responses and descriptions.

    ORKG links are omitted because upstream URL normalization can erase controls.
    DOIs outside a conservative ASCII subset are omitted rather than repaired.
    Titles and authors are untrusted and may contain sensitive data.
    """
    candidates = {
        "source", "orkg_paper_id", "arxiv_id", "arxiv_version", "openalex_id", "doi", "title",
        "authors", "authors_truncated", "url", "publication_date", "publication_year",
        "publication_date_precision", "published", "updated", "retrieved_at", "relevance",
    }
    sources = {
        "system", "endpoint", "search_field", "source_order", "actual_query", "retrieved_at",
        "requested_page_size", "returned_page_size", "page_index", "pages_fetched",
        "total_results", "total_pages", "has_next",
    }
    return GitHubCandidateArtifact(
        run_id=result.run_id, generated_at=result.generated_at, search_phrase=result.search_phrase,
        sources=[
            GitHubSource.model_validate({
                **source.model_dump(include=sources),
                "candidates": [
                    GitHubCandidate.model_validate({
                        **candidate.model_dump(include=candidates - {"doi", "url"}),
                        "doi": candidate.doi,
                        "url": None if candidate.source == "ORKG" else candidate.url,
                    }) for candidate in source.candidates
                ],
            }) for source in result.sources
        ],
        notices=[
            "Ungeprüfte Kandidaten; keine Relevanzbewertung oder Relevanzsortierung.",
            "Nur eine Seite je Quelle; auch leere Ergebnisse belegen keine Vollständigkeit.",
            "Quellen getrennt; Duplikate möglich. Externe Metadaten sind untrusted und "
            "können sensible Daten enthalten.",
            "ORKG-Publikationslinks werden vorsorglich nicht exportiert; ORKG-ID bleibt erhalten.",
            "Relevanzstatus folgt den Adaptermetadaten; menschliche Prüfung nötig.",
        ],
    )


def _write_new_json(path: Path, artifact: GitHubCandidateArtifact, *, parent_fd: int) -> None:
    data = (artifact.model_dump_json(indent=2) + "\n").encode("utf-8")
    if len(data) > _MAX_JSON_BYTES:
        raise ValueError("result too large")
    name = f".github-candidates-{uuid4().hex}"
    temporary_fd: int | None = None
    created = False
    try:
        info = os.fstat(parent_fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise ValueError("unsafe directory")
        os.mkdir(name, mode=0o700, dir_fd=parent_fd)
        created = True
        temporary_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        info = os.fstat(temporary_fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("unsafe temporary directory")
        fd = os.open(
            "result", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            mode=0o600, dir_fd=temporary_fd,
        )
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.link("result", path.name, src_dir_fd=temporary_fd, dst_dir_fd=parent_fd,
                follow_symlinks=False)
    finally:
        if temporary_fd is not None:
            with suppress(OSError):
                os.unlink("result", dir_fd=temporary_fd)
            os.close(temporary_fd)
        if created:
            with suppress(OSError):
                os.rmdir(name, dir_fd=parent_fd)


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        # argparse's default includes untrusted argument values in stderr.
        raise ValueError("invalid arguments")


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    orkg_factory: Callable[..., OrkgSearch] = OrkgPaperClient,
    arxiv_factory: Callable[..., ArxivSearch] = ArxivClient,
    openalex_factory: Callable[..., OpenAlexSearch] = OpenAlexClient,
) -> int:
    parser = _ArgumentParser(description=(
        "Read a public RESEARCH_QUERY from the environment and write a new JSON file. "
        "No relevance assessment. Operators must coordinate arXiv rate limits globally."
    ))
    parser.add_argument("--output", required=True, help="New JSON file; never overwritten")
    parent_fd: int | None = None
    try:
        args = parser.parse_args(argv)
        phrase = _phrase((os.environ if env is None else env).get("RESEARCH_QUERY", ""))
        path = _output_path(args.output)
        # Pin the resolved directory before any source is contacted.
        parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(parent_fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise ValueError("unsafe directory")
        result = asyncio.run(research_candidates(
            _DESCRIPTION, phrase, orkg_factory=orkg_factory, arxiv_factory=arxiv_factory,
            openalex_factory=openalex_factory,
        ))
        artifact = project_result(result)
        _write_new_json(path, artifact, parent_fd=parent_fd)
        return 0
    except (ValueError, KeyboardInterrupt):
        print("Ungültige oder abgebrochene Eingabe; Dateistatus prüfen.", file=sys.stderr)
        return 2
    except ResearchError as exc:
        # Only trusted fixed source names and a validated duration cross into logs.
        source = exc.source if exc.source in ("ORKG", "arXiv", "OpenAlex") else "Unbekannt"
        wait = _openalex_cooldown(_sanitized_delay(exc.retry_after_seconds))
        print(f"{source}: Quellenabfrage fehlgeschlagen; kein Ergebnis erstellt. "
              f"Server-Wartezeit: {wait}. "
              "Nicht erneut starten, bevor Servervorgaben und globale Limits geklärt sind.",
              file=sys.stderr)
        return 1
    except Exception:
        print("Lauf fehlgeschlagen; Dateistatus prüfen.", file=sys.stderr)
        return 1
    finally:
        if parent_fd is not None:
            os.close(parent_fd)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
