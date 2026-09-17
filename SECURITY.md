# Sicherheitsrichtlinie

## Geltungsbereich

Dieses Repository enthält zunächst ein Entwicklungs- und Architektur-Skelett.
Es darf keine produktiven ORKG-Daten verändern. Sicherheitsrelevante
Entscheidungen stehen zusätzlich in `docs/threat-model.md` und den ADRs.

## Grundsätze

- Secrets ausschließlich über die lokale Umgebung oder einen später
  festzulegenden Secret-Manager beziehen.
- `.env` niemals committen oder in Logs ausgeben.
- ORKG-Schreibzugriffe standardmäßig deaktivieren.
- Werkzeuge nach dem Least-Privilege-Prinzip freigeben.
- Externe Eingaben und ORKG-Inhalte als untrusted behandeln.
- LLM-Ausgaben strikt validieren; Validierung ist keine Autorisierung.
- Agentenaktionen, Tool-Aufrufe und Freigaben auditierbar protokollieren.
- Rohdaten, Prompts und Logs nur im Rahmen der Datenschutz- und
  Lizenzfreigaben speichern.

## Melden von Schwachstellen

Bitte keine Sicherheitslücken in öffentlichen Issues mit vertraulichen Details
melden. Verwende einen geschützten, im Projektbetrieb noch festzulegenden
Meldekanal. Bis dahin kann eine verantwortliche Projektperson direkt
kontaktiert werden.

Keine Zugangsdaten, personenbezogenen Daten oder produktiven Endpunkte in
Meldungen aufnehmen, sofern dies nicht zwingend erforderlich ist.

## Reaktion

Jede Meldung wird triagiert, reproduziert, bewertet und mit einer
Behebungsentscheidung dokumentiert. Ein Fix muss Tests, eine Risikobewertung
und gegebenenfalls ein ADR enthalten.

## Bekannte offene Punkte

- konkreter Secret-Manager und Produktionsbetriebsmodell
- Datenschutzklassifikation und Löschfristen
- verbindlicher ORKG-Endpunkt und Authentifizierungsweg
- Schutzmechanismen gegen Prompt Injection im vollständigen Tool-Stack
