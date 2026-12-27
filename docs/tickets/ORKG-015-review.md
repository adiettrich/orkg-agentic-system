# ORKG-015: Reviewbericht OpenAlex

Status: **Review erforderlich**, nicht als abgeschlossen markiert. Abhängige uncommittete Arbeiten befinden sich auf `feature/orkg-014-arxiv-research`; kein Commit, Push, ORKG-Write oder LLM-Aufruf.

## Änderungen

- `src/orkg_system/adapters/openalex.py`: keyless, einseitige Suche, konservative limits, validierte Metadaten/IDs und verlustbehaftete Abstractrekonstruktion; Cooldown bei 429 und 503 mit `Retry-After`.
- `src/orkg_system/workflows/candidate_research.py`: ORKG-, arXiv- und OpenAlex-Kandidaten; getrennte Quellen und IDs, kein Zusammenführen oder semantisches Ranking, neuer Artefaktvertrag 2.0.
- `tests/unit/test_openalex.py`, `tests/contract/test_openalex_contract.py`, `tests/unit/test_candidate_research.py`, `tests/contract/test_candidate_research_contract.py`: synthetische Fixtures, Mock-HTTP, Grenzen und Fehlerszenarien.
- `docs/tickets/ORKG-015-openalex.md`, `docs/decisions/ADR-0011-openalex-source.md`, `docs/api-contracts.md`, `docs/operations.md`, `docs/backlog.md`, `README.md`, `CHANGELOG.md`: Quellenvertrag, Bedienung und Betriebsrisiken.
- `docs/tickets/ORKG-023-zeitfenster.md`, `docs/tickets/ORKG-024-zusaetzliche-quellen.md`: Folgeplanung zu Zeitraum und weiteren Quellen; nicht implementiert.

## Prüfungen und Review

- `.venv/bin/python -m pytest -q`: **477 bestanden**, Netzwerk in Unit-Tests gesperrt.
- `.venv/bin/ruff check .`: bestanden; `.venv/bin/mypy src`: bestanden; `git diff --check`: bestanden für getrackte Dateien.
- CLI `--help` erfolgreich; kombinierter Lauf ausschließlich mit HTTP-Mocks geprüft.
- Eine einzelne öffentliche OpenAlex-GET-Suchanfrage über das Recherchetool lieferte JSON-Metadaten; kein Live-Test des Adapters oder Drei-Quellen-Workflows. OpenAlex weist ein netzwerkgeteiltes kostenfreies Budget aus und nennt Kosten pro Suchanfrage; Quoten und Preise sind zeitabhängig.
- Unabhängiges Review: nullable Titel, DOI-Zeichen und Prozentkodierung, Jahresangabe, ungültige Unicode-Werte, Paginierung, IDs und Cooldown bemängelt. Code und Tests nachgebessert. Validierter OpenAlex-Cooldown wird dem Bediener angezeigt; gilt über Clientinstanzen hinaus nicht automatisch. `meta.timed_out` wird gemäß API-Suchdokumentation bei Abwesenheit als false interpretiert; Reaktion auf Upstream-Änderungen und strenge Paginierung bleiben Risiken.

## Grenzen und Freigaben

- Unvollständiger Suchraum, nur fünf neueste Kandidaten pro Quelle, keine relevante Auswahl, kein LLM und kein Original-Volltext. OpenAlex-Suchindex kann Volltexte durchsuchen, liefert sie hier aber nicht. Rekonstruierte Abstracts sind nicht gleichlautende Originalzitate.
- Getrennte IDs sind keine Dublettenprüfung. Eine Originalquelle kann in mehreren Indizes enthalten sein; Verträge enthalten keine automatische Fusion.
- Zeitfenster, mehrseitige Suche, Crossref, Semantic Scholar und fachliche Aktualitätsgewichtung sind **noch nicht implementiert**. Einzelheiten in ORKG-023/024.
- Datum von OpenAlex kann Platzhalterwerte enthalten; `publication_date_precision` und `publication_year` bleiben erhalten, falls verfügbar.
- Globale arXiv- und OpenAlex-Rate-Limits sowie Budget über Prozesse/Netzwerk sind organisatorisch sicherzustellen. OpenAlex 429/503 mit gültigem `Retry-After` wird gemeldet; Zustände über Neustarts sind nicht persistiert. arXiv meldet keine konkrete Dauer. Nutzer muss Wartezeit und Quellbedingungen vor erneutem Lauf sicherstellen.
- Offen bleiben Integrations-Live-Test, strenge Upstream-Validierung, Rechte einzelner Paper, Datenschutz und sicherer Speicherpfad einschließlich ACLs. Die 1-USD-Hartgrenze für LLM-Aufrufe ist nicht nachgewiesen; keine Modellanbindung aktiviert.

```json
{
  "ticket": "ORKG-015",
  "status": "needs_review",
  "files_changed": [
    "src/orkg_system/adapters/openalex.py",
    "src/orkg_system/workflows/candidate_research.py",
    "tests/unit/test_openalex.py", "tests/contract/test_openalex_contract.py",
    "tests/unit/test_candidate_research.py", "tests/contract/test_candidate_research_contract.py",
    "docs/tickets/ORKG-015-openalex.md", "docs/tickets/ORKG-015-review.md",
    "docs/tickets/ORKG-023-zeitfenster.md", "docs/tickets/ORKG-024-zusaetzliche-quellen.md",
    "docs/decisions/ADR-0011-openalex-source.md", "docs/api-contracts.md",
    "docs/operations.md", "docs/backlog.md", "README.md", "CHANGELOG.md"
  ],
  "tests_run": ["pytest -q: 477 passed", "ruff check .", "mypy src", "git diff --check", "candidate_research --help"],
  "tests_passed": true,
  "architecture_impact": true,
  "security_impact": "medium",
  "open_questions": ["OpenAlex-Adapter Live-Kompatibilität", "Globale Rate-Limit-Koordination", "Quellenrechte und Weitergabe", "Zeitfilter und Mehrseitigkeit", "Harte LLM-Budgetgrenze"],
  "requires_human_approval": true
}
```
