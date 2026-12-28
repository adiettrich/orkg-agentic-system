# ADR-0012: Manueller GitHub-Kandidatenlauf

- Status: Proposed; Review erforderlich
- Datum: 2026-12-28
- Ticket: ORKG-025; ergänzt ADR-0008 und ADR-0010/0011, ersetzt nicht den lokalen oder den ORKG-only-Lauf.

## Entscheidung

Ein separater GitHub-Workflow mit `workflow_dispatch` führt den bestehenden Kandidatenlauf auf ORKG, arXiv und OpenAlex aus. Eine kurze öffentliche Suchphrase wird über eine Umgebungsvariable übergeben und durch den Python-Workflow validiert, nie als Shell-Syntax interpretiert. Auf ausdrücklichen manuellen Aufruf werden höchstens fünf Treffer der jeweils ersten Seite abgefragt; kein geplanter Lauf, keine LLMs, keine fremden Schreibzugriffe.

Das Ergebnis ist ein separates versioniertes JSON-Artefakt aus Quellenmetadaten, IDs, Titel, Autoren, kanonischen arXiv-/OpenAlex-Links und Zeiten; ORKG-Publikationslinks werden vorsorglich nicht exportiert. Es enthält keine Abstracts, Forschungsbeschreibung oder Rohantworten. Titel und Autoren sind untrusted und können sensible Inhalte enthalten. Die Quellen- und Paginationinformationen machen die Begrenzung sichtbar; keine Relevanzbewertung, Rangliste oder Dublettenfusion. Abfragefehler verhindern einen Upload. GitHub-Aufbewahrung sieben Tage. Prüfen, ob Sichtbarkeit, Datenschutz und Lizenzbedingungen für das konkrete Repository passen; keine sensiblen Eingaben.

## Grenzen

GitHub-Concurrency begrenzt nur diesen Workflow im Repository und garantiert **nicht** die arXiv-Rate- und Verbindungsgrenze über andere Workflows, Rechner, Repositories oder Prozesse. Der Bediener muss global koordinieren. Timeout, Rate-Limits, fehlende Daten und geringe Trefferzahl können den Lauf scheitern lassen oder seine Abdeckung einschränken; kein Produktivbetrieb. Für Volltexte, Abstractübertragung und LLM-Kosten gelten eigene Gates und Freigaben. Ein tatsächlicher GitHub-Lauf ist erst nach Merge/Einrichtung und separater Freigabe zu überprüfen.
