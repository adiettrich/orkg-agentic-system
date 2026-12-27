# Reviewbericht: ORKG-018 und ORKG-019

## Stand

Konfiguration und manueller Prototyp auf `feature/renovate-dependencies`
vorbereitet. Review und tatsächliche Aktivierung stehen aus. Keine externen
Schreibaktionen, kein Push und kein Mailversand durchgeführt. Der Branch basiert
auf `feature/orkg-004-readonly-research`; dessen Änderungen müssen ebenfalls in
`main` gelangen, bevor dieser Stand dort verfügbar ist.

## Dateien

- `renovate.json`, `.github/workflows/renovate.yml`: Renovate-Regeln und
  selbstgehosteter Runner mit täglichem Lauf und manuellem Dry Run, ohne Automerge.
- `.github/workflows/manual-research.yml`: nur manueller GitHub-Workflow.
- `src/orkg_system/workflows/manual_research.py`: begrenzte ORKG-Titelsuche,
  versioniertes JSON ohne Rohantwort.
- `tests/unit/test_manual_research.py`, `tests/contract/test_manual_research_contract.py`:
  Mock- und Vertragstests.
- `README.md`, `CHANGELOG.md`, `docs/backlog.md`, `docs/operations.md`,
  `docs/api-contracts.md`, `docs/decisions/ADR-0001-repository-and-stack.md`,
  `docs/decisions/ADR-0008-manual-research-artifact.md`,
  `docs/tickets/ORKG-018-renovate.md`, `docs/tickets/ORKG-019-manual-research.md`:
  Konfiguration, Betrieb, Grenzen und Anschlussarbeit.

## Prüfungen

- Renovate 45.56.1: `renovate-config-validator --strict --no-global renovate.json`
  erfolgreich; Node 26.11.1 liegt unter der vom Paket verlangten Version 26.13.1,
  daher Engine-Warnung; eine echte Renovate-Verarbeitung ist nicht nachgewiesen.
- `.venv/bin/python -m pytest`: 61 Tests erfolgreich; `.venv/bin/ruff check .`
  und `.venv/bin/mypy src` erfolgreich. `git diff --check` erfolgreich (ohne
  unversionierte Dateien). Beide neuen Workflows mit `actionlint` 1.7.12
  erfolgreich geprüft.
- Unabhängiges Review fand eine zu weit gefasste ORKG-URL und ref-abhängige
  Parallelität; auf festen Ursprung und repositoryweite Sperre eingegrenzt.
  Das Nachreview fand keine kritischen Fehler; unerwartete Exceptions werden aus
  Datenschutzgründen generisch gemeldet, was die Diagnose erschwert.
- Unabhängiges Renovate-Review: keine offensichtlichen Syntax-/Semantikblocker;
  explizites Repo-Scoping am App-Token ergänzt. Nur auf `main` ausführbar ist
  beabsichtigt. Action-SHA-Pins für weitere Workflows bleiben gesonderte Arbeit.

## Risiken und offene Fragen

- Kein Live-ORKG-Smoke-Test, kein echter GitHub-Workflow- oder Renovate-Lauf;
  Verhalten in GitHub und externe API-Kompatibilität sind offen.
- Runner und Konfiguration greifen erst auf dem Default-Branch und nach Einrichtung
  der eigenen GitHub App und ihrer Secrets. Ein manueller Lauf ist ein Dry Run;
  der tägliche Lauf erstellt ggf. Branches, PRs und ein Dashboard-Issue. Es gibt
  kein Python-Lockfile. Bestehende ungepinnte Actions bleiben ein Risiko.
- Artefakte mit Metadaten und Personennamen sind GitHub-Nutzern mit entsprechenden
  Rechten zugänglich. Datenschutz, Attribution, Lizenzen und Zugang vor Nutzung
  prüfen; ORKG nennt CC0 mit einer CC-BY-SA-Ausnahme für Papers-With-Code-Daten.
- Nur eine Titelsuchseite, keine Relevanzbewertung, keine Vollständigkeit und
  keine ORKG-Rohdatenarchivierung. Fehlende Daten können die Seite blockieren.
- E-Mail-Dienst, Empfänger und Secrets sind offen (ORKG-020); kein Mailversand.
- PostgreSQL-Major-Updates nicht ohne eigene Migrations-/Backupplanung einsetzen.
- Der GitHub Dependency Review benötigt die passende GitHub-Freischaltung und wird
  durch Renovate nicht ersetzt.

```json
{
  "ticket": "ORKG-018/ORKG-019",
  "status": "needs_review",
  "files_changed": ["renovate.json", ".github/workflows/renovate.yml", ".github/workflows/manual-research.yml", "src/orkg_system/workflows/manual_research.py", "tests/unit/test_manual_research.py", "tests/contract/test_manual_research_contract.py", "README.md", "CHANGELOG.md", "docs/backlog.md", "docs/operations.md", "docs/api-contracts.md", "docs/decisions/ADR-0001-repository-and-stack.md", "docs/decisions/ADR-0008-manual-research-artifact.md", "docs/tickets/ORKG-018-renovate.md", "docs/tickets/ORKG-019-manual-research.md", "docs/tickets/ORKG-018-019-review.md"],
  "tests_run": ["renovate-config-validator --strict --no-global renovate.json", "actionlint 1.7.12 für renovate.yml und manual-research.yml", ".venv/bin/python -m pytest", ".venv/bin/ruff check .", ".venv/bin/mypy src", "git diff --check"],
  "tests_passed": true,
  "architecture_impact": true,
  "security_impact": "medium: manuelle externe Lesezugriffe und GitHub-Artefakt; eigene GitHub-App mit Repository-Schreibrechten für Renovate-PRs",
  "open_questions": ["Live-Test und tatsächlicher GitHub- und Renovate-Lauf?", "Artefaktzugriff, Datenschutz und Lizenz?", "Maildienst und Versand?", "Lockfile und PostgreSQL-Migration?"],
  "requires_human_approval": true
}
```
