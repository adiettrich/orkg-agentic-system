# ORKG-025: Manueller Drei-Quellen-GitHub-Lauf

Status: in Arbeit; Review erforderlich. Basis ist der bestätigte Merge auf `main` (Commit `8464949`), eigener Branch `feature/orkg-025-github-candidate-research`. Kein Push oder GitHub-Lauf ohne ausdrückliche Freigabe.

## Ziel

Einen manuell auslösbaren GitHub-Actions-Workflow vorbereiten, der den bestehenden ORKG-/arXiv-/OpenAlex-Kandidatenlauf nicht-interaktiv testbar macht. Der vorhandene ORKG-Workflow bleibt erhalten. Es entstehen ungeprüfte Kandidaten, keine Rangliste und keine Relevanzbewertung.

## Plan und Akzeptanzkriterien

- `workflow_dispatch` mit einer **öffentlichen** kurzen Suchphrase, die an alle drei APIs übertragen wird. Keine Forschungsbeschreibung, Credentials, LLM-Aufrufe, Scheduler oder E-Mail; Eingaben gelten als untrusted und werden nicht in Shell-Code interpoliert.
- Bestehende Adapter wiederverwenden; ein Requestversuch und bis zu fünf Treffer pro Quelle; ein Quellenfehler führt zum Abbruch ohne Upload. Tests ohne Netz, bestehende CLI unverändert.
- Versionsgebundenes JSON-Artefakt: Quelle, tatsächlich verwendete Suchparameter, Zeitstempel, IDs, Titel, Autoren, kanonische arXiv-/OpenAlex-Links und Pagination; ORKG-Publikationslinks werden nicht exportiert. **Keine Abstracts, Forschungsbeschreibung, Rohantwort oder Modellantwort** in Datei oder Logs. Externe Metadaten sind untrusted; Namen/Titel können unerwartete Inhalte enthalten, ein genereller Secret-Ausschluss ist nicht garantiert. Leeres Ergebnis ist nicht mit Vollständigkeit gleichzusetzen. Trefferstatus `not_assessed`/`not_assessable` nach vorhandenen Metadaten bleibt sichtbar, keine erfundenen Begründungen oder Scores.
- Lesender GitHub-Token, Checkout ohne persistente Credentials, Timeout, getrennte Concurrency-Gruppe, kein Push, Upload nur bei Erfolg und 7 Tage Retention. GitHub-Concurrency koordiniert weder externe arXiv-Nutzer noch andere Prozesse, Projekte, Rechner oder Workflows; ein bereits wartender Workflow kann unmittelbar nach einem Rate-Limit starten. Vor Freigabe eines Live-Tests muss organisatorisch sichergestellt sein, dass nur ein Lauf manuell gestartet wird und kein weiterer läuft oder wartet. Bei 429/503 alle wartenden Läufe stoppen und den Server-Cooldown einhalten; bei unbekannter Frist bis zur Klärung keinen weiteren Lauf starten. Betreiber müssen die arXiv-Vorgaben (mindestens drei Sekunden Abstand und eine Verbindung global) beachten.
- Rechte, Attribution, Datenschutz und Zugriff auf GitHub-Artefakte vor einer echten Ausführung prüfen; Metadaten können personenbezogen sein. Inhalt gilt als untrusted. Workflow-/CLI-/Kontrakt-Tests und `actionlint`, Ruff, mypy, pytest. ADR und Reviewbericht.

## Nicht-Ziele und Grenzen

Kein semantisches Prompt-Verständnis, automatische Auswahl von Suchphrasen, Zeitraumfilter, Pagination über eine Seite, Deduplizierung, weitere Quellen, Modellbewertung oder Produktivbetrieb. GitHub-Eingaben und -Logs sind in GitHub sichtbar; keine sensiblen Daten eingeben. OpenAlex verbraucht das pro Runner-Netzwerk geteilte kostenfreie Tagesbudget, kann drosseln und Preise können sich ändern. Die lokale LLM-Grenze von 1 USD bleibt ungelöst; es gibt hier keinen Modell- oder OpenRouter-Aufruf.
