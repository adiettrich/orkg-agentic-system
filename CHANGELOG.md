# Changelog

Alle relevanten Änderungen an diesem Projekt werden hier nachvollziehbar
festgehalten.

## [Unreleased]

### Added

- Bootstrap-Dokumentation, ADR-Entwürfe und Repository-Struktur
- Python-Projektkonfiguration mit Ruff, mypy und pytest
- versionierte JSON-Schemas für Ressourcen, Bewertungen, Extraktionen,
  Klassifikationen und Agentennachrichten
- typisierte ORKG-Adapter-Schnittstelle mit sicherem Read-only-Mock
- CI-Prüfungen für Linting, Typprüfung und Tests
- Entwurf für Themenprofil, Quellenreihenfolge und ORKG-004-Implementierungsplan
- Experimenteller, begrenzter Read-only-Paper-Adapter mit Pagination und Rohdatenübergabe
- Selbstgehosteten Renovate-GitHub-Action-Workflow mit manueller Dry-Run- und
  zeitgesteuerter PR-Erstellung vorbereitet; eigene GitHub App erforderlich
- Manueller ORKG-Titelsuchlauf mit zeitlich begrenztem JSON-Artefakt vorbereitet
- Experimenteller arXiv-Metadatenadapter und Offline-Evidenzvalidierung;
  kein automatischer Recherche- oder LLM-Lauf
- OpenRouter-Budget- und Rechte-Gate für spätere Integration dokumentiert
- Manueller ORKG-/arXiv-/OpenAlex-Kandidatenlauf mit separater Suchphrase und
  optionalem lokalem JSON, ohne Relevanzbewertung oder Modellaufruf.
  OpenAlex-Erweiterung ändert den lokalen Ergebnisvertrag auf Version 2.0.
- Manueller GitHub-Drei-Quellen-Lauf mit separatem Metadatenartefakt vorbereitet;
  kein LLM und keine Abstracts im Artefakt.

### Fixed

- `Retry-After` mit führenden Nullen korrekt interpretieren.
- CI-Konfiguration auf das eigenständige Projekt-Repository ausrichten;
  erfolgreiche Ausführung ist noch nicht nachgewiesen.

### Open

- Produktspezifikation, ORKG-Zugriff, Orchestrierung sowie Sicherheitsmodell
  benötigen menschliche Bestätigung.
