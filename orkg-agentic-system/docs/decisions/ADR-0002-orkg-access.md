# ADR-0002: ORKG-Zugriff

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: `src/orkg_system/adapters/orkg`, Workflows,
  Caching, Konfiguration

## Kontext

Die Anwendung benötigt ORKG-Ressourcen für Recherche und Kategorisierung.
Zugriffswege, Nutzungsbedingungen und Details der aktuellen API dürfen nicht
unbelegt angenommen werden. Produktive Schreibzugriffe sind außerhalb des
Bootstrap-Umfangs.

## Entscheidung

Der Zugriff wird hinter einem typisierten, zunächst read-only Adaptervertrag
gekapselt. Als vorläufige Integrationsstrategie wird eine Kombination bewertet:

- dokumentierte REST-Endpunkte für gezielte Ressourcen- und Suchabfragen,
- SPARQL nur für Anwendungsfälle, die relational/graphbasierte Abfragen
  tatsächlich benötigen,
- Dumps/RDF nur für ausdrücklich erlaubte Offline-Reproduktion oder Bulk-
  Evaluation.

Die konkrete Priorität und der zulässige Endpunkt bleiben offen, bis aktuelle
ORKG-Dokumentation, Authentifizierung, Rate Limits, Pagination, Fehlercodes,
Lizenzen und Nutzungsbedingungen geprüft wurden.

## Begründung

Ein Adapter verhindert, dass Fachlogik von Transportdetails abhängt. Eine
read-only Grenze reduziert das Risiko unbeabsichtigter Änderungen. Die
Kombination kann Online-Frische und reproduzierbare Offline-Evaluation
unterstützen, benötigt aber eine Lizenz- und Aktualitätsprüfung.

## Alternativen

- ausschließlich REST: einfacher, möglicherweise unzureichend für komplexe
  Graphabfragen
- ausschließlich SPARQL: flexibel, aber Betriebs- und Query-Komplexität
- ausschließlich RDF-Dump: reproduzierbar, aber nicht aktuell und potenziell
  groß

## Konsequenzen

- Adapter benötigen Timeouts, begrenzte Retries, Backoff, Rate Limits,
  Pagination und Fehlerübersetzung.
- Rohantworten müssen mit Quelle, Zeitpunkt, Request-Hash und Versionsmetadaten
  archiviert werden, sofern Lizenz und Datenschutz dies erlauben.
- Cache-Strategie und TTL müssen fachlich/operativ festgelegt werden.
- Authentifizierung darf nur aus Secret-Konfiguration erfolgen.
- Ein Write-Adapter wird nicht implementiert, bevor ADR-0006 freigegeben ist.

## Offene Punkte

- aktueller offizieller API-Endpunkt und API-Version
- Authentifizierung, Quoten, Rate Limits und Nutzungsbedingungen
- REST/SPARQL/Dump-Auswahl je Use Case
- Pagination- und Konsistenzgarantien
- zulässige Rohdatenarchivierung und Lizenzattribution
- Cache-Technologie und TTL
