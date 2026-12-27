# Betrieb und lokale Entwicklung

## Lokaler Start

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp env.example.template .env
```

Die lokale Datenbank kann mit `docker compose up -d postgres` gestartet werden.
Produktionszugangsdaten dürfen dafür nicht verwendet werden.

## Konfiguration

Konfigurationsprofile liegen unter `config/`. Secrets kommen ausschließlich aus
der Umgebung oder einem später bestätigten Secret-Manager. `.env` bleibt lokal.

## Health und Logs

Die spätere API soll einen nicht-sensiblen Healthcheck anbieten. Logs müssen
strukturiert sein und mindestens Lauf-ID, Korrelation, Status, Dauer und
Fehlerklasse enthalten. Tokens, vollständige Prompts mit sensiblen Eingaben und
Rohdaten dürfen nicht standardmäßig geloggt werden.

## Backups und Aufbewahrung

Backups, Rohdatenarchiv, Löschung und Aufbewahrungsfristen sind vor Produktion
zu definieren. Wiederherstellung muss in einer isolierten Umgebung getestet
werden. Keine Migration oder Löschung ohne Review und Freigabe.

## Incident-Ablauf

1. Betroffene Agentenläufe und Toolzugriffe stoppen.
2. Keine weiteren externen Schreibaktionen ausführen.
3. Umfang, Zeitpunkt und Datenwirkung sichern.
4. Geheimnisse bei möglicher Kompromittierung rotieren.
5. Ursache, Behebung, Tests und Freigabe dokumentieren.
6. Rollback oder Korrektur erst nach bestätigtem Plan ausführen.

## Manueller ORKG-Suchlauf

Der GitHub-Workflow `Manual ORKG research` wird nach Merge auf den Default-Branch
über Actions → Run workflow manuell gestartet. Der Eingabetext ist eine
öffentliche Titelsuche, kein vertraulicher Inhalt; eine Seite mit höchstens 20
Treffern wird gelesen. Bei Erfolg ist ein JSON-Artefakt sieben Tage verfügbar.
Kein Scheduler und kein E-Mail-Versand sind implementiert. Zugriffsrechte,
Datenschutz, Lizenz und Attribution der gespeicherten Metadaten sind vor
Nutzung zu prüfen. Keinen produktiven oder dauerhaften Betrieb daraus ableiten.

## Produktions-Gate

Produktion ist blockiert, bis Produktspezifikation, Architektur- und
Technologieentscheidung sowie Berechtigungs- und Sicherheitsmodell menschlich
bestätigt sind.
