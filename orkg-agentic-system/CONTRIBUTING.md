# Beitragen

## Voraussetzungen

- Python 3.12 oder neuer
- Git
- optional Docker für PostgreSQL

## Arbeitsfluss

1. Lies `AGENTS.md`, die relevanten Dokumente und ADRs.
2. Übersetze die Anforderung in ein kleines Ticket.
3. Erstelle einen isolierten Branch.
4. Formuliere einen kurzen Plan und benenne Architektur- oder Sicherheitsfolgen.
5. Implementiere Code und Tests gemeinsam.
6. Führe die lokalen Prüfungen aus.
7. Aktualisiere Dokumentation, Backlog und ADRs bei Bedarf.
8. Erstelle einen Reviewbericht und öffne einen Pull Request.

## Lokale Prüfungen

```bash
python -m pytest
ruff check .
mypy src
```

Falls Coverage relevant ist:

```bash
python -m pytest --cov=orkg_system --cov-report=term-missing
```

## Pull-Request-Regeln

- Kleine, logisch getrennte Änderungen bevorzugen.
- Keine Secrets oder produktiven Zugangsdaten einbringen.
- Neue Funktionen brauchen Tests.
- Architekturänderungen brauchen ein ADR oder die Begründung, warum keines
  erforderlich ist.
- ORKG-Schreibzugriffe, Migrationen und irreversible Aktionen benötigen eine
  explizite menschliche Freigabe.
- Bekannte Einschränkungen und offene Fragen müssen sichtbar bleiben.

## Commit-Konvention

Commits sollen klein und beschreibend sein, zum Beispiel:

```text
bootstrap: add structured resource schemas
```
