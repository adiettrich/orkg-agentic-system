# Reviewbericht: ORKG-008 / ORKG-014 und OpenRouter-Gate

Status: **zur menschlichen Prüfung**, keine Tickets als erledigt markiert. Branch `feature/orkg-014-arxiv-research`, basiert auf `feature/renovate-dependencies` (nicht auf aktuellem `main` bestätigt). Keine GitHub-Schreibaktion, kein Commit, kein Modellaufruf.

## Änderungen

- `src/orkg_system/adapters/arxiv.py`, `tests/unit/test_arxiv.py`, `tests/contract/test_arxiv_contract.py`: experimentelle, begrenzte arXiv-Metadatensuche, Atomvalidierung, Rate Limit pro Instanz und Mocktests.
- `src/orkg_system/workflows/arxiv_smoke.py`, `tests/unit/test_arxiv_smoke.py`: manuell ausführbarer Smoke-Test mit höchstens einer Anfrage; Mocktests für Erfolg und Fehler.
- `src/orkg_system/services/relevance_validation.py`, `tests/unit/test_relevance_validation.py`, `tests/contract/test_relevance_validation_contract.py`: Offline-Vertrag und Validierung von Bewertungen, Quellabschnitten, Versionsangaben und wörtlichen Belegen. Keine Bewertung oder Anbindung an LLM.
- `docs/tickets/ORKG-014-arxiv-research.md`, `docs/tickets/ORKG-008-relevance-validation.md`, `docs/tickets/ORKG-021-openrouter-gate.md`: Ticketpläne, Bedingungen und Folgearbeiten.
- `docs/decisions/ADR-0009-arxiv-metadata-adapter.md`, `docs/api-contracts.md`, `docs/operations.md`, `docs/backlog.md`, `README.md`, `CHANGELOG.md`: Architektur, Verträge und Nutzung dokumentiert.

## Checks

- `.venv/bin/python -m pytest -q`: **232 bestanden**, synthetische Daten und Mocks.
- `.venv/bin/ruff check .`: bestanden.
- `.venv/bin/mypy src`: bestanden.
- `git diff --check`: bestanden für verfolgte Dateien.
- Der Nutzer führte `.venv/bin/python -m orkg_system.workflows.arxiv_smoke` erfolgreich gegen die Live-API aus: 7392 vom Server gemeldete Treffer, fünf Titel und Links angezeigt. Dies belegt den manuellen Smoke-Test für diese Suchphrase, nicht die Vollständigkeit oder allgemeine API-Kompatibilität. Ein früherer, unbeabsichtigter Live-Aufruf bei einer unvollständig gemockten Prüfung lieferte ebenfalls fünf Treffer.
- Öffentlicher OpenRouter-Modellkatalog/Endpointliste: Modell-ID, `max` und Parameterunterstützung gemeldet; kein authentifizierter Modellaufruf, kein Test der Pi-Gateway-Konfiguration.

## Unabhängige Reviews und Nachprüfung

- ORKG-014: Review bemängelte unvollständige Seiten, verlorene Version aus Alternate-Link, globale Frequenzgrenze, rohe URL-Fehler und ungültige IDs. Paginationprüfung, Versionsübernahme/Konfliktprüfung, Fehlerübersetzung und Identifierprüfungen mit Tests ergänzt; globale Grenze ist **nicht** technisch gelöst, sondern als Betreiberpflicht dokumentiert. Nachreview bestätigt die Fixes mit den untenstehenden Einschränkungen.
- ORKG-008: Review bemängelte fehlende Bindung von Ressourcen-, Modell- und Promptversion, fehlenden Bericht und Grenzen der Zitatprüfung. Versionen werden jetzt gegen vertrauenswürdige Vorgaben verglichen und mit Grenztests abgedeckt; die Zuordnung des Inhalts zur Version selbst ist nicht gesichert. Zitatabgleich belegt weder Relevanz noch Sinnzusammenhang; Review und Evaluation bleiben nötig.

## Sicherheitsauswirkungen und offene Fragen

- arXiv fordert global maximal eine Anfrage alle drei Sekunden und eine Verbindung; Koordination und Cache über Clients, Neustarts, Prozesse und Maschinen fehlen. Operative Einhaltung vor Nutzung sicherstellen.
- Akzeptierte kleinere serverseitige `itemsPerPage` und historische ID-Aliasformen sind noch nicht live überprüft. Einzelne fehlerhafte Einträge blockieren die ganze Seite; Ergebnisse sind nicht vollständig.
- Keine Volltextverarbeitung, kein Workflow für kombinierte Recherche, keine wirkliche Relevanzbewertung, kein OpenRouter-Client, kein E-Mail-Versand. Rechte, Datenschutz, Anbieter und Aufbewahrung sind für spätere Verarbeitung zu prüfen.
- Eine verifizierte, technisch durchgesetzte 1-USD-Laufgrenze fehlt. OpenRouter-Key-/Workspace-Caps und Kostenschätzungen genügen für sich nicht als Nachweis; kein echter Modelllauf vor Klärung.
- Offline-Relevanzvertrag weicht vom bestehenden Domänen- und JSON-Schema ab. Vor Integration abstimmen/versionieren. Kein garantierter Snapshot-/Hash-Bezug, keine Größenlimits und keine sichere Fehlerprotokollierung; diese sind vor Verarbeitung untrusted Inhalte nachzurüsten. Ein kurzer wörtlicher Treffer kann fachlich ungeeignet sein.
- Fachprofil, konkrete Kriterien und Gold-Datensatz sind nicht bestätigt. Keine fachliche Freigabe, Produktionsfreigabe oder Lizenz-Rechtsprüfung abgeleitet.

```json
{
  "ticket": "ORKG-008, ORKG-014, ORKG-021",
  "status": "ready_for_review",
  "files_changed": [
    "src/orkg_system/adapters/arxiv.py",
    "src/orkg_system/workflows/arxiv_smoke.py",
    "src/orkg_system/services/relevance_validation.py",
    "tests/unit/test_arxiv.py",
    "tests/unit/test_arxiv_smoke.py",
    "tests/unit/test_relevance_validation.py",
    "tests/contract/test_arxiv_contract.py",
    "tests/contract/test_relevance_validation_contract.py",
    "docs/tickets/ORKG-008-relevance-validation.md",
    "docs/tickets/ORKG-014-arxiv-research.md",
    "docs/tickets/ORKG-021-openrouter-gate.md",
    "docs/tickets/ORKG-008-014-review.md",
    "docs/decisions/ADR-0009-arxiv-metadata-adapter.md",
    "docs/api-contracts.md",
    "docs/operations.md",
    "docs/backlog.md",
    "README.md",
    "CHANGELOG.md"
  ],
  "tests_run": ["pytest -q: 232 passed", "ruff check .", "mypy src", "git diff --check"],
  "tests_passed": true,
  "architecture_impact": true,
  "security_impact": "medium",
  "open_questions": ["Globale arXiv-Rate-Koordination und Cache", "Provider, Rechte und harte USD-1-Laufgrenze", "Evidenzvertrag und Snapshot-Bindung", "Erweiterte Livevalidierung und menschliche Evaluation"],
  "requires_human_approval": true
}
```
