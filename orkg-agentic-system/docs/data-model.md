# Daten- und Domänenmodell

## Entitäten

### `OrkgResource`

Eine normalisierte ORKG-Ressource mit stabiler ORKG-ID, optionalem DOI,
Titel, Abstract, Autoren, Quellen-URL und Herkunftsmetadaten.

### `ResourceVersion`

Unveränderliche, zeitgestempelte Darstellung einer Ressource. Enthält einen
Hash der normalisierten Nutzlast und optional einen Verweis auf unveränderte
Rohdaten.

### `RelevanceAssessment`

Bewertung der Relevanz für eine versionierte Forschungsanfrage oder Domäne.
Enthält Label, Score, Evidenzstellen, Unsicherheit und Modellmetadaten.

### `Extraction`

Strukturierte, quellengebundene Aussage oder Merkmalsgruppe. Jede Aussage
muss auf eine Evidenzstelle oder einen expliziten Unsicherheitsgrund verweisen.

### `Classification`

Vorschlag einer Kategorie aus einer bestimmten Taxonomieversion mit Score,
Evidenz und Modellmetadaten.

### `Taxonomy`

Versionierte Menge von Kategorien. Kategorien dürfen nicht stillschweigend
umbenannt oder gelöscht werden.

### `Review`

Menschliche Prüfung eines Vorschlags. Enthält Reviewer-Rolle, Entscheidung,
Zeitpunkt, Begründung und gegebenenfalls Korrektur.

### `AgentRun`

Ein nachvollziehbarer Workflow-/Agentenlauf mit Status, Eingabe- und
Versionsmetadaten, Dauer, Kosten und Fehlern.

### `ToolCall`

Ein einzelner erlaubter oder abgelehnter Werkzeugaufruf innerhalb eines
Agentenlaufs. Enthält Toolname, Argument-Hash, Ergebnisstatus, Latenz und
Fehlerklasse, aber keine Secrets.

## Invarianten

- ORKG-ID und DOI werden für Deduplizierung verwendet, dürfen aber nicht
  verwechselt werden.
- Versionierte Artefakte sind unveränderlich; Korrekturen erzeugen neue
  Versionen oder Reviews.
- Ein `Classification`-Vorschlag referenziert genau eine `Taxonomy`-Version.
- Eine fachliche Aussage ohne Evidenz darf nicht als bestätigt gespeichert
  werden.
- Jeder Agentenlauf hat eine eindeutige ID und einen terminalen Status.
- Tool-Aufrufe sind mit dem Agentenlauf und einer Berechtigungsentscheidung
  verknüpft.
