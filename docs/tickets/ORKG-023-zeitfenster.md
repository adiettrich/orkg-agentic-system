# ORKG-023: Quellenbezogene Zeitfenster und Aktualität

Status: geplant, nicht implementiert. Nutzer wünscht optionale Zeitspanne und neuere Arbeiten bevorzugt. Aktualität darf fachliche Relevanz nicht ersetzen. Vor Integration ist ein menschenbewertetes Relevanz- und Aktualitätsmodell erforderlich (ORKG-007/017).

## Recherche

- [ORKG Paper API](https://orkg.org/api/): `created_at_start/end` beziehen sich auf den ORKG-Datensatz, nicht auf die Veröffentlichung. Veröffentlichungsjahr/-monat können in Paper-Metadaten vorkommen. Ein Publikationszeitfilter ist nicht belegt. Nur eine zuvor begrenzte Titelsuchseite nachträglich zu filtern kann passende Paper auslassen.
- [arXiv API](https://info.arxiv.org/help/api/user-manual.html#51-details-of-query-construction): `submittedDate` hat Minutenauflösung und GMT; `published` ist die erste Version. Für Tagesende mit Folgetag-Grenze suchen und danach lokal Endtag-exklusiv prüfen; Upstream-Grenzsemantik vor Livebetrieb validieren. Aktuelle Phrasensuche paginiert nicht.
- [OpenAlex](https://docs.openalex.org/data/works/dates): Veröffentlichungsdatum kann aus Jahres-/Monatsangaben mit Platzhaltern entstehen. `publication_date_precision` erhalten, ungenaue Daten bei tagesgenauen Filtern explizit als unbestimmt ausweisen, nicht nach exakten Tagen bewerten. OpenAlex kann Versionen zusammenfassen.

## Akzeptanzkriterien

- Optionales Start-/Enddatum pro Lauf; ungültige oder vertauschte Grenzen vor jedem Netzaufruf zurückweisen.
- Quellenabhängige Datumssemantik dokumentieren und je Quelle angeben, ob Filter serverseitig, lokal, nicht durchführbar oder Datum unbestimmt ist. Keine falsche Vollständigkeit behaupten.
- Begrenzte Pagination und Überlappung separat spezifizieren; Fehlermeldungen pro Quelle, keine stillschweigend verworfenen Datensätze.
- Ergebnisdaten behalten Originaldatum und Präzision; `not_assessed` bleibt ohne LLM-Bewertung. Keine reine Datumssortierung als Relevanzrangfolge ausgeben.
- Tests für Zeitzonen, inklusive Randfälle, ungenaue oder fehlende Daten, Datumsplatzhalter und veränderliche Suchseiten. API-/Limit- und Rechtsprüfung; Review.
