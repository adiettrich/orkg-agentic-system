# ADR-0004: Persistenz

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: `repositories`, PostgreSQL, Rohdatenarchiv,
  Evaluation, Audit

## Kontext

Das System muss Ressourcen, unveränderliche Versionen, Agentenergebnisse,
Taxonomien, Reviews und Auditinformationen nachvollziehbar speichern. Es muss
zwischen externen Rohdaten und normalisierten/fachlich bearbeiteten Daten
unterscheiden.

## Entscheidung

PostgreSQL wird vorläufig für Metadaten, normalisierte Ressourcen,
Versionen, Bewertungen, Extraktionen, Klassifikationen, Taxonomien, Reviews,
Agentenläufe und Tool-Aufrufe vorgesehen. Rohdaten werden nicht automatisch in
der Datenbank dupliziert; ein versioniertes, zugriffskontrolliertes Archiv mit
Hash, Quelle und Aufbewahrungsregel wird bewertet.

Vektorsuche ist nicht Bestandteil des Bootstrap und bleibt offen. Wenn sie
benötigt wird, erfolgt eine separate Entscheidung zu pgvector oder einem
externen Index.

## Begründung

Relationale Constraints, Transaktionen und Auditabfragen passen zu den
identifizierten Entitäten. Die Trennung des Rohdatenarchivs erlaubt eine
separate Lizenz- und Retention-Entscheidung. Vektorsuche sollte nicht ohne
Messung und fachlichen Bedarf Infrastruktur hinzufügen.

## Alternativen

- Dokumentdatenbank für flexible Agentenpayloads
- Objektstore plus relationale Metadaten
- PostgreSQL mit pgvector
- externe Vektordatenbank

## Konsequenzen

- Migrationen und Backups werden benötigt.
- Unveränderliche Versionen und Hashes müssen technisch erzwungen werden.
- Aufbewahrung, Löschung, Verschlüsselung und Zugriff auf Rohdaten sind offen.
- Schemaänderungen benötigen Review, Testmigration und Rollback-Plan.

## Offene Punkte

- konkrete Tabellen und Indizes
- Rohdatenarchiv, Verschlüsselung und Lizenz
- Vektorsuche und Embedding-Lebenszyklus
- Aufbewahrung und Löschanforderungen
- Backup-/Restore-SLOs
