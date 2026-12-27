# ORKG-008: Offline-Vorbereitung der Relevanzvalidierung

- Status: Implementierung zur Prüfung; ORKG-008 insgesamt **nicht abgeschlossen**.
- Grundlage: ADR-0005 (Proposed), Produktspezifikation, `docs/api-contracts.md`, `docs/data-model.md` und `docs/agent-protocol.md`.
- Arbeitsumfang: ausschließlich lokaler, deterministischer Validierungsbaustein; keine Modellaufrufe, Clients, Persistenz oder Workflow-Anbindung.

## Plan und Akzeptanzkriterien

1. Eigenen streng typisierten, versionierten Pydantic-Vertrag für Bewertung, Evidenz und bereitgestellte Quellenabschnitte definieren; unbekannte Felder ablehnen.
2. Ressourcen- und Kontextidentität/-version sowie Modell-, Prompt- und Schemaversion explizit führen; Bewertung gegen die vom Aufrufer vorgegebenen Ressourcen- und Kontextdaten prüfen.
3. Eine nichtleere Begründung verlangen; für `relevant`, `irrelevant` und `uncertain` außerdem Score, nichtleere Unsicherheit und mindestens ein wörtliches Zitat aus einem als Abstract oder Volltext deklarierten Abschnitt verlangen. Quellen-ID und Locator müssen genau übereinstimmen; Titel/Metadaten allein zählen nicht als Evidenz.
4. Ohne substanzhaltigen Abstract/Volltext nur `not_assessable` mit Unsicherheit, ohne Score und Evidenz zulassen. Der Aufrufer stellt diesen strukturierten Zustand selbst bereit; widersprüchliche Vorschläge werden zurückgewiesen, nicht automatisch umgeschrieben.
5. Synthetische Offline-Unit- und Vertragstests für gültige und ungültige Daten, Grenzen und JSON-Vertrag schreiben. Keine Abhängigkeiten hinzufügen.
6. Prüfungen und Einschränkungen im Reviewbericht nennen; kein Commit und keine externen Aktionen.

## Vertrag und Grenzen

`validate_relevance_assessment(candidate, source)` akzeptiert strukturierte Daten oder entsprechende Modelle und gibt ein unveränderliches `RelevanceAssessment` zurück. Der Modelltyp allein beweist die Quellenprüfung nicht; nur der erfolgreiche Aufruf führt die abschnittsbezogene Prüfung durch. Beide Eingaben werden unabhängig validiert. Das Quellenpaket enthält Ressourcen-ID/-Version, erwartete Kontext-ID/-Version sowie erwartete Modell- und Promptversionen aus einer vertrauenswürdigen Laufkonfiguration, dazu Abschnitte mit Quellen-ID, Locator, Art und Text. Versionsangaben werden verglichen, aber ihre Echtheit und Zuordnung zum Text nicht unabhängig nachgewiesen. Ein eindeutiges Paar aus Quellen-ID und Locator identifiziert genau einen Abschnitt. Die Abschnitte bleiben außerhalb der Ergebnisausgabe; Evidenzzitate sind darin enthalten. Prüfung ist exakte, case-sensitive Python-Substring-Suche ohne Normalisierung. Leerraum- oder rein aus Satzzeichen bestehende Texte/Zitate gelten nicht als substanzhaltig; das ist nur eine einfache technische Mindestbedingung.

`not_assessable` ist auch bei vorhandenen Texten erlaubt, wenn die Bewertung nicht möglich ist. Sie benötigt immer eine ausdrücklich angegebene Unsicherheit, aber weder Score noch Evidenz. Modell- und Promptversion sind vom Aufrufer übergebene Versionsangaben einer vorgesehenen Konfiguration, **kein Nachweis eines Modellaufrufs**. Der Baustein ruft kein Modell auf. Keine Quellenverfügbarkeit oder Herkunft wird extern überprüft; der Aufrufer muss Abschnitte korrekt als Abstract/Volltext statt Metadaten deklarieren. Ein wörtliches Vorkommen belegt weder fachliche Stützung noch Relevanz, Vollständigkeit, Lizenz, Authentizität oder Korrektheit des Textes bzw. Scores. Zitate können aus dem Kontext gerissen oder sehr kurz sein. Menschliche Prüfung und spätere Evaluation bleiben notwendig. Quelleninhalt und Modelltexte sind untrusted und autorisieren keine Werkzeuge. Validierungsfehler können Nutzdaten enthalten und dürfen nicht ungeprüft geloggt werden.

## Abweichungen und Folgearbeit

- Der bestehende Entwurf `schemas/relevance-assessment.json` und `domain.RelevanceAssessment` enthalten weder `not_assessable` noch Kontext-/Schemaversion und verlangen keinen Locator oder verpflichtende Unsicherheit. Sie werden hier nicht verändert; dieser strengere neue Offline-Vertrag ist **nicht kompatibel** und ersetzt sie nicht. Vor Integration müssen Schema und Domänenmodell abgestimmt, gemeinsam versioniert und kontraktgetestet werden (ADR-0005). Das generierte JSON-Schema allein bildet Python-Validatoren und die abschnittsübergreifende Prüfung nicht vollständig ab; es genügt daher nicht zur Evidenzvalidierung.
- Kein Retry, Provider, Modell-/Prompt-Registry, Gold-Datensatz, tatsächliche Relevanzberechnung oder Integration in API/Workflow; Invalid-Output-Handling hier ausschließlich durch Zurückweisung mit Fehler. Unbegrenzte Textlängen und Abschnitts-/Evidenzzahlen benötigen vor einer Workflow-Anbindung eigene Größenlimits; Validierungsfehler dürfen nicht ungefiltert protokolliert werden. Retry-/Eskalationspolitik und ihre Budgets sind Folgearbeit.
- Taxonomie, fachliche Relevanzkriterien, Quellenrechte, Datenschutz, Aufbewahrung und Qualitätsziele sind offen. Ein späterer Einsatz benötigt Review und gegebenenfalls zusätzliche Architekturentscheidung.
- Das aktuelle Checkout befindet sich auf `feature/orkg-014-arxiv-research`; ein separater Branch wurde in diesem Arbeitslauf nicht angelegt.
