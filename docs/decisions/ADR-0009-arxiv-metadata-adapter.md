# ADR-0009: Experimenteller arXiv-Metadatenadapter

- Status: Proposed, Review erforderlich
- Datum: 2026-12-27
- Betroffene Komponenten: `src/orkg_system/adapters/arxiv.py`, Rechercheverträge

## Kontext

ORKG-Suche allein deckt die frühe Literaturrecherche nicht ausreichend ab. Ein zweiter Lesepfad soll aktuelle Preprints anhand von Titel und Abstract unabhängig auffindbar machen. Globale Rate Limits, Quellenrechte und Identität dürfen dabei nicht implizit angenommen werden.

## Entscheidung

Ein eigenständig instanziierter Adapter ruft per GET ausschließlich `https://export.arxiv.org/api/query` ab und liefert höchstens 20 Ergebnisse der ersten Seite; eine einfache Phrase wird getrennt in `ti` und `abs` gesucht und die API sortiert nach Einreichungsdatum absteigend. Keine Volltextsuche, kein Workflow- oder Modellaufruf. Es werden arXiv-ID, eventuell vorhandene Version und DOI getrennt gehalten. Atom-Rohdaten bleiben flüchtig beim Aufrufer. Der Adapter serialisiert Anfragen pro Instanz und hält mindestens drei Sekunden Abstand ein; der Betreiber ist für die Einhaltung über alle Maschinen, Prozesse und Clients verantwortlich.

## Begründung und Alternativen

Eine kleine Suchseite minimiert Last und hält die Schnittstelle überprüfbar. Ein allgemeiner Query-Parser, Bulk-Harvesting, automatisches Deduplizieren und Volltextverarbeitung sind separate Folgearbeiten. Keine zusätzliche Bibliothek: `httpx` und die Python-XML-Standardbibliothek sind vorhanden; XML-DTD und Entities werden vor Parsing abgewiesen. Kein unkontrollierter Redirect oder API-Key.

## Konsequenzen und Risiken

Die Ergebnisse sind unvollständig, nur ein kleines Zeitfenster ist sichtbar. Kein verteilter Rate Limiter und kein Cache; Fehlantworten werden nicht archiviert. Strenge Atomvalidierung kann bei Upstream-Änderungen ganze Seiten zurückweisen. Einzelne Abstracts sind Metadaten unter CC0 laut [arXiv API terms](https://info.arxiv.org/help/api/tou.html), Volltexte haben eigene versionsabhängige [Lizenzen](https://info.arxiv.org/help/license/index.html). Das ist keine Freigabe für Volltextweitergabe, externe Modellverarbeitung oder Produktion. [API manual](https://info.arxiv.org/help/api/user-manual.html). Offene Fragen und Akzeptanzkriterien: [ORKG-014](../tickets/ORKG-014-arxiv-research.md).
