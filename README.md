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

## Statusberichte

Jede Ticketbearbeitung soll einen maschinenlesbaren Reviewbericht nach dem
Vertrag in `docs/agent-protocol.md` liefern.
