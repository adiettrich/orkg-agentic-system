# ORKG-025: Reviewbericht manueller GitHub-Drei-Quellen-Lauf

Status: **Review erforderlich**, kein Produktivbetrieb oder tatsächlicher GitHub-Lauf. Basis ist `main` nach bestätigtem Merge (`8464949`), Branch `feature/orkg-025-github-candidate-research`. Kein Push oder externer Write.

## Änderungen

- `.github/workflows/manual-candidate-research.yml`: rein manueller Dispatch, öffentliche Suchphrase über `env`, nur lesende Rechte, gepinnte Actions, Zeitlimit, 7-Tage-Metadatenartefakt nur nach Erfolg.
- `src/orkg_system/workflows/github_candidates.py`: nicht-interaktive Projektion in separaten versionierten Vertrag, Atomarerzeugung ohne Überschreiben. Keine Abstracts, Beschreibung oder Rohdaten; ORKG-Publikationslinks nicht exportiert, unsichere DOI-Werte verworfen.
- `src/orkg_system/adapters/arxiv.py`, `src/orkg_system/adapters/orkg/papers.py`, `src/orkg_system/adapters/openalex.py`, `src/orkg_system/workflows/candidate_research.py`: `Retry-After` sanitisiert weitergeben; unbekannter 429-/503-Cooldown verhindert automatische Wiederholung und sperrt den Client.
- `tests/unit/test_github_candidates.py`, `tests/unit/test_github_workflow_contract.py`, `tests/contract/test_github_candidates_contract.py`, `tests/unit/test_arxiv.py`, `tests/unit/test_orkg_papers.py`, `tests/unit/test_openalex.py`, `tests/unit/test_candidate_research.py`: Offline-Unit-/Vertragstests, Fehler, Metadaten, Injection und Cooldowns.
- `docs/tickets/ORKG-025-github-candidate-research.md`, `docs/decisions/ADR-0012-github-candidate-artifact.md`, `README.md`, `docs/api-contracts.md`, `docs/operations.md`, `docs/backlog.md`, `CHANGELOG.md`, `docs/tickets/ORKG-022-manual-multisource.md`: Tickets, Bedienung, ADR und Grenzen.

## Prüfungen und Review

- `.venv/bin/python -m pytest -q`: **837 bestanden**, alle Tests offline.
- `.venv/bin/ruff check .`, `.venv/bin/mypy src`, `git diff --check`: bestanden; letzterer prüft nur getrackte Dateien.
- `python -m orkg_system.workflows.github_candidates --help`: erfolgreich.
- Workflow-Strukturtest prüft Dispatch, env-Trennung, Permissions, Actions-SHAs, Fehlerfall und Retention. Aktuelle SHA-Zuordnung der drei Actions-Tags wurde per öffentlicher GitHub-API abgerufen; die Vertrauenswürdigkeit und Laufzeit der Drittaktionen ist damit nicht unabhängig garantiert.
- **`actionlint` nicht verfügbar**, daher nicht ausgeführt. CI-/GitHub-Live-Lauf und Kompatibilität mit Runner/Python 3.15 nicht bestätigt. Lokale Tests nutzen vorhandenes `.venv`.
- Unabhängiges Review: Querparameter/Credentials in Publikationslinks, DOI-Leak, inkonsistente Artefakt-IDs sowie verlorene 429/503-Wartezeiten bemängelt; Projektion, Validatoren, strukturierte Sanitierung und Tests ergänzt. ORKG-Pagination kann widersprüchliche/upstream-sparse Seiten akzeptieren; einheitliche Prüfbarkeit und tatsächliche API-Semantik sind vor Produktion offen.

## Restrisiken / Freigaben

- Globale arXiv-Rate- und Verbindungsgrenze wird technisch nicht garantiert: GitHub-Concurrency ist keine globale Sperre. Ein bereits wartender Run kann unmittelbar nach 429/503 starten. Betreiber müssen vor echtem Test sicherstellen, dass kein anderer Lauf/Prozess aktiv oder wartend ist; wartende Runs nach Rate-Limit stoppen. Bekannte Wartezeiten bis 86400 Sekunden werden ausgegeben, bei längeren oder unbekannten Fristen muss die genaue Servervorgabe vor erneutem Start geklärt werden.
- GitHub-Artefakt enthält öffentliche Metadaten (inkl. Namen und Titel), die ungeprüft und ggf. sensibel sind. Zugriff, Lizenz, Datenschutz und Attribution vor Ausführung prüfen. Nur öffentliche Suchphrase eingeben. Keine Nutzer-Geheimnisse/Personalien eingeben; Metadaten können dennoch sensible Inhalte enthalten.
- Die Quelle kann bei leeren Abstracts oder strikter Validierung vollständig scheitern; ORKG-Pagination und externe API-Daten können inkonsistent sein. Je Quelle eine Seite, keine Vollständigkeit.
- Das Artefakt beinhaltet keine Relevanzbewertung, Zeitfilter, LLM, Volltextdownloads oder Dublettenbereinigung. Geänderte Adapter-Cooldowns sind instanzbezogen, Sperren über Neustarts fehlen; globaler Betrieb ist nicht freigegeben.
- Kein automatisches Mailen oder Scheduler. Ein GitHub-Workflow wird erst nach Merge auf den Default-Branch sichtbar/manuell auslösbar; derzeit nur vorbereitet.

```json
{
  "ticket": "ORKG-025",
  "status": "needs_review",
  "files_changed": [
    ".github/workflows/manual-candidate-research.yml",
    "src/orkg_system/workflows/github_candidates.py",
    "src/orkg_system/workflows/candidate_research.py",
    "src/orkg_system/adapters/arxiv.py", "src/orkg_system/adapters/openalex.py",
    "src/orkg_system/adapters/orkg/papers.py",
    "tests/unit/test_github_candidates.py", "tests/unit/test_github_workflow_contract.py",
    "tests/contract/test_github_candidates_contract.py", "tests/unit/test_arxiv.py",
    "tests/unit/test_orkg_papers.py", "tests/unit/test_openalex.py",
    "tests/unit/test_candidate_research.py", "docs/tickets/ORKG-025-review.md",
    "docs/tickets/ORKG-025-github-candidate-research.md",
    "docs/tickets/ORKG-022-manual-multisource.md", "docs/decisions/ADR-0012-github-candidate-artifact.md",
    "docs/api-contracts.md", "docs/operations.md", "docs/backlog.md", "README.md", "CHANGELOG.md"
  ],
  "tests_run": ["pytest: 837 passed", "ruff check .", "mypy src", "git diff --check", "github_candidates --help"],
  "tests_passed": true,
  "architecture_impact": true,
  "security_impact": "medium",
  "open_questions": ["Actionlint und GitHub-Runner-Prüfung", "Globaler arXiv-Limiter und wartende Runs", "Artefaktrechte und Datenschutz", "ORKG-Pagination"],
  "requires_human_approval": true
}
```
