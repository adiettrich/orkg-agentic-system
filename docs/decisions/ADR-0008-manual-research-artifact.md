# ADR-0008: Manueller ORKG-Suchlauf als kurzes JSON-Artefakt

- Status: Proposed
- Datum: 2026-12-27
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: `src/orkg_system/workflows/manual_research.py`, `.github/workflows/manual-research.yml`, GitHub Actions Artefakte

## Kontext

Für eine frühe, nachvollziehbare Recherche soll ein bewusst kleiner ORKG-Leselauf möglich sein, ohne kontinuierlichen Betrieb, ohne LLM-Bewertung und ohne produktive Schreibpfade. Der Lauf soll manuell ausgelöst werden und ein einfaches Artefakt für die weitere menschliche Sichtung liefern.

Gleichzeitig bestehen offene Punkte zu Rechten auf GitHub-Artefakte, Datenschutz, Lizenz- und Attributionspflichten sowie zu zulässiger Rohdatenarchivierung. Diese Punkte dürfen durch den ersten Workflow nicht stillschweigend vorweggenommen werden.

## Entscheidung

Es wird ein separater manueller GitHub-Workflow mit `workflow_dispatch` eingeführt, der genau **eine** öffentliche ORKG-**Titelsuchseite** über den bestehenden `OrkgPaperClient` abfragt.

Rahmenbedingungen:

- nur öffentliche Read-only-Zugriffe,
- keine Credentials,
- kein `schedule`, kein kontinuierlicher Betrieb,
- genau eine Seite,
- maximal 20 Ergebnisse,
- keine LLM-Nutzung,
- keine automatische Relevanzbewertung,
- Ausgabe in genau eine JSON-Datei,
- Upload nur bei erfolgreichem vollständigem Lauf,
- Artefakt-Retention 7 Tage.

Das JSON-Artefakt enthält nachvollziehbare Anfrage- und Quellenmetadaten, Abrufzeit, ORKG-Paper-ID, optionale DOI, Titel, Autoren und optionale Publikations-URL. Es enthält ausdrücklich Hinweise, dass die Ergebnisse ungeprüft und nicht vollständig sind.

Rohantworten der ORKG-API werden **nicht** im Artefakt archiviert oder veröffentlicht. ORKG-Paper-ID und DOI werden getrennt geführt und nicht verwechselt.

## Begründung

- Manuelle Auslösung reduziert Risiko und Kosten.
- Eine einzelne Titelseite begrenzt Last, Laufzeit und Komplexität.
- Ein einfaches JSON-Artefakt ist testbar, nachvollziehbar und ohne weitere Infrastruktur nutzbar.
- Der bestehende `OrkgPaperClient` stellt Timeouts, Retry-Budget und Rate-Limit-Grundlagen bereit.
- Der Verzicht auf Rohantworten im Artefakt reduziert Datenschutz-, Lizenz- und Datenabflussrisiken.

## Alternativen

- Geplanter oder periodischer Workflow: verworfen wegen noch ungeklärter API-, Rechte- und Betriebsfragen.
- Mehrseitige Suche: vorerst verworfen, da Vollständigkeit, Budget und Seitengrößenänderungen separat geregelt werden müssen.
- Automatische Relevanzbewertung per LLM oder Regelmodell: verworfen für diesen Schritt, da Semantik und Qualitätsmaßstäbe getrennt entschieden werden sollen.
- Rohantworten im Artefakt speichern: verworfen, bis Datenschutz, Lizenz und Aufbewahrung bestätigt sind.
- E-Mail-Versand direkt aus dem Workflow: nicht Bestandteil dieser Entscheidung; Folgearbeit.

## Konsequenzen

- Das Artefakt ist nur ein manueller Zwischenstand und ersetzt keine fachliche Prüfung.
- Ergebnisse sind per Design unvollständig, weil nur eine Titelsuchseite geladen wird.
- GitHub-Artefakte unterliegen GitHub-Zugriffsrechten; Sichtbarkeit, Datenschutz und organisatorische Freigaben müssen separat geprüft werden.
- API-Smoke-Tests gegen die echte ORKG-Instanz sind weiterhin offen; diese ADR behauptet keine erfolgreiche Live-Ausführung.
- Wenn später E-Mail, weitere Quellen, Relevanzbewertung oder Archivierung hinzukommen, sind neue Tickets und ggf. weitere ADRs nötig.

## Offene Punkte

- Rechte, Retention und Zugriff auf GitHub-Artefakte im konkreten Repository
- Datenschutz- und Lizenzprüfung für ORKG und verlinkte Drittquellen
- Maildienst, Empfänger, Secret-Management und E-Mail-Format: später festlegen
  (ORKG-020); automatischer E-Mail-Versand noch nicht implementiert
- Bedarf an mehrseitigen Suchen, zusätzlichen Quellen oder Review-Oberfläche
