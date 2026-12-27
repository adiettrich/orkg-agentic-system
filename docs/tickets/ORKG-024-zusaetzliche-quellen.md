# ORKG-024: Crossref und Semantic Scholar vorbereiten

Status: geplant; nach OpenAlex separat implementieren und reviewen. Keine API-Aufrufe, Registrierung, Modell- oder Schreiboperationen in diesem Ticket.

## Crossref

[REST-API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) stellt DOI- und bibliografische Metadaten bereit; Abstracts können urheberrechtlich geschützt sein. [Zugriff und Limits](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/): öffentliche Suche ohne Anmeldung; Polite Pool optional, kontaktbezogene Angaben nur nach Freigabe. Veröffentlichung über `from-pub-date`/`until-pub-date`; für spätere Synchronisierung Indexzeit und sich überlappende Fenster getrennt betrachten. Limits, Rechte und Cursor vor Implementierung erneut verifizieren.

## Semantic Scholar

[API-Übersicht](https://www.semanticscholar.org/product/api), [Tutorial](https://www.semanticscholar.org/product/api/tutorial) und [Lizenz](https://www.semanticscholar.org/product/api/license): Paper, Zitationen und Empfehlungen; anonymer Zugriff kann stark gedrosselt werden, für andere Endpunkte ist ein Schlüssel erforderlich. Attribution und Drittquellenrechte beachten; Schlüssel nicht im Chat erfragen oder aus Pi übernehmen.

## Kriterien

Beide Quellen erhalten eigenständige read-only Adapter mit Timeouts, Retry-/Gesamtbudget, Frequenzlimits und synthetischen Mocktests. Keine unsichere automatische Fusion: Quellen-ID, DOI, Version und Provenienz getrennt speichern. Fehlende Abstracts und Datumpräzision kennzeichnen; externe Modellweitergabe, Rohdatenretention und Volltextrechte separat prüfen. Integration in Lauf nur mit versioniertem Ergebnisvertrag, Tests, ADR und Review. Keine vollständige Abdeckung behaupten.
