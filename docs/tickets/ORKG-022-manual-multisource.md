# ORKG-022: Manueller quellenübergreifender Kandidatenlauf

Status: in Arbeit; bestehende Änderungen auf `feature/orkg-014-arxiv-research` sind noch nicht committed. Dieses Ticket wird wegen dieser Abhängigkeit zunächst auf demselben Branch bearbeitet; isolierter Review und Aufteilung vor Merge erforderlich.

## Ziel

Als Zwischenschritt zur gewünschten Recherche mit frei formulierter Forschungsfrage werden Kandidaten aus ORKG und arXiv nachvollziehbar gesammelt. Der Nutzer gibt eine natürliche Beschreibung und separat eine konkrete Suchphrase ein. **Keine automatische Übersetzung, semantische Interpretation oder LLM-Bewertung**. Die natürliche Beschreibung verbleibt lokal; nur die ausdrücklich eingegebene Phrase wird an beide Quellen gesendet. Die Suchqualität hängt stark von dieser Phrase und den Quelldaten ab. Mehrdeutige oder unsichere Dubletten werden nicht automatisch zusammengeführt.

## Plan und Akzeptanzkriterien

1. ORKG (Titelsuche) und arXiv (Titel-/Abstractsuche) sequenziell über vorhandene read-only Adapter abfragen: je Quelle höchstens eine Seite mit bis zu fünf Treffern, höchstens ein HTTP-Versuch je Quelle. Keine Redirects, Tokens, Modellaufrufe oder Volltextdownloads. Betreiber koordinieren die globale arXiv-Frequenz über alle Instanzen.
2. Quellenidentitäten, Abrufzeit, Anfrage, Pagination und Identifier getrennt und nachvollziehbar ausgeben. Keine automatische quellenübergreifende Zusammenführung oder Relevanzsortierung. ORKG-ID, DOI und arXiv-ID/Version nicht verwechseln.
3. Verfügbare Abstracts als untrusted Quelltext kennzeichnen. Kein vom Adapter gelieferter Abstract bedeutet `not_assessable`; bei vorhandenem Abstract `not_assessed`. Das belegt nicht, dass die Quelle keinen Abstract besitzt. Der arXiv-Adapter verwirft Seiten mit leerem Abstract. Keine erfundene Begründung, Evidenz oder Score. Keinen Titel als Nachweis für inhaltliche Relevanz ausgeben.
4. Versioniertes JSON optional als lokales Artefakt in einem bestehenden, dem Benutzer gehörenden Verzeichnis ohne Gruppen-/Andere-Schreibrecht; kein Überschreiben vorhandener Dateien und kein Hochladen. Der manuelle GitHub-Workflow bleibt unverändert. Bei Quellenfehlern keine Teilergebnisse ausgeben; bei Schreibfehlern kein erfolgreiches Artefakt behaupten und keine bestehende Datei beschädigen. Bei einem Abbruch während der atomaren Veröffentlichung ist der Dateistatus manuell zu prüfen. Hardlink-Unterstützung des lokalen Dateisystems erforderlich. Mode-Bits allein prüfen keine ACL-Einträge: Der Betreiber muss sicherstellen, dass ACLs und Zugriffsrechte am Zielverzeichnis und dessen Vorfahren keine unerwünschten Lese- oder Schreibzugriffe erlauben; gleicher UID wird vertraut. Der Pfad wird vor dem Öffnen aufgelöst: Wenn Dritte einen Vorfahren in diesem Zeitfenster austauschen können, kann die Ausgabe in einem anderen Verzeichnis landen. Bei Umbenennung nach Öffnen kann die Ausgabe im ursprünglich geöffneten Verzeichnis landen.
5. Fehler, Validierung, Netzwerkverbot, Limits, IDs und Ausgabe mit synthetischen Daten/MOCK testen; kein Live-Request in Tests.
6. ADR, Verträge, Bedienung und Reviewbericht aktualisieren; Grenzen ausdrücklich nennen. Keine neuen Abhängigkeiten.

## Spätere Arbeit

Frei formulierte Anfragen automatisch in geeignete Suchbegriffe umsetzen, LLM-Relevanzbewertung inklusive begründeter Scores und geprüfter Evidenz nach Einhaltung des OpenRouter-/Budget-Gates (ORKG-021), semantische und fachliche Evaluation, lizenzkonforme Volltextverarbeitung, ORKG-Beiträge, weitere Quellen und sichere Zuordnung. ORKG und arXiv geben bei einem Rate-Limit eine validierte `Retry-After`-Dauer aus, sofern vorhanden; bei unbekannter Frist nicht erneut starten, bis die Servervorgaben geklärt sind. Eine globale Koordination über Prozesse und Maschinen fehlt. JSON enthält ggf. Abstracts und Nutzereingaben: Schutzbedarf, Lizenz, Zugriff und Aufbewahrung vor Freigabe/Weitergabe prüfen. Ergebnisse nicht ungeprüft veröffentlichen.
