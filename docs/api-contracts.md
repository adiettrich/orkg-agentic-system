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

### Experimenteller Paper-Adapter

`OrkgPaperClient.search_papers(SearchQuery)` liefert genau **eine** Seite als
`PaperPage` mit Ressourcen, einbasierter Seitennummer, serverseitiger
Seitengröße, Gesamtzahl, Seitenzahl, `has_next` und temporären Rohdaten.
ORKG kann die angefragte Seitengröße reduzieren: Beim Weiterblättern muss der
Aufrufer die zurückgegebene Größe übernehmen; eine Reduktion ab Seite 2 kann
den Seiten-Offset verschieben, ein Lauf muss dann mit der neuen Größe neu
beginnen. Datenänderungen zwischen
Anfragen können trotzdem Lücken oder Duplikate erzeugen.
`get_paper(id)` liefert `PaperResult` mit einer Ressource und Rohantwort.
Die Rohantwort ist nicht archiviert; sie enthält Bytes, Anfrage-URL, Zeitpunkt,
Status und Content-Type und muss vor Speicherung auf Datenschutz und Lizenz
geprüft werden. Bei ungültigen, vollständig gelesenen Daten wird die Seite vollständig abgelehnt
und die Rohantwort an `OrkgResponseError.raw` zur Prüfung übergeben. Bei zu
großen oder komprimierten Antworten stehen keine vollständigen Rohdaten zur
Verfügung; HTTP-Fehlerantworten werden derzeit nicht ausgelesen oder übergeben.
Fehlende Titel, mehrere DOIs oder ungültige URLs werden nicht stillschweigend
ergänzt.

Pro Operation entstehen höchstens `max_retries + 1` GET-Requests. Timeout,
Backoff und Rate Limit gelten pro Client-Instanz; kein verteilter Rate Limiter,
keine globale Suchlaufbegrenzung. `Retry-After` wird respektiert; übersteigt es
das Wartebudget, bricht der Adapter ab. Keine Redirects, Tokens oder
Schreibmethoden. Client per `async with` schließen. Er wird nicht automatisch
von der API gestartet und implementiert nicht den älteren Mock-Vertrag
`OrkgClient`: Seine Rückgabe enthält bewusst Pagination und Rohdaten.

### Manueller Recherchelauf

`python -m orkg_system.workflows.manual_research` führt eine Titelsuche auf
Seite 1 mit maximal 20 Treffern aus und schreibt ein versioniertes JSON-Artefakt.
Suchtext, Quelle, Abrufzeit, ORKG-ID und optionale DOI bleiben nachvollziehbar;
die Rohantwort ist nicht enthalten. Treffer sind ungeprüft und nicht vollständig;
eine Relevanzbewertung findet nicht statt. Der GitHub-Workflow ist ausschließlich
manuell auslösbar, bei Fehlern wird kein Artefakt hochgeladen. Details und offene
Rechtefragen: `docs/tickets/ORKG-019-manual-research.md`.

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
