# ORKG-014: Experimenteller arXiv-Metadatenadapter

Status: in Arbeit; Review erforderlich. Separates Ticket, kein produktiver Betrieb.

## Manueller Smoke-Test

Nach Einhaltung der globalen arXiv-Rate-Limits im Projektverzeichnis ausführen:

```bash
.venv/bin/python -m orkg_system.workflows.arxiv_smoke
```

Das Skript sendet höchstens eine Anfrage für `knowledge graph`, gibt bis zu fünf
Titel und Links aus und speichert nichts. Es prüft keine Relevanz. Bei HTTP- oder
Adapterfehlern endet es mit Exit-Code 1, ohne Antwortdaten auszugeben. Der
Smoke-Test ist manuell, wird nicht in CI oder einem GitHub-Workflow ausgeführt
und hat selbst keinen globalen Rate-Limiter.

## Ziel und Plan

Einen explizit instanziierten read-only Adapter für eine einzelne arXiv-Suchseite mit Titel und Abstract implementieren. Getrennte arXiv-ID und Versionsinformation, DOI und Abrufzeit bewahren; leere Treffer sind keine Aussage über die Literatur. Keine Zusammenführung mit ORKG, keine Volltextabfrage, Archivierung, Modellaufrufe, E-Mail oder Integration in den vorhandenen GitHub-Workflow.

1. Aktuelle API-Dokumentation und Nutzungsbedingungen sichten.
2. Kleine Suchphrase auf Titel und Abstract begrenzen; Ergebnisse und HTTP-Anfragen begrenzen, Atom- und Fehlerantworten validieren.
3. Timeout, begrenzte Retries, Wartezeiten und die arXiv-Frequenz pro Client absichern; nur feste HTTPS-Origin, keine Redirects.
4. Mocktests, Vertragsdokumentation und Review; keine echten Paper-Daten in Tests speichern.

## Quellen und Bedingungen

- [arXiv API user manual](https://info.arxiv.org/help/api/user-manual.html): `ti`/`abs`, Atom, Suchseiten, `submittedDate`, HTTP-Fehler und Atom-Fehlereinträge. Die Suche ist keine Volltextsuche.
- [API terms](https://info.arxiv.org/help/api/tou.html): höchstens ein Request alle drei Sekunden und eine Verbindung gleichzeitig über **alle** kontrollierten Maschinen hinweg; Metadaten einschließlich Abstract unter CC0. Eine Suche pro Tag und Query cachen wird im Handbuch empfohlen.
- [Lizenz](https://info.arxiv.org/help/license/index.html): Volltextlizenzen sind versionsabhängig; freier Download erlaubt nicht automatisch Weitergabe. Prüfung je Paper/Version und Anbieter vor Übertragung erforderlich.

Der Adapter kann diese globale, maschinenübergreifende Grenze nicht selbst erzwingen. Kein Parallelbetrieb mehrerer Instanzen, Prozesse, Workflows oder Maschinen; auch bei sequenziellem Instanzwechsel und Neustart geht die Wartezeit verloren. Der Betreiber muss Abstand und Verbindungslimit global gewährleisten. Das ist keine Produktionsfreigabe oder rechtliche Gesamtprüfung.

## Akzeptanzkriterien

- HTTPS nur `export.arxiv.org`, read-only, keine Credentials/Redirects; pro Operation eine Seite mit höchstens 20 Einträgen.
- Einfache Phrasensuche separat über Titel und Abstract, keine frei eingebettete arXiv-Query-Syntax.
- Antwortgröße, Timeout, Retries, Backoff und Retry-After begrenzt; Rate-Limit pro Instanz mindestens drei Sekunden; HTTP- und Atom-Fehler nicht als Treffer.
- XML-DTDs/Entities abgelehnt; IDs, Versionsangaben und Pagination geprüft, kaputte Seiten nicht stillschweigend gefiltert.
- Mocktests inkl. Fehlerfällen; keine neue Abhängigkeit. Adapter wird nicht automatisch ausgeführt.
- Vertrag und Grenzen dokumentiert; unabhängiges Review vor Abschluss.

## Offene Punkte

Globale Koordination/Cache, echte API-Kompatibilität und Lizenzen einzelner Volltexte, Anbieter-Datenschutz, Duplikaterkennung sowie Nutzungsrechte für gespeicherte Ergebnisse und Modellweitergabe. Ein kleiner als angeforderter `itemsPerPage` wird akzeptiert, muss jedoch live noch auf seine Bedeutung überprüft werden. Äquivalente historische IDs mit unterschiedlichen Klassifikationspräfixen werden nicht kanonisiert und können als widersprüchlich abgelehnt werden. Der Adapter leistet keine Relevanzbewertung.
