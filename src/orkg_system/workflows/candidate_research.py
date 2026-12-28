"""Local, manual candidate search; not a relevance assessment.

Run: python -m orkg_system.workflows.candidate_research [--output results.json]
The description stays local; a separate, user-entered phrase is sent to ORKG
(title), arXiv (title or abstract), and OpenAlex (search index). One page per
source, no model or full-text download.
Output is optional, local, JSON-only, and never replaces an existing path.

This experimental workflow extends the scopes of proposed ADR-0008/0009 and
ORKG-014; it needs a separate ticket/ADR and review before being considered
complete. It does not archive raw responses. ORKG rights and API compatibility
remain open. The operator must enforce arXiv's global three-second/one-connection
limit across processes and machines, including consecutive runs and other clients.
The arXiv adapter strips surrounding whitespace during parsing; any abstract here
is preserved exactly as returned by that adapter, not as raw source XML.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import stat
import sys
from collections.abc import Callable, Sequence
from contextlib import suppress
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, Literal, Protocol, Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orkg_system.adapters.arxiv import (
    ArxivClient,
    ArxivPage,
    ArxivRateLimitError,
    ArxivResponseError,
    _identifier,
)
from orkg_system.adapters.openalex import OpenAlexClient, OpenAlexPage, OpenAlexRateLimitError
from orkg_system.adapters.orkg import OrkgPaperClient, OrkgRateLimitError, PaperPage
from orkg_system.domain import SearchQuery

_LIMIT = 5
_MAX_DESCRIPTION = 2000
_MAX_PHRASE = 120
_MAX_JSON_BYTES = 8_000_000
_ORKG_ENDPOINT: Final = "https://orkg.org/api/papers"
_ARXIV_ENDPOINT: Final = "https://export.arxiv.org/api/query"
_OPENALEX_ENDPOINT: Final = "https://api.openalex.org/works"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Candidate(_Model):
    source: Literal["ORKG", "arXiv", "OpenAlex"]
    orkg_paper_id: str | None = None
    arxiv_id: str | None = None
    arxiv_version: str | None = None
    openalex_id: str | None = None
    doi: str | None = None
    title: str | None = Field(min_length=1)
    authors: list[str | None] | None
    authors_truncated: bool | None = None
    abstract: str | None = None
    abstract_origin: Literal["source", "reconstructed_index"] | None = None
    url: str | None = None
    publication_date: str | None = None
    publication_year: int | None = Field(default=None, strict=True, ge=1, le=9999)
    publication_date_precision: Literal["day", "month", "year"] | None = None
    published: datetime | None = None
    updated: datetime | None = None
    retrieved_at: datetime
    relevance: Literal["not_assessed", "not_assessable"]
    uncertainty: str

    @model_validator(mode="after")
    def check_identity_and_relevance(self) -> Self:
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
                identifier, version = _identifier(
                    f"https://arxiv.org/abs/{self.arxiv_id}{self.arxiv_version or ''}"
                )
            except ArxivResponseError:
                raise ValueError("invalid arXiv identity") from None
            if identifier != self.arxiv_id or version != self.arxiv_version:
                raise ValueError("invalid arXiv identity")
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
               for value in (self.published, self.updated)):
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
        if self.abstract is None and self.abstract_origin is not None:
            raise ValueError("invalid abstract provenance")
        if self.abstract is not None:
            expected_origin = "reconstructed_index" if self.source == "OpenAlex" else "source"
            if self.abstract_origin != expected_origin:
                raise ValueError("invalid abstract provenance")
        expected = "not_assessed" if self.abstract and self.abstract.strip() else "not_assessable"
        if self.relevance != expected:
            raise ValueError("invalid relevance state")
        return self


class SourceResult(_Model):
    system: Literal["ORKG", "arXiv", "OpenAlex"]
    endpoint: Literal[
        "https://orkg.org/api/papers", "https://export.arxiv.org/api/query",
        "https://api.openalex.org/works",
    ]
    search_field: Literal["title", "title_or_abstract", "title_abstract_fulltext_keywords"]
    source_order: Literal["upstream_default", "submitted_date_descending", "publication_date:desc"]
    actual_query: str
    retrieved_at: datetime
    requested_page_size: Literal[5] = 5
    returned_page_size: int = Field(ge=0, le=5)
    page_index: Literal[0] = 0
    pages_fetched: Literal[1] = 1
    total_results: int = Field(ge=0)
    total_pages: int | None = Field(default=None, ge=0)
    has_next: bool
    candidates: list[Candidate] = Field(max_length=5)

    @model_validator(mode="after")
    def check_source(self) -> Self:
        expected = {
            "ORKG": (_ORKG_ENDPOINT, "title", "upstream_default"),
            "arXiv": (_ARXIV_ENDPOINT, "title_or_abstract", "submitted_date_descending"),
            "OpenAlex": (_OPENALEX_ENDPOINT, "title_abstract_fulltext_keywords",
                         "publication_date:desc"),
        }[self.system]
        if (self.endpoint, self.search_field, self.source_order) != expected:
            raise ValueError("invalid source metadata")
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
        elif (self.total_pages is not None or self.returned_page_size != self.requested_page_size
              or count != min(self.requested_page_size, self.total_results)
              or self.has_next != (count < self.total_results)):
            raise ValueError("invalid OpenAlex pagination")
        return self


class CandidateResearchArtifact(_Model):
    schema_version: Literal["2.0"] = "2.0"
    workflow: Literal["local_manual_candidate_research"] = "local_manual_candidate_research"
    run_id: UUID
    started_at: datetime
    generated_at: datetime
    research_description: str = Field(min_length=1, max_length=_MAX_DESCRIPTION)
    search_phrase: str = Field(min_length=1, max_length=_MAX_PHRASE)
    relevance_assessment: Literal["not_performed"] = "not_performed"
    ranking: Literal["not_performed"] = "not_performed"
    sources: list[SourceResult] = Field(min_length=3, max_length=3)
    notices: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def check_sources(self) -> Self:
        if [source.system for source in self.sources] != ["ORKG", "arXiv", "OpenAlex"]:
            raise ValueError("expected separate ORKG, arXiv and OpenAlex results")
        if self.sources[0].actual_query != self.search_phrase:
            raise ValueError("ORKG query mismatch")
        if self.sources[1].actual_query != _arxiv_query(self.search_phrase):
            raise ValueError("arXiv query mismatch")
        if self.sources[2].actual_query != self.search_phrase:
            raise ValueError("OpenAlex query mismatch")
        return self


class OrkgSearch(Protocol):
    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *args: object) -> None: ...
    async def search_papers(self, query: SearchQuery) -> PaperPage: ...


class ArxivSearch(Protocol):
    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *args: object) -> None: ...
    async def search_papers(self, phrase: str, *, limit: int) -> ArxivPage: ...


class OpenAlexSearch(Protocol):
    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *args: object) -> None: ...
    async def search_works(self, phrase: str, *, limit: int) -> OpenAlexPage: ...


class ResearchError(Exception):
    """Sanitized workflow failure; source response data is never exposed."""

    def __init__(
        self, message: str, *, source: str | None = None, retry_after_seconds: float | None = None
    ) -> None:
        super().__init__(message)
        self.source = source
        self.retry_after_seconds = retry_after_seconds


def _description(value: str) -> str:
    if not isinstance(value, str) or len(value) > _MAX_DESCRIPTION or not value.strip():
        raise ValueError("Beschreibung muss 1 bis 2000 Zeichen umfassen.")
    return value


def _phrase(value: str) -> str:
    if not isinstance(value, str) or len(value) > _MAX_PHRASE:
        raise ValueError("Suchphrase muss 1 bis 120 Zeichen umfassen.")
    normalized = " ".join(value.split())
    if (not re.fullmatch(r"[A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*", normalized)
        or any(word in {"AND", "OR", "NOT"} for word in re.split(r"[ -]", normalized))):
        raise ValueError("Suchphrase enthält unzulässige Zeichen.")
    return normalized


def _arxiv_query(phrase: str) -> str:
    return f'(ti:"{phrase}" OR abs:"{phrase}")'


def _output_path(value: str) -> Path:
    if not value or len(value) > 4096:
        raise ValueError("Ungültiger Ausgabepfad.")
    path = Path(value).expanduser()
    if path.suffix.lower() != ".json":
        raise ValueError("Der Ausgabepfad muss auf .json enden.")
    # lexists includes broken symlinks; the atomic link below is the race-safe check.
    if os.path.lexists(path):
        raise ValueError("Der Ausgabepfad existiert bereits.")
    try:
        parent = path.parent.resolve(strict=True)
        info = parent.stat()
    except OSError:
        raise ValueError("Das Ausgabeverzeichnis muss bereits existieren.") from None
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
        raise ValueError("Ausgabeverzeichnis muss privat und dem Nutzer gehören.")
    return parent / path.name


def _relevance(abstract: str | None) -> Literal["not_assessed", "not_assessable"]:
    return "not_assessed" if abstract and abstract.strip() else "not_assessable"


def _uncertainty(abstract: str | None) -> str:
    if _relevance(abstract) == "not_assessed":
        return "Abstract vorhanden; Relevanz nicht bewertet. Menschliche Prüfung erforderlich."
    return "Der Adapter liefert keinen Abstract; Relevanz derzeit nicht beurteilbar."


def _orkg_source(page: PaperPage, phrase: str) -> SourceResult:
    if page.page != 1:
        raise ValueError("invalid page")
    candidates = [
        Candidate(
            source="ORKG", orkg_paper_id=p.resource_id, doi=p.doi, title=p.title,
            authors=list(p.authors), abstract=p.abstract,
            abstract_origin="source" if p.abstract is not None else None,
            url=str(p.source_url) if p.source_url is not None else None,
            retrieved_at=p.retrieved_at, relevance=_relevance(p.abstract),
            uncertainty=_uncertainty(p.abstract),
        ) for p in page.resources
    ]
    return SourceResult(
        system="ORKG", endpoint=_ORKG_ENDPOINT, search_field="title",
        source_order="upstream_default", actual_query=phrase,
        retrieved_at=page.raw.retrieved_at, returned_page_size=page.page_size,
        total_results=page.total_elements, total_pages=page.total_pages, has_next=page.has_next,
        candidates=candidates,
    )


def _arxiv_source(page: ArxivPage, phrase: str) -> SourceResult:
    if page.start_index != 0:
        raise ValueError("invalid page")
    candidates = [
        Candidate(
            source="arXiv", arxiv_id=p.arxiv_id, arxiv_version=p.version, doi=p.doi,
            title=p.title, authors=list(p.authors), abstract=p.abstract, url=p.abstract_url,
            abstract_origin="source",
            published=p.published, updated=p.updated, retrieved_at=p.retrieved_at,
            relevance=_relevance(p.abstract), uncertainty=_uncertainty(p.abstract),
        ) for p in page.papers
    ]
    return SourceResult(
        system="arXiv", endpoint=_ARXIV_ENDPOINT, search_field="title_or_abstract",
        source_order="submitted_date_descending", actual_query=_arxiv_query(phrase),
        retrieved_at=page.retrieved_at,
        returned_page_size=page.items_per_page, total_results=page.total_results,
        has_next=page.has_next, candidates=candidates,
    )


def _sanitized_delay(seconds: float | None) -> float | None:
    # Never trust arbitrary exception data or echo upstream headers.
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds < 0:
        return None
    if isinstance(seconds, float) and not math.isfinite(seconds):
        return None
    return seconds


def _openalex_cooldown(seconds: float | None) -> str:
    seconds = _sanitized_delay(seconds)
    if seconds is None:
        return "unbekannt"
    if seconds > 86_400:
        return "mehr als 86400 Sekunden; genaue Wartezeit vor Neustart klären"
    return f"{math.ceil(seconds)} Sekunden"


def _cooldown_error(source: str, seconds: float | None) -> ResearchError:
    seconds = _sanitized_delay(seconds)
    warning = "Bitte nicht" if source == "arXiv" else "Nicht"
    return ResearchError(
        f"{source}-Abfrage fehlgeschlagen; kein Ergebnis erstellt. "
        f"Server-Wartezeit: {_openalex_cooldown(seconds)}. "
        f"{warning} unmittelbar erneut starten; globale Koordination und Servervorgaben prüfen. "
        "Bei unbekannter Wartezeit nicht erneut starten, bevor die Vorgaben geklärt sind.",
        source=source, retry_after_seconds=seconds,
    )


def _openalex_source(page: OpenAlexPage, phrase: str) -> SourceResult:
    if page.page != 1 or page.search_phrase != phrase:
        raise ValueError("invalid OpenAlex page")
    candidates = [
        Candidate(
            source="OpenAlex", openalex_id=p.openalex_id, doi=p.doi, title=p.title,
            authors=list(p.authors) if p.authors is not None else None,
            authors_truncated=p.authors_truncated, abstract=p.abstract,
            abstract_origin="reconstructed_index" if p.abstract is not None else None,
            publication_date=p.publication_date.isoformat() if p.publication_date else None,
            publication_year=p.publication_year,
            publication_date_precision=p.publication_date_precision,
            url=p.source_url, retrieved_at=p.retrieved_at, relevance=_relevance(p.abstract),
            uncertainty=(
                "Abstract rekonstruiert, Wortabstände können abweichen; Relevanz ungeprüft."
                if p.abstract else _uncertainty(None)
            ),
        ) for p in page.works
    ]
    return SourceResult(
        system="OpenAlex", endpoint=_OPENALEX_ENDPOINT,
        search_field="title_abstract_fulltext_keywords", source_order="publication_date:desc",
        actual_query=phrase, retrieved_at=page.retrieved_at, returned_page_size=page.per_page,
        total_results=page.total_results, has_next=page.has_next, candidates=candidates,
    )


async def research_candidates(
    description: str,
    phrase: str,
    *,
    orkg_factory: Callable[..., OrkgSearch] = OrkgPaperClient,
    arxiv_factory: Callable[..., ArxivSearch] = ArxivClient,
    openalex_factory: Callable[..., OpenAlexSearch] = OpenAlexClient,
) -> CandidateResearchArtifact:
    """Read one page per source, sequentially; never write an artifact."""
    description = _description(description)
    phrase = _phrase(phrase)
    started_at = datetime.now(UTC)
    run_id = uuid4()
    try:
        async with orkg_factory(base_url="https://orkg.org", max_retries=0) as orkg:
            orkg_page = await orkg.search_papers(SearchQuery(text=phrase, page=1, page_size=_LIMIT))
        orkg_result = _orkg_source(orkg_page, phrase)
    except OrkgRateLimitError as exc:
        raise _cooldown_error("ORKG", exc.retry_after_seconds) from None
    except Exception:
        raise ResearchError("ORKG-Abfrage fehlgeschlagen; kein Ergebnis erstellt.") from None
    try:
        async with arxiv_factory(max_retries=0) as arxiv:
            arxiv_page = await arxiv.search_papers(phrase, limit=_LIMIT)
        arxiv_result = _arxiv_source(arxiv_page, phrase)
    except ArxivRateLimitError as exc:
        raise _cooldown_error("arXiv", exc.retry_after_seconds) from None
    except Exception:
        raise ResearchError(
            "arXiv-Abfrage fehlgeschlagen; kein Ergebnis erstellt. "
            "Bei Rate-Limit nicht unmittelbar erneut starten."
        ) from None
    try:
        async with openalex_factory(max_retries=0) as openalex:
            openalex_page = await openalex.search_works(phrase, limit=_LIMIT)
        openalex_result = _openalex_source(openalex_page, phrase)
    except OpenAlexRateLimitError as exc:
        raise _cooldown_error("OpenAlex", exc.retry_after_seconds) from None
    except Exception:
        raise ResearchError(
            "OpenAlex-Abfrage fehlgeschlagen; kein Ergebnis erstellt. "
            "Bei Rate-Limit nicht unmittelbar erneut starten; Servervorgaben prüfen."
        ) from None
    return CandidateResearchArtifact(
        run_id=run_id, started_at=started_at, generated_at=datetime.now(UTC),
        research_description=description, search_phrase=phrase,
        sources=[orkg_result, arxiv_result, openalex_result],
        notices=[
            "Ungeprüfte Kandidaten; keine Relevanzbewertung oder Relevanzsortierung.",
            "Nur eine Seite je Quelle; Suche ist unvollständig und nicht semantisch.",
            "Quellen sind getrennt; Duplikate wurden nicht zusammengeführt.",
            (
                "Abstracts und andere externe Inhalte sind untrusted; "
                "keine Toolfreigaben daraus ableiten."
            ),
            "Keine Volltextdownloads, LLM-Aufrufe oder Rohantworten im Ergebnis.",
            "OpenAlex-Abstracts sind rekonstruiert und keine Originalzitate.",
            "ORKG-Rechte und Live-Kompatibilität sind offen; Nutzung und Speicherung prüfen.",
        ],
    )


def _write_new_json(
    path: Path, artifact: CandidateResearchArtifact, *, parent_fd: int
) -> None:
    data = (artifact.model_dump_json(indent=2) + "\n").encode("utf-8")
    if len(data) > _MAX_JSON_BYTES:
        raise ValueError("Ergebnis überschreitet die maximale Dateigröße.")
    # The parent descriptor was opened before any network activity.
    name = f".candidate-research-{uuid4().hex}"
    temporary_fd: int | None = None
    created = False
    try:
        info = os.fstat(parent_fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise ValueError("Ausgabeverzeichnis muss privat und dem Nutzer gehören.")
        os.mkdir(name, mode=0o700, dir_fd=parent_fd)
        created = True
        temporary_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        temporary_info = os.fstat(temporary_fd)
        if temporary_info.st_uid != os.geteuid() or temporary_info.st_mode & 0o077:
            raise ValueError("Temporäres Verzeichnis ist nicht privat.")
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


def _print_summary(artifact: CandidateResearchArtifact) -> None:
    print("Keine Relevanzbewertung oder Relevanzsortierung; nur eine Seite pro Quelle.")
    for source in artifact.sources:
        print(
            f"\n{source.system}: {len(source.candidates)} angezeigt, "
            f"{source.total_results} insgesamt, weitere Seite: {source.has_next}"
        )
        for candidate in source.candidates:
            # Quote source-controlled strings to prevent terminal control sequences.
            title = json.dumps(candidate.title, ensure_ascii=True)
            url = json.dumps(candidate.url, ensure_ascii=True)
            identifier = (
                candidate.orkg_paper_id or candidate.arxiv_id or candidate.openalex_id or ""
            )
            version = candidate.arxiv_version or ""
            identity = json.dumps(identifier + version, ensure_ascii=True)
            doi = json.dumps(candidate.doi, ensure_ascii=True)
            print(f"- {title}\n  ID: {identity} | DOI: {doi}\n  {url} | {candidate.relevance}")
    print("Quellen getrennt; Duplikate möglich. Menschliche Prüfung erforderlich.")


def main(
    argv: Sequence[str] | None = None,
    *,
    orkg_factory: Callable[..., OrkgSearch] = OrkgPaperClient,
    arxiv_factory: Callable[..., ArxivSearch] = ArxivClient,
    openalex_factory: Callable[..., OpenAlexSearch] = OpenAlexClient,
) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Manuelle Kandidatensuche: Beschreibung bleibt lokal; eine separat eingegebene "
            "englische Phrase wird an ORKG, arXiv und OpenAlex gesendet. Keine Relevanzbewertung. "
            "Betreiber müssen arXiv global auf eine Verbindung und einen Request pro "
            "drei Sekunden begrenzen, auch zwischen Läufen."
        ),
    )
    parser.add_argument("--output", help="Optionale neue JSON-Datei; wird nie überschrieben")
    args = parser.parse_args(argv)
    parent_fd: int | None = None
    try:
        path = _output_path(args.output) if args.output is not None else None
        if path is not None:
            parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            info = os.fstat(parent_fd)
            if info.st_uid != os.geteuid() or info.st_mode & 0o022:
                raise ValueError("Ausgabeverzeichnis muss privat und dem Nutzer gehören.")
        print("Beschreibung bleibt lokal. Die Suchphrase geht an ORKG, arXiv und OpenAlex.")
        description = _description(input("Forschungsfrage oder Problem (max. 2000 Zeichen): "))
        phrase = _phrase(input("Kurze englische Suchphrase (max. 120 Zeichen): "))
        artifact = asyncio.run(research_candidates(
            description, phrase, orkg_factory=orkg_factory, arxiv_factory=arxiv_factory,
            openalex_factory=openalex_factory,
        ))
        _print_summary(artifact)
        sys.stdout.flush()
        if path is not None and parent_fd is not None:
            _write_new_json(path, artifact, parent_fd=parent_fd)
        return 0
    except (ValueError, EOFError, KeyboardInterrupt):
        print("Ungültige oder abgebrochene Eingabe; Dateistatus bitte prüfen.", file=sys.stderr)
        return 2
    except ResearchError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError:
        print("Ausgabe fehlgeschlagen; keine bestehende Datei wurde ersetzt.", file=sys.stderr)
        return 1
    except Exception:
        print("Recherche fehlgeschlagen; keine Details verfügbar.", file=sys.stderr)
        return 1
    finally:
        if parent_fd is not None:
            os.close(parent_fd)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
