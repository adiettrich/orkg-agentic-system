# Produktspezifikation: ORKG Agentic System

- Status: Draft — menschliche Bestätigung erforderlich
- Version: 0.1
- Datum: 2025-02-14

## Ziel

Das System soll Forschende dabei unterstützen, wissenschaftliche Ressourcen
im Open Research Knowledge Graph (ORKG) zu recherchieren, ihre Relevanz für
einen definierten Forschungsbereich zu bewerten, belegte Informationen zu
extrahieren und Ressourcen einer versionierten Taxonomie zuzuordnen.

Der Bootstrap-Umfang schafft ausschließlich die technische und organisatorische
Grundlage. Aussagen über fachliche Genauigkeit oder produktive ORKG-Änderungen
sind noch nicht belegt.

## Nicht-Ziele für den Bootstrap

- keine produktive Fachlogik oder automatische Massenklassifikation
- keine produktiven ORKG-Schreibzugriffe
- keine autonome Freigabe von Agentenergebnissen
- keine Festlegung eines konkreten LLM-Anbieters
- keine verbindliche Taxonomie ohne fachliche Abstimmung
- kein Umgang mit vertraulichen oder personenbezogenen Forschungsdaten ohne
  separates Datenschutzkonzept

## Zielgruppen

- Forschende und wissenschaftliche Informationsspezialisten
- Taxonomie- und Domänenverantwortliche
- Reviewer, die Agentenergebnisse nachvollziehen und freigeben
- Entwickler und Betreiber des Systems

## Zentrale Nutzungsszenarien

1. Eine Person sucht ORKG-Ressourcen für einen Forschungsbereich.
2. Das System erstellt eine nachvollziehbare Relevanzbewertung mit Evidenz.
3. Ein Agent extrahiert strukturierte Aussagen und verknüpft sie mit Quellen.
4. Ein Klassifikationsagent schlägt Taxonomiezuordnungen mit Unsicherheit vor.
5. Ein Mensch prüft, korrigiert und veröffentlicht ein Ergebnis.
6. Ein Betreiber untersucht Agentenläufe, Tool-Aufrufe, Kosten und Fehler.

## Forschungsbereich und Kategorien

Das erste Interessenprofil umfasst LLM-gestütztes Knowledge-Graph Question
Answering und Knowledge Management, RDF-Wissensgraphen sowie LLM-Tools und
MCP. Die erste Anwendung ist eine breite Themenrecherche mit begründeten,
unsicheren Relevanzvorschlägen. Eine Suche anhand einer konkreten
Problembeschreibung ist als spätere Erweiterung vorgesehen.

Eine verbindliche Taxonomie und detaillierte Relevanzkriterien sind **offen**.
Das System muss Taxonomien versionieren und darf Kategorien nicht
stillschweigend verändern.

## Vorgesehene Quellen und Bewertung

ORKG und arXiv sind für die erste Recherche vorgesehen; OpenAlex soll als
breiterer Index folgen. Semantic Scholar und weitere Quellen sind optionale
spätere Ergänzungen. Die Quellenabdeckung ist nicht vollständig garantiert.
Zugriffsbedingungen und Lizenzen sind vor der jeweiligen Integration zu prüfen.

Die Relevanzbewertung soll als Vorschlag durch ein austauschbares LLM erfolgen,
mit einer einfachen regelbasierten Vergleichsbasis. Ein Decision Model kann
später auf demselben menschlich bewerteten Datensatz verglichen werden.
Modell und Anbieter sind offen; Ergebnisse sind keine fachlich bestätigten
Tatsachen. Fehlende Daten und Unsicherheit bleiben sichtbar.

## Funktionale Anforderungen (vorläufig)

- Ressourcen über einen gekapselten ORKG-Adapter lesen und suchen.
- Rohantworten und normalisierte Ressourcenversionen unterscheiden.
- Relevanz, Extraktion und Klassifikation als strukturierte, evidenzbasierte
  Artefakte speichern.
- Unsicherheit, Modell-, Prompt- und Taxonomieversion persistieren.
- Agentenläufe, Tool-Aufrufe und Freigaben auditierbar protokollieren.
- Ungültige oder widersprüchliche Agentenausgaben zurückweisen oder eskalieren.
- Schreiboperationen standardmäßig blockieren.

## Qualitäts- und Sicherheitsanforderungen

- deterministische Validierung aller externen und LLM-erzeugten Daten
- Timeouts, begrenzte Retries und Rate-Limit-Verhalten für ORKG-Aufrufe
- keine Secrets im Quelltext oder in Logs
- reproduzierbare Tests und versionierte Evaluationsdaten
- least-privilege Werkzeug- und Agentenberechtigungen
- menschliche Prüfung vor externen oder fachlich folgenreichen Änderungen

## Erfolgsmetriken (zu operationalisieren)

Die konkreten Zielwerte sind offen und sollen nach Erstellung eines Gold-
Datensatzes festgelegt werden:

- Precision und Recall der Relevanzbewertung
- Genauigkeit und Evidenzabdeckung der Extraktion
- Macro-F1 und Konfusionsmatrix der Klassifikation
- Anteil gültiger strukturierter LLM-Ausgaben
- Anteil der Ergebnisse mit nachvollziehbarer Evidenz
- Review-Aufwand und Zeit bis zur Freigabe
- Fehlerrate, Latenz und Kosten pro Agentenlauf
- Rate unerlaubter Tool- oder Schreibaufrufe (Ziel: null)

## Datenschutz und Lizenzen

Vor produktiver Nutzung müssen Datenkategorien, Aufbewahrung, Löschung,
Auftragsverarbeitung und zulässige Modellanbieter rechtlich geprüft werden.
ORKG- und Ressourcennutzungsbedingungen sowie Lizenzen müssen vor dem
Archivieren oder Weiterverarbeiten aktueller Daten verifiziert werden.

## Annahmen

- ORKG-Lesezugriffe stehen über mindestens einen stabilen, dokumentierten Weg
  zur Verfügung; die konkrete Auswahl ist in ADR-0002 offen/proposed.
- Fachliche Goldlabels können manuell erstellt und versioniert werden.
- Eine PostgreSQL-Instanz ist für Metadaten und Ergebnisse verfügbar.

## Offene Entscheidungen

1. Verbindliche Taxonomie und Relevanzkriterien für das beschriebene Interessenprofil.
2. ORKG-Zugriffsweg, Authentifizierung und zulässige Archivierung.
3. Orchestrierungsframework und Betriebsmodell.
4. LLM-Anbieter, Modelle und Datenresidenz.
5. Vektorsuche ja/nein und gewählter Speicher.
6. Datenschutzklassifikation und Aufbewahrungsfristen.
7. Verbindliche Zielwerte der Evaluationsmetriken.

## Menschliche Freigaben vor produktiver Entwicklung

Mindestens diese drei Grundlagen müssen bestätigt werden:

1. Produktspezifikation
2. Technologie- und Architekturentscheidung
3. Berechtigungs- und Sicherheitsmodell
