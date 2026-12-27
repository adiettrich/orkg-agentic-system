# ORKG-004: Read-only Paper-Adapter

- Status: implementiert und nachreviewt; Live-Smoke-Test und menschliche Prüfung ausstehend
- Ziel: Erste begrenzte, nachvollziehbare Paper-Suche über die öffentliche ORKG-API.
- Abhängigkeiten: ORKG-001 bis ORKG-003 konkretisieren; technische Sicherheitsannahmen und Lizenzprüfung vor Integration reviewen.

## Umfang

1. Öffentliche ORKG-API über einen austauschbaren, asynchronen Read-only-Adapter anbinden: `GET /api/papers` und `GET /api/papers/{id}`.
2. Den dokumentierten Titelparameter verwenden und paginieren; interne Seitennummer 1 auf ORKG-Seite 0 abbilden.
3. Antworten in die bestehenden Domänenmodelle normalisieren. Fehlende optionale Daten bleiben leer; ein Abstract ist über den Paper-Endpunkt nicht garantiert.
4. Timeouts, begrenzte Retries mit Backoff, konfigurierbares Rate Limit und Fehlerübersetzung vorsehen. Ein Gesamt-Aufrufbudget für mehrseitige Suchläufe ist noch nicht implementiert.
5. Nur Test-/Mockdaten für automatisierte Tests verwenden; keine ORKG-Schreiboperationen, keine produktiven Credentials, keine LLM-Aufrufe.

## Akzeptanzkriterien

- Suche und Einzelabfrage funktionieren gegen reproduzierbare HTTP-Mocks; externe Kommunikation ist im Test verboten.
- URL-Parameter, Seitenabbildung, ORKG-ID, Titel, Autoren, DOI und Publikations-URL werden getestet; fehlende und ungültige Felder verursachen keine erfundenen Daten.
- Leere Titel und fehlerhafte Einträge werden explizit behandelt und nicht stillschweigend als gültige Ressourcen gespeichert. Der Prototyp lehnt die gesamte betroffene Seite ab; die rohe Antwort steht im Fehler zur manuellen Prüfung bereit.
- Timeout, 429, Retry-After, temporäre Fehler, dauerhafte Fehler, ungültiges JSON und Retry-/Aufrufgrenzen sind getestet. Rate Limits gelten auch für Retries und parallele Aufrufe eines Clients.
- Herkunft und Abrufzeit bleiben nachvollziehbar. Unveränderte Rohantworten werden nur archiviert, wenn Lizenz-, Datenschutz- und Aufbewahrungsfragen geklärt sind; die Übergabe darf keine stillschweigende Archivierung behaupten.
- Keine automatischen Live-Tests in CI. Ein einzelner manueller Smoke-Test ist separat und nur mit begrenztem Requestumfang vorgesehen.
- `pytest`, `ruff check .` und `mypy src` werden ausgeführt; Einschränkungen und Reviewbericht werden dokumentiert.

## Feststellungen und offene Fragen

- Die [API-Spezifikation](https://orkg.org/api/) dokumentiert `title`, `page` (nullbasiert) und `size` für Papers. Das Listenobjekt enthält kein garantiertes Abstract.
- Die [Nutzungsbedingungen](https://orkg.org/page/terms-of-use) erlauben Zugriff ohne Registrierung; die [Lizenzseite](https://orkg.org/page/license) nennt CC0 mit einer Ausnahme für Papers-With-Code-Daten unter CC BY-SA. Rechte an verlinkten Originalpapern sind separat zu prüfen.
- Ein fester erlaubter API-Durchsatz wurde bisher nicht belegt; vor kontinuierlichem Betrieb klären. Temporäre Drosselung und 429 respektieren.
- Die echte API kann leere Titel und unvollständige Metadaten zurückgeben. `OrkgResource` verlangt derzeit einen nichtleeren Titel; betroffene Seiten werden abgelehnt.
- Der Adapter gibt eine einzelne Seite mit ORKG-Pagination zurück, keinen vollständigen Suchlauf. Der Aufrufer muss weitere Seiten und ein eigenes Laufbudget steuern. Ob gemeldete Gesamtzahlen bei veränderlichen Daten stabil sind, ist offen.
- ORKG-Produktionswrites, Taxonomie, LLM-Anbieter und Rohdatenarchiv sind ausdrücklich nicht Teil dieses Tickets.

## Review-Nachbesserung

- Retry-After mit führenden Nullen korrekt als Sekundenwert behandeln und gegen
  lange Eingaben testen; weiterhin kein Retry oberhalb des Wartebudgets.
- Rohantwort-Vertrag für HTTP-Fehler sowie zu große oder komprimierte Antworten
  präzisieren; unvollständige Daten werden nicht als vollständige Rohantwort ausgegeben.
- CI-/Security-Workflows liegen in der eigenständigen Projekt-Repositorywurzel;
  eine erfolgreiche Ausführung nach Commit und Push steht noch aus.

## Nachfolgende Arbeit

Separate Tickets für arXiv und OpenAlex planen. Erst danach Quellenabgleich, versionierte Relevanzbewertung und Evaluation auf menschlich gelabelten Beispielen umsetzen. ORKG-ID, DOI und arXiv-ID nicht verwechseln; unsichere Dubletten nicht automatisch zusammenführen.
