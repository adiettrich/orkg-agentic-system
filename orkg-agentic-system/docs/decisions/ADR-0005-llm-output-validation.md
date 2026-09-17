# ADR-0005: Strukturierte LLM-Ausgaben

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: Agenten, `services`, `schemas`, Evaluation,
  Observability

## Kontext

LLM-Ausgaben können syntaktisch ungültig, unvollständig, widersprüchlich oder
unbelegt sein. Freitext darf nicht direkt in Domänen- oder Persistenzobjekte
übernommen werden.

## Entscheidung

Alle modellgenerierten Übergaben werden zunächst als JSON bzw. Pydantic-v2-
Modelle validiert und zusätzlich auf semantische Invarianten geprüft. Die
Schemas in `schemas/` werden versioniert. Ungültige Ausgaben werden mit
begrenztem Retry und klarer Fehlerklasse behandelt; danach wird der Lauf
abgebrochen oder menschlich eskaliert. Modell-, Prompt- und Schema-Version
werden mit dem Ergebnis gespeichert.

Schema-Validierung autorisiert keine Tool-Aufrufe und ersetzt keine Evidenz-
oder Sicherheitsprüfung.

## Begründung

Strukturierte Verträge verbessern Fehlersichtbarkeit und Testbarkeit. Explizite
Evidenz und Unsicherheit begrenzen unbelegte Aussagen. Versionen ermöglichen
Reproduzierbarkeit und Evaluation.

## Alternativen

- unstrukturierten Freitext parsen: verworfen wegen hoher Ambiguität
- ausschließlich provider-spezifische Structured Outputs: nicht ausreichend,
  da Anbieter- und Laufzeitverhalten variieren
- manuelle Prüfung jedes Outputs: sicherer, aber für Vorfilterung zu teuer;
  für kritische Aktionen weiterhin erforderlich

## Konsequenzen

- Schemas und Modelle müssen gemeinsam geändert und kontraktgetestet werden.
- Retries verursachen Kosten und brauchen Budgets.
- Nicht jede Aussage wird automatisch fachlich wahr; Evidenz bleibt Pflicht.
- Providerabhängige Details müssen in Adaptern gekapselt werden.

## Offene Punkte

- konkrete LLM-Anbieter und Datenresidenz
- Modell-/Prompt-Registry
- semantische Validierungsregeln je Fachdomäne
- Zielwerte für Gültigkeits- und Halluzinationsraten
