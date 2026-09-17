# Konfiguration

Die YAML-Dateien sind nicht automatisch produktive Deployments, sondern
reviewbare Ausgangspunkte. Secrets gehören nicht in diese Dateien.

- `development.yaml`: lokale Defaults
- `test.yaml`: deterministische Testumgebung
- `production.yaml`: absichtlich unvollständige Vorlage; vor Nutzung ist ein
  Sicherheits- und Betriebsreview erforderlich
