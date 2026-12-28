# ORKG-022 Reviewbericht

Status: **Review erforderlich**, nicht abgeschlossen. Der Branch `feature/orkg-014-arxiv-research` enthält bereits uncommittete Vorarbeiten; dieses abhängige Ticket wurde auf demselben Branch bearbeitet. Keine GitHub-Schreibaktion, kein Commit, kein LLM-Aufruf.

## Dateien

- `src/orkg_system/workflows/candidate_research.py`: lokaler interaktiver Kandidatenlauf, eine Seite pro Quelle, optionale lokale JSON-Ausgabe ohne Überschreiben.
- `tests/unit/test_candidate_research.py`, `tests/contract/test_candidate_research_contract.py`: Mock-basierte Tests, keine Netzwerkzugriffe.
- `docs/tickets/ORKG-022-manual-multisource.md`, `docs/decisions/ADR-0010-manual-candidate-research.md`: Ticket, Architektur und Restrisiken.
- `README.md`, `docs/api-contracts.md`, `docs/operations.md`, `docs/backlog.md`, `CHANGELOG.md`: Bedienung und Verträge.
- `docs/tickets/ORKG-021-openrouter-gate.md`: recherchierte Budgetgrenzen und Voraussetzungen ergänzt. `docs/tickets/ORKG-022-review.md`: dieser Bericht.

## Prüfungen

- `.venv/bin/python -m pytest -q`: **264 bestanden**.
- `.venv/bin/ruff check .`, `.venv/bin/mypy src`, `git diff --check`: bestanden; letzteres prüft nur getrackte Dateien.
- `python -m orkg_system.workflows.candidate_research --help`: lokal erfolgreich; kein Live-Aufruf des neuen kombinierten Workflows. ORKG- und arXiv-Anfragen in den Tests mit `httpx.MockTransport` simuliert.
- Unabhängiges Review: Ausgabepfad-Races, Quellenidentität, fehlende Abstracts, Fehlerfälle, Ausgabezustand und globale Rate-Limits untersucht. Nachgebessert: Verzeichnisdeskriptor vor Netzwerkaufträgen halten, private temporäre Datei und atomarer Hardlink ohne Überschreiben; Pfadrechte begrenzen; IDs auch im Terminal; fehlenden Abstract korrekt als vom Adapter nicht bereitgestellt kennzeichnen; stdout vor Dateierstellung leeren; 429-Warnung. Tests ergänzt.

## Offene Risiken und Abgrenzung

- Globales arXiv-Limit über alle Prozesse und Maschinen wird nicht automatisch koordiniert; zwischen Läufen gelten dieselben Bedingungen. `Retry-After` wird nicht ausgegeben: nach 429 nicht direkt neu starten; Servervorgaben gesondert prüfen. Ein Quellenfehler verwirft alle Ergebnisse.
- Die Zielpfadauflösung und das Öffnen des Verzeichnisses sind getrennte Schritte. Schreibbare Vorfahren oder ACLs können trotz Mode-Prüfung einen Austausch oder fremden Zugriff ermöglichen. Nur vertrauenswürdige lokale Verzeichnisse mit überprüften Lese-/Schreib-ACLs verwenden; nicht für mehrbenutzerfähige/produktive Abläufe freigegeben. Die gehaltene Directory-FD schützt nur nach dem Öffnen vor Umlenkung. Hardlinks müssen unterstützt werden.
- Recherchebeschreibung wird lokal eingegeben; die separat angegebene Phrase wird an beide Quellen gesendet. Vor Speicherung und Weitergabe von Eingabe und Abstracts Datenschutz und Quellenrechte prüfen. Keine Datei bei Standardlauf.
- Kein freier Prompt-zu-Suche-Generator, keine semantische Recherche, keine LLM-Bewertung, keine Volltextverarbeitung, keine inhaltliche Relevanzsortierung; kleine Seitengrößen können passende Treffer übersehen. Fehlende ORKG-Abstracts sind nicht gleichbedeutend mit deren Nichtvorhandensein in der Quelle. Der arXiv-Adapter verwirft eine Seite bei fehlendem Abstract.
- OpenRouter kann bereits gestartete Anfragen nach Erreichen des Budgetlimits abschließen und das Cap dabei überschreiten; eine harte Laufgrenze ist nicht nachgewiesen. Kein Live-Modellpfad implementiert. ORKG-021 beschreibt ausstehende Rechte-, Budget- und Providerprüfungen.
- Unabhängiges Review fand verbleibende Einschränkungen wie oben; eine vollständige Produktionsfreigabe oder menschlich bewertete Evaluation ist nicht erfolgt.

```json
{
  "ticket": "ORKG-022",
  "status": "needs_review",
  "files_changed": [
    "src/orkg_system/workflows/candidate_research.py",
    "tests/unit/test_candidate_research.py",
    "tests/contract/test_candidate_research_contract.py",
    "docs/tickets/ORKG-022-manual-multisource.md",
    "docs/tickets/ORKG-022-review.md",
    "docs/tickets/ORKG-021-openrouter-gate.md",
    "docs/decisions/ADR-0010-manual-candidate-research.md",
    "docs/api-contracts.md", "docs/operations.md", "docs/backlog.md",
    "README.md", "CHANGELOG.md"
  ],
  "tests_run": ["pytest -q: 264 passed", "ruff check .", "mypy src", "git diff --check", "candidate_research --help"],
  "tests_passed": true,
  "architecture_impact": true,
  "security_impact": "medium",
  "open_questions": ["Globale arXiv-Koordination und Retry-After", "Pfad- und ACL-Härtung", "LLM-Gateway und harte 1-USD-Grenze", "Lizenzprüfung, Volltexte und fachliche Evaluation"],
  "requires_human_approval": true
}
```
