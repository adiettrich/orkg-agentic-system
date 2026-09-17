# ADR-0006: Freigaben und Schreibrechte

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: Tool-Gateway, ORKG-Adapter, Review API,
  Audit, Deployment

## Kontext

Agentische Vorschläge können externe Daten beeinflussen und dürfen nicht ohne
Kontrolle in produktive ORKG-Systeme schreiben. Auch Migrationen,
Berechtigungsänderungen und Taxonomieänderungen sind potenziell irreversibel.

## Entscheidung

Alle ORKG-Adapter sind im Bootstrap read-only. Agenten erhalten nur die für
ihre Rolle erforderlichen Tools. Lokale Draft-/Audit-Schreibvorgänge können
versioniert erlaubt werden; externe Schreibvorgänge werden technisch getrennt,
standardmäßig deaktiviert und benötigen eine explizite, identifizierte
menschliche Freigabe. Freigaben müssen Eingabe, Diff, Ziel, Zeitpunkt,
Berechtigung und Ergebnis protokollieren.

Ein produktiver Write-Pfad darf erst nach Sicherheitsreview, Rollback-Plan,
Testumgebung und organisatorischer Freigabe aktiviert werden.

## Begründung

Read-only als Default minimiert Schadensradius. Ein expliziter Reviewpunkt
verhindert, dass ein Modelltext als Autorisierung missverstanden wird.
Auditdaten ermöglichen Untersuchung und Rechenschaft.

## Alternativen

- vollständig autonome Schreibagenten: verworfen
- alle Aktionen manuell: sicher, aber für lokale Analyse unnötig langsam
- Approval nur bei hohem Score: verworfen, da Score keine Berechtigung ersetzt

## Konsequenzen

- UI und Identitätsmodell für Reviews werden benötigt.
- Schreibaktionen brauchen Idempotenz, Diff-Vorschau und Rollback.
- Test- und Produktionscredentials müssen getrennt sein.
- Human-in-the-loop erhöht Durchlaufzeit, ist aber für kritische Aktionen
  verpflichtend.

## Offene Punkte

- Rollen-/Rechteverwaltung und Identitätsprovider
- Freigabegültigkeit, Vier-Augen-Prinzip und Delegation
- Rollbackmechanismus für ORKG-Änderungen
- genaue Liste freigabepflichtiger lokaler Aktionen
