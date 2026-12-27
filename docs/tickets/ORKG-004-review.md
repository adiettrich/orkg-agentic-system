# Reviewbericht: ORKG-004

## Ergebnis

Experimenteller Read-only-Paper-Adapter implementiert; unabhängiges Review
durchgeführt und ein Retry-Fehler korrigiert. Das Nachreview fand keinen
weiteren Fehler im Fix. **Live-Smoke-Test und CI-Ausführung stehen aus.** Der
Adapter ist nicht an API oder Workflow angebunden; die Suche liefert eine Seite.
arXiv/OpenAlex folgen separat.

## Geänderte Dateien

- `src/orkg_system/adapters/orkg/papers.py`, `__init__.py`: lesender HTTP-Adapter.
- `tests/unit/test_orkg_papers.py`, `tests/unit/conftest.py`,
  `tests/contract/test_orkg_contract.py`: HTTP-Mocks und Netzwerkverbot.
- `pyproject.toml`: bestehendes httpx wird für den Adapter zur Laufzeit benötigt.
- `docs/api-contracts.md`, `docs/decisions/ADR-0002-orkg-access.md`,
  `README.md`, `CHANGELOG.md`: Verhalten und Architekturkonkretisierung.
- `.github/workflows/ci.yml`, `docs/decisions/ADR-0001-repository-and-stack.md`:
  Workflow für die eigenständige Repositorywurzel angepasst.
- `PRODUCT_SPEC.md`, `docs/backlog.md`, `docs/tickets/ORKG-004-readonly-papers.md`:
  Themenprofil, Quellenreihenfolge, Ticket und Anschlussarbeiten.
- `docs/tickets/ORKG-004-review.md`: dieser Bericht.

## Prüfungen

- `.venv/bin/python -m pytest`: 51 Tests erfolgreich, inkl. HTTP-Mocktests.
- `.venv/bin/ruff check .`: erfolgreich.
- `.venv/bin/mypy src`: erfolgreich.
- `git diff --check`: erfolgreich (unversionierte Dateien nicht enthalten).
- ORKG-Dokumentation, Nutzungsbedingungen und Lizenzseite gesichtet; kein
  vollständiges Rechtsreview. Der geplante einzelne Live-Smoke-Test des Adapters
  wurde durch den Command-Guard blockiert und nicht durchgeführt.
- Unabhängiger automatisierter Code-Review: Retry-After mit führenden Nullen
  wurde fälschlich als übergroß eingestuft; korrigiert und mit Unit- und
  Mock-HTTP-Test abgesichert. Weitere Hinweise betrafen nicht bereitgestellte
  Fehlerantworten; der Vertrag ist nun explizit eingeschränkt. Unabhängiges
  Nachreview fand keinen Fehler im Fix; CI-Platzierung wurde danach korrigiert.
- Zwei weitere Reviewversuche scheiterten an Quota bzw. Budget.

## Risiken und offene Punkte

- Der Adapter gibt nur eine Seite zurück, Rate Limit gilt pro Instanz, nicht
  über mehrere Prozesse; kein automatisches Gesamtbudget für einen Suchlauf.
- Serverseitig reduzierte Seitengröße und veränderliche Daten können beim
  Blättern Lücken und Duplikate erzeugen; Verhalten ist dokumentiert.
- Ungültiger/fehlender Titel, ungültige URL oder mehrere DOIs blockieren die
  gesamte Seite; Rohantwort wird nur temporär zur Prüfung bereitgestellt.
- ORKG-Paper liefern kein garantiertes Abstract. Rohdaten sind nicht archiviert;
  Datenschutz, Aufbewahrung und Lizenz einschließlich Drittquellen sind offen.
- Serverseitige Rate Limits und vertretbarer Dauerbetrieb sind nicht belegt.
- Keine Agenten-Policy, Persistenz, LLM-Bewertung oder produktiver Zugriff
  verdrahtet; API-Antworten sind untrusted. Kein ORKG-Schreibzugriff.
- Das Projekt besitzt jetzt ein eigenes lokales Git-Repository. Beide Workflows
  liegen in dessen Wurzel unter `.github/workflows/`; Commit, Push und ein
  erfolgreicher CI-/Security-Lauf stehen noch aus.
- HTTP-Fehlerantworten und zu große/komprimierte Antworten werden nicht als
  Rohdaten übergeben; ihre spätere sichere Diagnose bleibt offen.

```json
{
  "ticket": "ORKG-004",
  "status": "needs_review",
  "files_changed": [".github/workflows/ci.yml", "docs/decisions/ADR-0001-repository-and-stack.md", "src/orkg_system/adapters/orkg/papers.py", "src/orkg_system/adapters/orkg/__init__.py", "tests/unit/test_orkg_papers.py", "tests/unit/conftest.py", "tests/contract/test_orkg_contract.py", "pyproject.toml", "docs/api-contracts.md", "docs/decisions/ADR-0002-orkg-access.md", "README.md", "CHANGELOG.md", "PRODUCT_SPEC.md", "docs/backlog.md", "docs/tickets/ORKG-004-readonly-papers.md", "docs/tickets/ORKG-004-review.md"],
  "tests_run": [".venv/bin/python -m pytest", ".venv/bin/ruff check .", ".venv/bin/mypy src", "git diff --check (ohne unversionierte Dateien)"],
  "tests_passed": true,
  "architecture_impact": true,
  "security_impact": "medium: neue externe Lesezugriffe nur bei expliziter Instanziierung; kein automatischer Aufruf",
  "open_questions": ["Dauerbetrieb und API-Limits?", "Rohdatenaufbewahrung und Lizenzprüfung?", "Fehlerhafte Paper einzeln behandeln statt Seite ablehnen?", "Wie wird ein Gesamtbudget für mehrseitige Läufe durchgesetzt?", "Blockierter Live-Smoke-Test?", "Erfolgreicher CI- und Security-Lauf nach Commit und Push?", "Sichere Diagnose von HTTP-Fehlerantworten?"],
  "requires_human_approval": true
}
```
