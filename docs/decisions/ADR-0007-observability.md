# ADR-0007: Observability

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: Logs, Traces, Agentenläufe, Kostenmessung,
  Datenschutz, Betrieb

## Kontext

Agentische Systeme benötigen Nachvollziehbarkeit über Prompts, Modelle,
Tool-Aufrufe, Validierungsfehler, Laufzeiten und Kosten. Gleichzeitig dürfen
Secrets, personenbezogene Daten und sensible Rohdaten nicht unkontrolliert in
Logs gelangen.

## Entscheidung

Die Anwendung bereitet strukturierte Logs mit `run_id`, `trace_id`,
`tool_call_id`, Komponentenname, Status, Dauer und Fehlerklasse vor. Agenten-
und Tool-Metadaten werden versioniert erfasst. Modell-, Prompt- und
Taxonomieversion sowie geschätzte Token-/Kostenmetadaten werden gespeichert,
sofern die Datenschutz- und Providerbedingungen dies erlauben.

Standardlogs enthalten keine Tokens, Secretwerte oder vollständigen externen
Rohtexte. Redaction, Zugriffskontrolle, Retention und Alarmierung werden vor
Produktion verbindlich festgelegt. OpenTelemetry oder eine alternative
Trace-Technologie bleibt eine Implementierungsentscheidung.

## Begründung

Korrelation und strukturierte Ereignisse ermöglichen Debugging, Kostenkontrolle
und Sicherheitsuntersuchungen. Datenminimierung reduziert den Schaden bei
Logzugriffen.

## Alternativen

- unstrukturierte Textlogs: schlechter filter- und auditierbar
- vollständige Prompt-/Response-Logs: nützlich für Debugging, aber hohes
  Datenschutz- und Datenabflussrisiko
- keine Agenten-Traces: nicht ausreichend nachvollziehbar

## Konsequenzen

- Logging-Schemas und Redaction brauchen Tests.
- Observability erzeugt eigene Speicher- und Kostenanforderungen.
- Datenschutzklassifikation muss mit LLM-/ORKG-Nutzungsbedingungen abgestimmt
  werden.
- Alarmgrenzen und Bereitschaftsprozesse sind zu definieren.

## Offene Punkte

- Backend für Logs/Traces und Hosting
- Retention, Zugriff, Verschlüsselung und Löschung
- Kostenmodell und Tokenmessung je Provider
- Alarmierung und On-Call-Verantwortung
- zulässige Prompt-/Response-Referenzen
