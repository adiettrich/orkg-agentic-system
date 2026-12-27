# ADR-0010: Manueller quellenübergreifender Kandidatenlauf

- Status: Proposed; Review erforderlich
- Datum: 2026-12-27
- Kontext: ORKG-022; ergänzt ADR-0008 und ADR-0009, ersetzt deren bestehende Workflows nicht.

## Entscheidung

Ein eigener, explizit gestarteter lokaler Lauf kombiniert je eine begrenzte, sequenzielle Seite aus ORKG (Titel) und arXiv (Titel/Abstract). Die Forschungsbeschreibung ist lokal; der Mensch gibt eine separate Suchphrase an, die an beide öffentlich lesenden Dienste gesendet wird. Ein versioniertes Ergebnis kann optional lokal gespeichert werden. Ein Fehler einer Quelle bricht den gesamten Lauf ab; keine Teilmenge wird als erfolgreich gekennzeichnet. Die bisherigen GitHub-Actions, ORKG-Verträge und der Smoke-Test bleiben unverändert.

Ergebnisse bleiben pro Quelle separat und ungeprüft; es findet keine automatische Dublettenfusion, Relevanzbewertung, Modellverarbeitung oder Volltextsuche statt. Bei fehlendem Abstract: `not_assessable`; vorhandener Inhalt ohne Bewertung: `not_assessed`. Keine erfundenen Belege oder Scores. Die Suche kann keine vollständige Abdeckung garantieren. Originalantworten werden nicht ins Artefakt aufgenommen. Der Nutzer muss Rechte, Datenschutz und Retention vor Speicherung/Weitergabe prüfen.

## Begründung / Konsequenzen

Ein getrenntes Suchwort verhindert, dass eine freie, möglicherweise vertrauliche Forschungsbeschreibung unbemerkt an Dritte gesendet oder ohne Modellkompetenz in Suchsyntax umgewandelt wird. Die minimale Ergebnismenge erlaubt manuelle Sichtung, löst aber den eigentlichen Nutzerwunsch nach freiem Prompt und Relevanzrangliste noch nicht. Vor künftiger Modellverarbeitung gelten ADR-0005, die Zulässigkeits- und Budgetvorgaben aus ORKG-021 und eine separate Freigabe. Keine Produktivfreigabe. Globale arXiv-Rate-Begrenzung ist vom Betreiber zu koordinieren; parallele Prozesse oder unmittelbare Neustarts bleiben ein Risiko.
