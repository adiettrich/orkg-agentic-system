# ORKG-018: Renovate für Dependency-Updates

- Status: Workflow und Konfiguration vorbereitet; Review, App-Einrichtung und Live-Test ausstehend.
- Ziel: Updates für direkte Python-Abhängigkeiten, GitHub Actions und
  Docker-Compose-Images als überprüfbare Pull Requests vorschlagen.
- Basis: `feature/renovate-dependencies` von `feature/orkg-004-readonly-research`.

## Plan und Akzeptanzkriterien

1. Renovate-Konfiguration im Repository anlegen; Python-Ranges nach Möglichkeit
   anheben, nicht ungeprüft die Versionsbeschränkungen entfernen.
2. Automerge deaktivieren; vorhandene CI- und Security-Prüfungen bleiben bestehen.
3. Eigenen GitHub-Actions-Runner, notwendige App-Installation und Einschränkungen dokumentieren.
4. JSON und Renovate-Konfiguration validieren, lokale Tests, Ruff und mypy ausführen.
5. Reviewbericht erstellen. Kein Push, Merge oder Installation ohne Freigabe.

## Einrichtung und Betrieb

1. Änderungen prüfen und auf den GitHub-Default-Branch `main` mergen. Erst dort
   stehen `schedule`, `workflow_dispatch` und die Repo-Konfiguration bereit.
2. Eine **eigene** GitHub App unter den GitHub Developer Settings erstellen;
   Webhook deaktivieren, auf `adiettrich/orkg-agentic-system` installieren, keine
   anderen Repositories freigeben. Die App kann im regulären Betrieb Branches,
   PRs und ein Dependency-Dashboard-Issue erstellen und Workflows ändern.
3. Nach [Renovate-Dokumentation](https://docs.renovatebot.com/modules/platform/github/#running-as-a-github-app)
   Repository-Rechte für den vollen Betrieb prüfen: Administration read,
   Checks read/write, Commit statuses read/write, Contents read/write,
   Dependabot alerts read, Issues read/write, Metadata read, Pull requests
   read/write und Workflows read/write. Merge queues read/write nur bei Einsatz
   einer Merge Queue; Organisationsrechte sind für dieses persönliche Repository
   nicht erforderlich. Diese Liste folgt der Empfehlung; tatsächliche Mindest-
   rechte für diese Konfiguration müssen im Test überprüft werden.
4. Unter Repository Settings → Secrets and variables → Actions die Variable
   `RENOVATE_APP_CLIENT_ID` mit der Client-ID und das Secret
   `RENOVATE_APP_PRIVATE_KEY` mit dem privaten PEM-Schlüssel anlegen. Schlüssel
   niemals committen oder in Chats einfügen; Verlust/Rotation beachten.
5. Workflow `Renovate` zunächst manuell auf `main` starten. Der manuelle Aufruf
   nutzt `dryRun=full` und soll keine Branches/PRs/Issues schreiben. Logs und
   erkannte Dependencies prüfen. Der geplante Lauf um 05:17 UTC darf PRs und
   ein Dashboard-Issue erzeugen; GitHub-Schedules können verzögert sein.
6. Ersten geplanten Lauf und CI auf den Update-PRs prüfen. Bei Problemen den
   Workflow unter Actions deaktivieren oder die App-Installation entfernen;
   bestehende PRs bleiben bis zur manuellen Bearbeitung erhalten.

Der Workflow nutzt ein kurzlebiges Installationstoken, das nach dem Job
widerrufen wird, kein PAT. Zugriffsberechtigungen erlauben grundsätzlich
Schreiboperationen im Repository; Branch-Protection und Review bleiben nötig.
Der Workflow führt keine Code-Änderungen direkt auf `main` aus. Renovate und
seine Action-Version sind gepinnt und werden von Renovate als `with:`-Inputs
bzw. GitHub-Actions-Referenzen überwacht; erfolgreiche Updates müssen überprüft
werden. GitHub Actions rechnet ggf. Runner-Minuten ab.

## Grenzen

Es existiert kein Lockfile: transitiv installierte Pakete sind nicht exakt fixiert,
und eine Versionsbereichsänderung belegt nicht, welche Version zur Laufzeit
installiert ist. Renovate kann in diesen Bereichen liegende neuere Releases bei
`rangeStrategy: bump` vorschlagen, verschiebt jedoch Versionsgrenzen nach seinen
PEP-440-Regeln; Änderungen sind zu prüfen. Docker-Tag-Pinning per Digest wird
vorgeschlagen, schützt aber erst nach Review und Merge. PostgreSQL-Major-Updates
erfordern einen separaten Migrations- und Backupplan. Renovate ersetzt keine
Schwachstellen-, Lizenz- oder Secret-Prüfung.
