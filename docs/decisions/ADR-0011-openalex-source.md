# ADR-0011: OpenAlex als experimenteller Metadaten-Index

- Status: Proposed, Review erforderlich
- Datum: 2026-12-27; Ticket ORKG-015

## Kontext und Entscheidung

Ein fest auf `https://api.openalex.org/works` begrenzter Read-only-Adapter ergänzt die ORKG- und arXiv-Suche. Nur explizite GET-Suchanfragen, kleine erste Seite, kein Token, keine Redirects; Antworten werden begrenzt und validiert. Die Suche von OpenAlex kann Titel, Abstracts, indexierten Volltext und Keywords betreffen, aber der Adapter lädt keine Volltexte. Optional werden übertragene Abstract-Inverted-Indices nach Validierung in Text rekonstruiert. Dies ist eine verlustbehaftete Rekonstruktion und kein nachgewiesenes Originalzitat.

Die Sortierung nach OpenAlex-Publikationsdatum dient nur der Aktualität und ist keine fachliche Relevanzbewertung. Identitäten, Datum, Unsicherheiten und Herkunft werden separat geführt. Keine Dublettenfusion, LLM-Aufrufe oder ORKG-Schreibzugriffe. Der gemeinsame Kandidatenlauf wird dafür als neuer versionierter Vertrag erweitert; der bestehende GitHub-Workflow bleibt unverändert. Rohdaten werden nur temporär übergeben, nicht automatisch archiviert.

## Risiken und Bedingungen

OpenAlex stellt seine Daten als CC0 dar, jedoch nicht automatisch die verlinkten Originalpaper; Rechte und Datenschutz müssen vor Weitergabe, Archivierung oder Verarbeitung geprüft werden. Die Netzsuche umfasst einen Teilbestand; `meta.timed_out` darf keinen vollständigen Lauf vortäuschen. Datumpräzision ist nicht immer Tag-genau. Ohne API-Key teilen Nutzer ein netzwerkgebundenes Tagesbudget; Suchpreise und Grenzen ändern sich. Kein automatisches Registrieren, kein Prepaid-Konto und keine Secret-Übernahme. Keine Produktionsfreigabe und keine Vollständigkeitsgarantie; Details [ORKG-015](../tickets/ORKG-015-openalex.md).
