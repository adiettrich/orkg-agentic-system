# ADR-0001: Repository und Technologie-Stack

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: gesamtes Repository, CI, lokale Entwicklung

## Kontext

Das Projekt benötigt eine reproduzierbare Grundlage für agentische Recherche-
und Kategorisierungsdienste. Die Fachdomäne und einige Laufzeitentscheidungen
sind noch nicht bestätigt.

## Entscheidung

Vorläufig wird ein Python-Projekt mit Python 3.12+, FastAPI, Pydantic v2,
PostgreSQL, pytest, Ruff, mypy und Docker Compose vorbereitet. Das Packaging
verwendet `pyproject.toml` mit Hatchling als Build-Backend und pip-kompatiblen
Extras für Entwicklungsabhängigkeiten. CI läuft auf GitHub Actions und führt
Linting, Typprüfung, Tests und Contract-Tests aus.

Diese Entscheidung ist ein Bootstrap-Vorschlag und muss vor produktiver
Entwicklung menschlich bestätigt werden.

## Begründung

Python passt zum erwarteten Agenten-/Datenverarbeitungsökosystem; FastAPI,
Pydantic, pytest, Ruff und mypy schaffen klare Verträge und automatisierte
Qualitätsprüfungen. PostgreSQL bietet relationale Konsistenz und
Versionierbarkeit. Docker Compose reduziert lokale Infrastrukturabweichungen.

## Alternativen

- TypeScript/Node.js: gutes Web-Ökosystem, aber derzeit nicht gewählt.
- Rust/Go: starke Laufzeit- und Deployment-Eigenschaften, aber höherer
  Integrationsaufwand für den erwarteten Agenten-Stack.
- Andere Datenbanken: erst nach konkreten Such-, Vektor- und Audit-Anforderungen
  bewerten.
- Andere CI-Systeme: abhängig von Repository-Hosting und Organisationsvorgaben.

## Konsequenzen

- Python-Version und Abhängigkeiten müssen regelmäßig aktualisiert werden.
- PostgreSQL-Betrieb, Migrationen und Backup-Strategie werden benötigt.
- Das gewählte Framework legt noch keine Agenten-Orchestrierung oder LLM-
  Anbieter fest.
- Build-/Lockfile-Strategie und Produktionshosting sind weiter zu präzisieren.

## CI-Verzeichnis im aktuellen Checkout

Das eigenständige Git-Repository liegt in `orkg-agentic-system`; die Workflows
liegen dort unter `.github/workflows/`. Die Dateien sind für eine Projektwurzel
ohne zusätzliches Unterverzeichnis konfiguriert. Die Korrektur muss noch
committet und gepusht werden; eine tatsächliche CI-Ausführung ist nicht belegt.

## Dependency-Updates (ORKG-018, Proposed)

Renovate wird als GitHub-Actions-Workflow in diesem Repository betrieben; zur
Authentifizierung ist eine eigene, auf dieses Repository beschränkte GitHub App
vorgesehen. Der manuelle Lauf ist ein Dry Run, der tägliche Zeitplan darf nach
Aktivierung Update-PRs und ein Dashboard erstellen. Automerge ist deaktiviert.
Ein Python-Lockfile wird weder vorausgesetzt noch erstellt. App-Einrichtung und
Berechtigungen benötigen menschliche Freigabe. Fehlender Lockfile und der
Umgang mit PostgreSQL-Major-Updates bleiben Risiken; siehe Ticket ORKG-018.

## Offene Punkte

- genaue Python-/Dependency-Pinning- und Lockfile-Strategie
- Produktionshosting und Deploymentmodell
- Orchestrierungsframework (siehe ADR-0003)
- Vektorsuche und zusätzliche Infrastruktur
- menschliche Bestätigung des Stacks
