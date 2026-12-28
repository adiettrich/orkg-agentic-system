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

## Experimenteller arXiv-Adapter

Der Adapter startet nicht automatisch. Er sucht eine Phrase in Titel/Abstract,
liest maximal eine Seite und speichert nichts. Kein paralleler Betrieb mehrerer
arXiv-Nutzer über kontrollierte Maschinen/Prozesse: Die [arXiv-API-Bedingungen](https://info.arxiv.org/help/api/tou.html)
verlangen global mindestens drei Sekunden Abstand und eine Verbindung; das
kann der Adapter nur innerhalb seiner eigenen Instanz durchsetzen. Auch bei
sequenziellem Clientwechsel oder Neustart muss der Betreiber den Abstand
sicherstellen. Es gibt keinen Cache. Ein einzelner, manuell gestarteter
Smoke-Test ist mit `.venv/bin/python -m orkg_system.workflows.arxiv_smoke`
möglich; er erzeugt weder eine Relevanzbewertung noch eine Datei. Keine
Automatisierung oder Speicherung ohne zusätzliche Prüfung von Rechte-,
Datenschutz- und Retentionvorgaben.

## Manueller Kandidatenlauf mit drei Quellen

`.venv/bin/python -m orkg_system.workflows.candidate_research` startet einen
interaktiven lokalen Lauf. Die Forschungsbeschreibung bleibt lokal; die getrennte
Suchphrase wird öffentlich an ORKG, arXiv und OpenAlex übermittelt. Ausgabe nur am Terminal;
mit `--output ergebnisse.json` entsteht optional eine neue lokale Datei im
bestehenden, nutzereigenen Verzeichnis ohne Gruppen-/Andere-Schreibrecht; ACLs
und Rechte der übergeordneten Verzeichnisse muss der Betreiber prüfen.
Enthaltene Abstracts und Eingaben können sensibel sein;
Rechte, Zugriff und Löschung vor Speicherung oder Weitergabe prüfen. Keine
Relevanzbewertung, kein Modell und keine Volltexte. Laufbedingungen und globale
arXiv-Beschränkung: [ORKG-022](tickets/ORKG-022-manual-multisource.md).
OpenAlex verwendet ohne API-Key ein gemeinsames Netzwerk-Tagesbudget; dessen
Frequenz- und Budgetgrenzen sind ebenfalls durch den Betreiber zu koordinieren.
Quellenrechte und Kosten können sich ändern: [ORKG-015](tickets/ORKG-015-openalex.md).

## Manueller GitHub-Kandidatenlauf

Nach Merge: Actions → `Manual candidate research` → `Run workflow`. Nur öffentliche
englische Suchphrasen eingeben; GitHub-Eingaben und Logs sind repositoryabhängig
sichtbar. Bei Erfolg wird ein Metadaten-JSON für sieben Tage hochgeladen, ohne
Abstracts, Rohantworten, Forschungsbeschreibung oder ORKG-Publikationslinks.
Titel und Autoren sind untrusted und können sensible Daten enthalten. Zugriffsrechte,
Datenschutz, Quellenrechte und Lizenz vor realem Lauf prüfen. Concurrency im
Repository ersetzt keinen globalen arXiv-Limiter; Betreiber koordinieren alle
Maschinen und beachten Server-Cooldowns auch zwischen Läufen. Nicht mehrere
Läufe gleichzeitig starten oder warten lassen: Ein wartender Lauf könnte sofort
nach einem 429/503 starten. Wartende Läufe stoppen; bei unbekannter Wartezeit
vor erneutem Lauf Servervorgaben klären. Es gibt keine E-Mail, kein LLM und kein
Schedule. Ein Live-GitHub-Test steht aus: [ORKG-025](tickets/ORKG-025-github-candidate-research.md).

## Produktions-Gate

Produktion ist blockiert, bis Produktspezifikation, Architektur- und
Technologieentscheidung sowie Berechtigungs- und Sicherheitsmodell menschlich
bestätigt sind.
