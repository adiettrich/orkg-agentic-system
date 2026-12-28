# Bootstrap-Backlog

Priorität: `P0` blockiert fachliche Entwicklung, `P1` benötigt vor Pilot,
`P2` später.

| ID | Prio | Ticket | Akzeptanzkriterien | Abhängigkeiten |
|---|---|---|---|---|
| ORKG-001 | P0 | Produktspezifikation bestätigen | Domäne, Zielgruppen, Nicht-Ziele und Metrikziele menschlich freigegeben | PRODUCT_SPEC.md |
| ORKG-002 | P0 | Technologie- und ADR-Review | ADR-0001 bis ADR-0007 entschieden oder begründet offen | ADRs |
| ORKG-003 | P0 | Berechtigungs- und Sicherheitsmodell freigeben | Rollen, Tool-Allowlist, Secret- und Schreibmodell geprüft | SECURITY.md, threat-model.md |
| ORKG-004 | P0 | ORKG-Leseadapter gegen dokumentierten Endpoint testen | Pagination, Fehler, Timeout, Rate Limit, Auth und Lizenzannahmen belegt | ADR-0002; [Ticket und Plan](tickets/ORKG-004-readonly-papers.md) |
| ORKG-005 | P0 | Persistenzschema entwerfen | Versionierung, Audit, Rohdatenreferenz und Migrationen reviewed | ADR-0004 |
| ORKG-006 | P1 | Agenten-Workflow auswählen | Retry-, Timeout-, Abbruch- und HITL-Verhalten als Testfälle vorhanden | ADR-0003 |
| ORKG-007 | P1 | Gold-Datensatz aufbauen | manuell geprüft, lizenziert, versioniert und mit Evidenzstellen | evaluation.md |
| ORKG-008 | P1 | Strukturierte LLM-Ausgabe implementieren | Pydantic/JSON-Schema, Invalid-Output-Handling und Versionierung getestet | ADR-0005; [Offline-Validierung](tickets/ORKG-008-relevance-validation.md) |
| ORKG-009 | P1 | Review API als Read/Draft-API | Auth-/Audit-Schnittstelle definiert; kein impliziter ORKG-Write | ADR-0006 |
| ORKG-010 | P1 | Observability-Grundlage | strukturierte Logs, Trace-/Run-ID, Kosten- und Promptmetadaten mit Redaction | ADR-0007 |
| ORKG-011 | P1 | Sicherheits- und Dependency-Checks härten | CI prüft Secrets, Abhängigkeiten, Container und Lizenzen | security.yml |
| ORKG-012 | P2 | Taxonomie-Verwaltung | Versionierung, Review und Rollback getestet | ORKG-001, ORKG-005 |
| ORKG-013 | P2 | Evaluation-Pipeline | reproduzierbare Metriken und Review-Stichproben | ORKG-007, ORKG-008 |
| ORKG-014 | P1 | arXiv-Quelle anbinden | API-/Lizenzprüfung, begrenzter Read-only-Adapter und Mocktests | [Ticket](tickets/ORKG-014-arxiv-research.md); ORKG-001, ORKG-002, ORKG-003 |
| ORKG-015 | P1 | OpenAlex-Quelle anbinden | Kosten-/API-/Lizenzprüfung, begrenzter Read-only-Adapter und Mocktests | [Ticket](tickets/ORKG-015-openalex.md); ORKG-001, ORKG-002, ORKG-003 |
| ORKG-016 | P1 | Quellenübergreifende Zuordnung | IDs und Versionen getrennt nachweisen; unsichere Dubletten nicht automatisch zusammenführen | ORKG-004, ORKG-014, ORKG-015 |
| ORKG-017 | P1 | Relevanz-Prototyp vergleichen | austauschbare LLM-Bewertung und Regelbaseline; menschlich bewertete Stichprobe und Kostenvergleich | ORKG-007, ORKG-008, ORKG-016 |
| ORKG-018 | P1 | Renovate vorbereiten | Konfiguration validiert, Updates als Review-PRs, Betrieb dokumentiert | [Ticket](tickets/ORKG-018-renovate.md); ORKG-011 |
| ORKG-019 | P1 | Manuellen ORKG-Leselauf vorbereiten | begrenzte Titelsuche, JSON-Artefakt, Mocktests und manuelle Auslösung | [Ticket](tickets/ORKG-019-manual-research.md); ORKG-004 |
| ORKG-020 | P1 | Ergebnisse per E-Mail bereitstellen | Maildienst auswählen; Versand, Zugriff, Datenschutz und Fehlermeldung separat spezifizieren | ORKG-019 |
| ORKG-021 | P1 | OpenRouter-Anbindung absichern | Rechte, Anbieter, tatsächlichen Endpoint und harte Laufkostenbegrenzung vor echten Aufrufen prüfen | [Ticket](tickets/ORKG-021-openrouter-gate.md); ORKG-008 |
| ORKG-022 | P1 | Manuellen Kandidatenlauf vorbereiten | ORKG und arXiv bounded, getrennte IDs, expliziter Bewertungsstatus und Mocktests | [Ticket](tickets/ORKG-022-manual-multisource.md); ORKG-004, ORKG-014 |
| ORKG-023 | P1 | Quellenbezogene Zeitfenster | optionale Daten, unbestimmte Fälle und Quellenlimits getestet | [Ticket](tickets/ORKG-023-zeitfenster.md); ORKG-014, ORKG-015 |
| ORKG-024 | P1 | Crossref und Semantic Scholar | separate Adapter mit Rechte-/Budgetprüfung, Herkunft und Mocktests | [Ticket](tickets/ORKG-024-zusaetzliche-quellen.md); ORKG-015 |
| ORKG-025 | P1 | Manueller GitHub-Drei-Quellen-Lauf | manueller Dispatch, begrenztes Metadatenartefakt und Mocktests | [Ticket](tickets/ORKG-025-github-candidate-research.md); ORKG-022 |

## Ticket-Arbeitsprodukt

Jedes Ticket endet mit einem Reviewbericht nach `docs/agent-protocol.md` und
nennt geänderte Dateien, ausgeführte Prüfungen, Risiken, offene Fragen und
Freigabebedarf.
