# API-Verträge

Die folgenden Verträge sind vorläufige interne Schnittstellen. Sie definieren
Grenzen, nicht die vollständige Implementierung.

## ORKG-Adapter

```python
class OrkgClient(Protocol):
    async def get_resource(self, resource_id: str) -> OrkgResource:
        ...

    async def search_resources(self, query: SearchQuery) -> list[OrkgResource]:
        ...
```

Anforderungen:

- nur validierte IDs und Queries akzeptieren
- Timeout, Retry-Budget, Rate Limit und Pagination explizit anwenden
- externe Fehler in eigene Fehlerklassen übersetzen
- Rohdaten und Response-Metadaten nicht unbemerkt verwerfen
- Schreibmethoden nicht im Read-only-Vertrag anbieten

## Relevance Service

```python
class RelevanceService(Protocol):
    async def assess(
        self, resource: OrkgResource, context: ResearchContext
    ) -> RelevanceAssessment:
        ...
```

Das Ergebnis braucht Label, Score, Evidenz, Unsicherheit sowie Modell-, Prompt-
und Taxonomie-/Kontextversion.

## Extraction Service

```python
class ExtractionService(Protocol):
    async def extract(
        self, resource: OrkgResource, schema_version: str
    ) -> list[Extraction]:
        ...
```

Ungültige Ausgaben werden nicht als fachlich gültiges Ergebnis gespeichert.

## Classification Service

```python
class ClassificationService(Protocol):
    async def classify(
        self, extraction: Extraction, taxonomy: Taxonomy
    ) -> list[Classification]:
        ...
```

Kategorien müssen aus der angegebenen Taxonomieversion stammen.

## Review API

Vorläufige Endpunkte:

- `GET /healthz` — Prozess- und Konfigurationsgesundheit ohne Secrets
- `GET /resources/{resource_id}` — normalisierte Ressource lesen
- `POST /reviews` — Review eines Vorschlags anlegen; Authentifizierung und
  Autorisierung vor produktiver Nutzung offen
- `GET /agent-runs/{run_id}` — Auditansicht eines Agentenlaufs

Die Review API darf keine ORKG-Schreiboperation implizit auslösen. Ein späterer
Schreibendpunkt muss separat autorisiert, auditiert und per Feature-Flag
abgesichert werden.

## Stabilitätsregeln

Vertragsänderungen benötigen Tests unter `tests/contract/`, eine
Changelog-Notiz und bei Architekturwirkung ein ADR.
