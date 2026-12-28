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
das Wartebudget, bricht der Adapter ab. Bei 429/503 geben ORKG und arXiv eine
validierte Dauer oder `None` über `retry_after_seconds` am Rate-Limit-Fehler aus;
diese Information wird nicht über Neustarts gespeichert. Bei 429/503 mit
unbekannter Frist stoppen ORKG-, arXiv- und OpenAlex-Clients ohne automatischen
Retry; dieselbe Clientinstanz bleibt gesperrt. Keine Redirects, Tokens oder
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

### Experimenteller arXiv-Adapter

`ArxivClient.search_papers(phrase, limit=20)` führt unabhängig von ORKG eine
Phrasensuche in Titel **oder Abstract**, sortiert nach Einreichungsdatum absteigend,
auf der ersten Seite aus. Ergebnis: `ArxivPage` mit `ArxivPaper`-Objekten,
getrennten arXiv-IDs/Versionen und DOIs, Pagination, Abrufzeit und temporären
Atom-Bytes. Keine Volltextsuche, Persistenz, Quellzusammenführung oder
Relevanzbewertung. Ungültige oder fehlerhafte Antworten werden als ganze Seite
abgewiesen; eine zulässige kleinere serverseitige `itemsPerPage` wird akzeptiert,
ihre Bedeutung ist live noch nicht verifiziert. Bei älteren IDs können abweichende,
äquivalente Klassifikationspräfixe in `id` und `alternate` zum Abbruch führen.
HTTP-Fehler, komprimierte oder zu große Antworten werden nicht als vollständige
Rohdaten übergeben. Keine Redirects. Höchstens drei Retries;
Anfragen sind je Instanz serialisiert mit mindestens drei Sekunden Abstand.
**Die arXiv-Vorgaben gelten über alle kontrollierten Maschinen hinweg:** Betreiber
müssen weitere Instanzen und Prozesse koordinieren. Siehe
[ORKG-014](tickets/ORKG-014-arxiv-research.md) und
[ADR-0009](decisions/ADR-0009-arxiv-metadata-adapter.md).

### OpenAlex-Adapter und manueller Kandidatenlauf

`OpenAlexClient.search_works(phrase, limit=5)` sucht keyless maximal eine Seite
in Titel, Abstract, indexiertem Volltext und Keywords. Sortierung nach OpenAlex-
Publikationsdatum ist keine Relevanzbewertung. Das Datum kann ungenau sein;
Jahr und Präzision bleiben getrennt. IDs/DOI, flüchtige Antwortbytes und
rekonstruierte Abstracts sind untrusted. Abstracts aus Token-Index sind
verlustbehaftet, keine Originalzitate. Eine serverseitig unvollständige Suche
(`timed_out`) wird abgelehnt. Limits sind instanzlokal; serverseitige Kosten- und
Frequenzvorgaben gelten global pro Netzwerk. [ORKG-015](tickets/ORKG-015-openalex.md).

`python -m orkg_system.workflows.candidate_research` fragt eine lokal bleibende
Forschungsbeschreibung und eine separate Suchphrase interaktiv ab. Die Phrase
wird an ORKG, arXiv und OpenAlex gesendet. Je Quelle eine Seite mit maximal fünf
Treffern; keine semantische Suche, Zusammenführung, LLM- oder Relevanzbewertung.
Die Ausgabe unterscheidet `not_assessed` (Abstract vorhanden) und `not_assessable`
(vom Adapter kein Abstract); ein leerer arXiv-Abstract verursacht einen
Quellenfehler. Quellenfehler verwerfen den Lauf. Das optionale lokale JSON hat
Vertrag **2.0**, Quellen, Identitäten, Text und Laufmetadaten, keine Rohantwort;
vorhandene Dateien werden nicht überschrieben. ORKG-/arXiv-only-Vertrag 1.0 ist
nicht kompatibel. Globale arXiv-Frequenzgrenzen müssen Betreiber koordinieren.
[ORKG-022](tickets/ORKG-022-manual-multisource.md),
[ADR-0011](decisions/ADR-0011-openalex-source.md).

### Manueller GitHub-Kandidatenlauf

`python -m orkg_system.workflows.github_candidates --output <neue-datei.json>`
liest ausschließlich die öffentliche Suchphrase aus `RESEARCH_QUERY`. Der
separate Workflow `Manual candidate research` ist ausschließlich manuell
startbar und sendet die Phrase an ORKG, arXiv und OpenAlex. Der JSON-Vertrag
`github_manual_candidate_discovery` Version 1.0 enthält nur ausgewählte
Metadaten, keine Forschungsbeschreibung, Abstracts, Rohantworten oder
ORKG-Publikationslinks; nicht sicher normalisierbare DOI-Werte werden ausgelassen.
Titel und Autoren sind untrusted; sensible Inhalte sind nicht ausgeschlossen.
Validierte Server-Cooldowns werden an den Aufrufenden
übergeben; bei unbekannter Frist muss vor Neustart geklärt werden. Ungültige
Eingaben und Quellfehler verhindern einen erfolgreichen Upload. `not_assessed`
und `not_assessable` sind keine Bewertungen; eine Seite pro Quelle, keine
Vollständigkeit. [ORKG-025](tickets/ORKG-025-github-candidate-research.md),
[ADR-0012](decisions/ADR-0012-github-candidate-artifact.md).

## Relevance Service

```python
class RelevanceService(Protocol):
    async def assess(
        self, resource: OrkgResource, context: ResearchContext
    ) -> RelevanceAssessment:
        ...
```

Das Ergebnis braucht Label, Score, Evidenz, Unsicherheit sowie Modell-, Prompt-
und Taxonomie-/Kontextversion. ORKG-008 entwickelt separat einen strengeren,
offline testbaren Vertrag; er ist noch nicht mit dem älteren `RelevanceAssessment`
oder einem LLM verbunden. Details: [ORKG-008](tickets/ORKG-008-relevance-validation.md).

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
