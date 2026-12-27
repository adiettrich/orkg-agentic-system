# ORKG-019: Manueller ORKG-Suchlauf als JSON-Artefakt

- Status: implementiert; Review, Commit, Push und echte Ausführung ausstehend.
- Ziel: Ein kleiner, bewusst manueller ORKG-Leselauf per `workflow_dispatch`, der genau **eine** Titelsuchseite als JSON-Artefakt erzeugt.
- Basis: `feature/renovate-dependencies`

## Umfang

1. GitHub-Action nur per `workflow_dispatch`; **kein** `schedule`, kein kontinuierlicher Betrieb.
2. Eingabe ist nur der Query-Text; Standardwert `knowledge graph`. Die Workflow-Eingabe wird nur über eine Umgebungsvariable an die CLI übergeben, nicht ungeprüft direkt in Shell-Interpolation.
3. Die CLI nutzt ausschließlich den bestehenden öffentlichen Read-only-Adapter `OrkgPaperClient` gegen `GET /api/papers` mit dem Parameter `title`.
4. Es wird genau **eine** Seite mit maximal **20** Ergebnissen geladen. Keine Folgeseiten, keine automatische Relevanzbewertung, keine LLM-Nutzung, keine Credentials.
5. Ausgabe ist genau **eine** JSON-Datei mit nachvollziehbarer Suchanfrage, Abrufzeit, Quelle, ORKG-Paper-IDs, optionalen DOIs und Metadaten sowie einem ausdrücklichen Hinweis, dass die Ergebnisse ungeprüft und nicht vollständig sind.
6. Rohantworten der ORKG-API werden **nicht** im Artefakt archiviert oder veröffentlicht.
7. Bei Fehlern bricht der Lauf mit Exit-Code ungleich null ab; es wird kein unvollständiges Artefakt hochgeladen und keine sensitiven Rohdaten werden ausgegeben.
8. Das GitHub-Artefakt wird nur bei erfolgreichem vollständigem Lauf hochgeladen und nach 7 Tagen gelöscht.

## Akzeptanzkriterien

- Workflow besitzt `permissions: contents: read`, `workflow_dispatch`, `concurrency` und ein Job-Timeout.
- Die CLI validiert Query, Output-Pfad und lokale Limits robust.
- Suchsemantik ist exakt dokumentiert: **eine** öffentliche ORKG-**Titelsuche**, **eine** Seite, **maximal 20** Ergebnisse, **keine Relevanzbewertung**.
- Das Artefakt enthält **ORKG-Paper-ID** und optional **DOI** getrennt; beide Identifier werden nicht verwechselt oder dedupliziert.
- Keine Rohantwort im Artefakt, keine Archivierung unveränderter Rohdaten, keine Ausführung mit Zugangsdaten.
- Tests laufen nur mit Mocks, ohne Netz und ohne neue Abhängigkeiten.
- E-Mail-Versand ist **nicht** Teil dieses Tickets; das Artefakt dient als manueller Zwischenschritt. E-Mail ist Folgearbeit.

## Grenzen und offene Punkte

- Rechte, Sichtbarkeit und Zugriff auf GitHub-Artefakte hängen von GitHub-Repository- und Organisationsrechten ab; das ist vor Nutzung fachlich und organisatorisch zu prüfen.
- Datenschutz, Nutzungsbedingungen, Lizenz- und Attributionspflichten des ORKG und verlinkter Drittquellen sind noch zu prüfen.
- Ein echter API-Smoke-Test wurde in diesem Arbeitslauf **nicht** durchgeführt; Live-Verifikation bleibt blockiert/offen.
- Das Artefakt ist kein Review-Ergebnis, keine Vollständigkeitsgarantie und keine fachliche Relevanzbewertung.
- Da nur eine Titelseite geladen wird, können weitere Treffer auf späteren Seiten fehlen.
- Keine Rohdatenarchivierung: Dieses Ticket widerspricht bewusst keiner späteren, separat freizugebenden Archivierungsentscheidung; es speichert aktuell nur normalisierte Metadaten im JSON-Artefakt.

## Folgearbeit

- E-Mail-Integration separat spezifizieren (ORKG-020); der Nutzer wählt den
  Maildienst später. Keine SMTP-Zugangsdaten oder Mailadressen hinterlegen.
- Rechte-/Lizenzprüfung dokumentieren.
- Optional spätere Review-Oberfläche oder manuelle Nachbearbeitung definieren.
