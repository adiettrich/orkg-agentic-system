# ORKG Agentic System

Bootstrap-Skelett für eine agentische Recherche- und Kategorisierungsanwendung
auf Basis von ORKG-Daten.

> **Status:** Architektur- und Entwicklungsgrundlage. Es gibt noch keine
> produktive Fachlogik und keine produktiven ORKG-Schreibzugriffe.

## Ziele dieses Repositories

- reproduzierbare lokale Python-Entwicklung
- explizite, überprüfbare Architekturentscheidungen
- sichere Adapter für ORKG-Lesezugriffe
- versionierte strukturierte Datenverträge
- automatisierte Tests, Typprüfung und Linting
- nachvollziehbare Agentenläufe und menschliche Freigaben

## Schnellstart

Voraussetzungen: Python 3.12+, optional Docker und Docker Compose.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp env.example.template .env
python -m pytest
ruff check .
mypy src
```

Für eine lokale PostgreSQL-Instanz:

```bash
docker compose up -d postgres
```

## Dokumentation

- [Produktspezifikation](PRODUCT_SPEC.md)
- [Architektur](docs/architecture.md)
- [Datenmodell](docs/data-model.md)
- [API-Verträge](docs/api-contracts.md)
- [Agentenprotokoll](docs/agent-protocol.md)
- [Bedrohungsmodell](docs/threat-model.md)
- [Backlog](docs/backlog.md)
- [ADRs](docs/decisions/)

## Sicherheitsgrenzen

- `.env` und andere Secret-Dateien werden nicht versioniert.
- ORKG-Schreibzugriffe sind standardmäßig deaktiviert.
- Externe und irreversible Aktionen benötigen eine explizite Freigabe.
- Automatisierte Tests verwenden ausschließlich Test- und Mockdaten. Der experimentelle
  ORKG-Paper-Adapter wird nur nach expliziter Instanziierung oder über den
  manuellen Suchworkflow verwendet; arXiv und OpenAlex werden nur durch explizite
  lokale Aufrufe oder den manuellen Kandidatenlauf abgefragt.

## Experimenteller ORKG-Paper-Adapter

`OrkgPaperClient` bietet einzelne, begrenzte Titel-Suchseiten und Einzelabrufe.
Der Vertrag, Einschränkungen und Umgang mit Rohdaten stehen in den
[API-Verträgen](docs/api-contracts.md). Keine automatische Relevanzbewertung.

## Experimenteller arXiv-Adapter

`ArxivClient` kann nach expliziter Instanziierung eine Seite mit höchstens 20
Treffern zu einer Titel-/Abstract-Phrase lesen. Für den manuellen Drei-Quellen-
GitHub-Lauf ist er ebenfalls vorgesehen. Die globale arXiv-Grenze (ein Request je drei Sekunden und eine
Verbindung über alle kontrollierten Maschinen) müssen Betreiber selbst
sicherstellen. [Vertrag und Einschränkungen](docs/api-contracts.md),
[Ticket](docs/tickets/ORKG-014-arxiv-research.md).

## Manueller Kandidatenlauf

Lokal im Projektverzeichnis starten:

```bash
.venv/bin/python -m orkg_system.workflows.candidate_research
```

Nach der Forschungsbeschreibung wird separat eine kurze englische Suchphrase
abgefragt; nur diese Phrase wird an ORKG, arXiv und OpenAlex übertragen. Die
Ergebnisse sind ungeprüft und nicht vollständig: höchstens eine Seite mit fünf
Treffern pro Quelle, ohne Zusammenführung, LLM, Volltextdownload oder Relevanz-
bewertung. OpenAlex kann zusätzlich indexierten Volltext durchsuchen; Abstracts
werden aus einem Token-Index rekonstruiert. Globale arXiv- und OpenAlex-Limits
auch zwischen Läufen selbst einhalten. Für ein **neues** lokales
JSON-Dokument den optionalen Parameter `--output ergebnisse.json` ergänzen;
Verzeichnis muss dem Nutzer gehören und darf für Gruppe/Andere nicht schreibbar
sein. Das Artefakt enthält Eingaben und Abstracts, deren Schutz und Nutzung
vorher zu prüfen sind. Der Vertrag wurde für OpenAlex auf Version 2.0 erweitert.
Details: [ORKG-015](docs/tickets/ORKG-015-openalex.md).

Eine Offline-Evidenzprüfung ist vorbereitet. Das
[OpenRouter-Gate](docs/tickets/ORKG-021-openrouter-gate.md) dokumentiert die
Voraussetzungen für spätere LLM-Aufrufe, insbesondere die noch nicht
nachgewiesene 1-USD-Grenze.

## CI im aktuellen Checkout

Das Projektverzeichnis ist die Git-Repositorywurzel. Die GitHub-Workflows liegen
unter `.github/workflows/`; eine erfolgreiche Ausführung ist noch nicht bestätigt.

## Manueller Drei-Quellen-Lauf auf GitHub

Nach Merge auf den Default-Branch: **Actions → Manual candidate research → Run
workflow**. Die eingegebene öffentliche Suchphrase geht an ORKG, arXiv und
OpenAlex; keine vertraulichen Eingaben. Je Quelle wird höchstens eine Seite mit
fünf Treffern gelesen, keine automatische Relevanzbewertung durchgeführt. Bei
Erfolg steht ein JSON-Artefakt sieben Tage zur Verfügung. Es enthält Metadaten,
aber keine Abstracts, Beschreibungen, Rohantworten oder ORKG-Publikationslinks.
Titel und Autoren bleiben untrusted und können sensible Inhalte enthalten. Vor
einem echten Lauf müssen Zugriff, Datenschutz und Quellrechte geklärt sowie globale arXiv-/
OpenAlex-Rate-Limits auch außerhalb GitHub koordiniert werden. Der vorbereitete
Workflow wurde noch nicht auf GitHub ausgeführt. [ORKG-025](docs/tickets/ORKG-025-github-candidate-research.md).

## Manueller ORKG-Suchlauf

Der Workflow **Manual ORKG research** kann nach dem Merge auf GitHub unter
**Actions → Manual ORKG research → Run workflow** gestartet werden. Er sucht
im ORKG-Papertitel, ruft maximal 20 Treffer von genau einer Seite ab und stellt
die ungeprüften Metadaten für sieben Tage als JSON-Artefakt bereit. Er erstellt
keine Relevanzbewertung und speichert keine ORKG-Rohantwort. E-Mail-Versand
ist noch nicht implementiert; der Maildienst wird später ausgewählt.

Vor einer echten Ausführung müssen GitHub-Artefaktzugriff, Datenschutz und
Quellrechte geprüft werden. Ein Live-Test des Adapters steht aus. Technische
Details: [Ticket ORKG-019](docs/tickets/ORKG-019-manual-research.md).

## Abhängigkeiten mit Renovate

`renovate.json` bereitet Update-PRs für Python-Abhängigkeiten, GitHub Actions
und Docker-Compose-Images vor. Kein Automerge: Änderungen und CI-Ergebnisse
müssen geprüft werden. Ein Lockfile gibt es noch nicht; transitive Abhängigkeiten
sind nicht vollständig abgedeckt. PostgreSQL-Major-Updates benötigen einen
separaten Migrations- und Backupplan.

Die bestehende Mend-gehostete Renovate-App bleibt vorerst aktiv. Ein eigener
GitHub-Actions-Runner ist vorbereitet, aber nicht als Ersatz bestätigt; beide
Runner sollen nicht unkoordiniert parallel arbeiten. Der vorbereitete Workflow
prüft täglich um 05:17 UTC und kann Branches, PRs und ein Dashboard-Issue
erstellen; manuelle Auslösung auf `main` ist ein schreibfreier Dry Run. Er
benötigt eine eigene GitHub App und Secrets. Details und Aktivierung:
[Ticket ORKG-018](docs/tickets/ORKG-018-renovate.md).

## Statusberichte

Jede Ticketbearbeitung soll einen maschinenlesbaren Reviewbericht nach dem
Vertrag in `docs/agent-protocol.md` liefern.
