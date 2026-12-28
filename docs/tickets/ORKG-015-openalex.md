# ORKG-015: OpenAlex als experimentelle Quelle

Status: in Arbeit; Review erforderlich. Der bestehende Arbeitszweig enthält uncommittete Vorarbeiten zu ORKG-004/014/022; keine Änderung auf GitHub. Die neue Quelle wird wegen dieser Abhängigkeit zunächst hier bearbeitet und muss vor Merge isoliert reviewt werden.

## Ziel

Read-only Suchadapter für OpenAlex (`GET https://api.openalex.org/works`) und Integration in den manuellen lokalen Kandidatenlauf. Es geht um Kandidatensuche, nicht um bestätigte Relevanz. Keine externen Schreibaktionen, kein LLM, kein PDF-Download, kein E-Mail- oder GitHub-Actions-Lauf.

## Quellen und Bedingungen

- [OpenAlex API / Authentifizierung](https://docs.openalex.org/api/authentication): ohne Schlüssel gemeinsames kostenfreies Tagesbudget pro Netzwerk; kostenlose persönliche Schlüssel haben gesonderte Limits. Keine Registrierung oder Schlüssel automatisch anlegen. Der Prototyp verwendet keine Schlüssel und kein Prepaid-Konto.
- [OpenAlex Suche](https://docs.openalex.org/how-to-use-the-api/get-lists-of-entities/search-entities): `search` umfasst Titel, Abstract, Suchvolltext und Keywords; ein Index-Treffer bedeutet nicht, dass Volltext abrufbar ist. `meta.timed_out` kennzeichnet unvollständige Ergebnisse. Suchkosten laut Dokumentation $0.001 pro Anfrage im jeweiligen Budget, können sich ändern.
- [OpenAlex Work-Attribute](https://docs.openalex.org/api-entities/works/work-object): `abstract_inverted_index`, DOI und OpenAlex ID; `publication_date` kann durch Platzhalter geschätzt sein (`publication_date_precision`). Suchmetadaten sind laut OpenAlex CC0; Rechte einzelner Volltexte und Drittinhalte separat prüfen. Keine Annahme, dass Paper selbst CC0 ist.

## Akzeptanzkriterien

1. Ein explizit erzeugter Client ohne Credentials, begrenzte Anzahl von GET-Anfragen, festes HTTPS-Ziel, Timeouts, begrenzte Retries und Rate Limit; im manuellen Workflow ein Versuch. Keine Redirects, keine API-Key-Übernahme. Nur erste Seite mit maximal 5 Kandidaten.
2. JSON-Schema und Paginierung validieren, unsichere URLs/IDs zurückweisen; fehlende optional verfügbare Metadaten bleiben sichtbar. Titel kann laut API fehlen; solche Treffer nicht stillschweigend ignorieren. Rohantwort nur temporär, keine Speicherung. Timeouts, 429 und Response-Größe sicher behandeln. Unvollständige, `timed_out`-Antworten nicht als vollständigen Erfolg ausgeben.
3. Quelle, Abrufzeit, angefragte Phrase, sortierte Quelle, ID und ggf. DOI, Veröffentlichungsdatum und Datumpräzision getrennt führen. Abstract aus Inverted Index ausschließlich bei gültigem, lückenlosem Index rekonstruieren, abweichende oder nicht nachprüfbare Daten ablehnen oder explizit nicht beurteilen; keine Volltexte ausgeben. Kein automatisches Zusammenführen von IDs oder Werken.
4. Separate Suchquelle im bestehenden Kandidatenlauf und versionierter Ausgabevertrag; ORKG und arXiv bleiben unverändert. Kein Ranking oder evidenzbasierte Bewertung erfinden; leere Daten `not_assessable`. Bei einem Fehler werden keine Ergebnisse als vollständiger Lauf ausgegeben.
5. Mocktests, Netzsperre, Kontrakt- und Fehlertests; neue API-Doku, ADR, Backlog, Reviewbericht und Einschränkungen. Keine zusätzlichen Abhängigkeiten.

## Folgearbeit

Begrenzte Mehrseitigkeit, nutzerseitige Zeitfenster mit ehrlich dokumentierter quellenspezifischer Semantik, DOI-Abgleich und Aktualitätsgewichtung sind Folgetickets; Crossref und Semantic Scholar ebenfalls. Die harte 1-USD-LLM-Laufgrenze ist weiterhin nicht nachgewiesen. Der kombinierte Workflow wurde nur mit Mocks getestet; ein einzelner öffentlicher GET mit `search` und `select` lieferte eine echte JSON-Seite (nicht mit dem Adapter). Dessen tatsächliche Integrationskompatibilität bleibt offen. `meta.timed_out` fehlt laut Suchdokumentation bei vollständigen Antworten; das wird so interpretiert. Die strenge Übereinstimmung von `per_page` und Trefferzahl kann bei zulässigen API-Änderungen ganze Seiten ablehnen. Kein Produktivbetrieb.
