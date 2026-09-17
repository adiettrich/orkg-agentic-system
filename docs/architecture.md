# Architekturübersicht

- Status: Proposed

## Zielarchitektur

Die Anwendung wird als Schichtenmodell vorbereitet:

```text
API / Review UI
      |
Application Services / Workflows
      |
Domain Models + Policies
      |
Repositories             ORKG Adapter / LLM Adapter / Tool Gateway
      |                              |
PostgreSQL + Rohdatenarchiv          externe Systeme (read-only default)
```

## Grenzen

- `domain/` enthält domänennahe Modelle und soll keine HTTP-, Datenbank- oder
  LLM-Details kennen.
- `adapters/` kapseln externe Systeme; ihre Verträge werden in
  `docs/api-contracts.md` dokumentiert.
- `services/` koordinieren Anwendungsfälle und Validierung.
- `workflows/` bilden Agentenabläufe ab; das Orchestrierungsframework ist noch
  offen.
- `repositories/` kapseln Persistenz und Versionierung.
- `api/` enthält später FastAPI-Routen und die externe Review-Schnittstelle.

## Datenfluss

1. Eine Suchanfrage wird validiert.
2. Der ORKG-Adapter führt einen begrenzten Lesezugriff aus.
3. Rohantworten werden, sofern erlaubt, unverändert archiviert.
4. Ressourcen werden in typisierte Modelle normalisiert.
5. Agenten erzeugen strukturierte Vorschläge mit Evidenz.
6. Pydantic-/JSON-Schema-Validierung und Policy-Prüfungen laufen vor Persistenz.
7. Ergebnisse werden versioniert und zur menschlichen Prüfung vorgelegt.
8. Nur freigegebene, explizit erlaubte Aktionen dürfen externe Systeme ändern.

## Technische Leitplanken

- asynchrone I/O-Schnittstellen, wo externe Aufrufe beteiligt sind
- explizite Timeouts, begrenzte Retries und Rate Limits
- idempotente Operationen, wo möglich
- Korrelation über `run_id`, `trace_id` und `tool_call_id`
- keine Autorisierung allein aus LLM-Ausgaben
- keine implizite Nutzung realer Zugangsdaten in Tests

## Vorläufige Architekturentscheidungen

Siehe ADR-0001 bis ADR-0007. Der Status ist bewusst `Proposed`; die
Produktspezifikation, der Stack und das Berechtigungsmodell benötigen
menschliche Bestätigung.
