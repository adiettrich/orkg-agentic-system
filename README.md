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
  Paper-Adapter kann nach expliziter Instanziierung öffentliche ORKG-Daten lesen;
  er ist noch nicht in API oder Workflow eingebunden.

## Experimenteller ORKG-Paper-Adapter

`OrkgPaperClient` bietet einzelne, begrenzte Titel-Suchseiten und Einzelabrufe.
Der Vertrag, Einschränkungen und Umgang mit Rohdaten stehen in den
[API-Verträgen](docs/api-contracts.md). Noch keine automatische Recherche,
Speicherung, Relevanzbewertung oder Anbindung an arXiv/OpenAlex.

## CI im aktuellen Checkout

Das Projektverzeichnis ist die Git-Repositorywurzel. Die GitHub-Workflows liegen
unter `.github/workflows/`; eine erfolgreiche Ausführung ist noch nicht bestätigt.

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

Renovate läuft künftig als GitHub Action im eigenen Repository, nicht über die
Mend-gehostete App. Der Workflow prüft täglich um 05:17 UTC; bei manueller
Auslösung auf `main` läuft er im schreibfreien Dry-Run-Modus. Der Zeitplan kann
verzögert ausgeführt werden. Die Action benötigt eine eigene, auf dieses Repo
beschränkte GitHub App mit Repository-Berechtigungen. Anleitung zu App,
Variablen, Secrets und Aktivierung: [Ticket ORKG-018](docs/tickets/ORKG-018-renovate.md).
Der reguläre Lauf kann Branches, Update-PRs und ein Dependency-Dashboard-Issue
erstellen; GitHub-Benachrichtigungen können per E-Mail informieren. Ohne App und
Secrets funktioniert der Lauf nicht. Es ist noch kein echter Lauf erfolgt.

## Statusberichte

Jede Ticketbearbeitung soll einen maschinenlesbaren Reviewbericht nach dem
Vertrag in `docs/agent-protocol.md` liefern.
