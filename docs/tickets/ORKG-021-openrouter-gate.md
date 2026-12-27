# ORKG-021: OpenRouter-Anbindung und Budget-Gate vorbereiten

Status: Entwurf; kein Client, Secret oder echter LLM-Aufruf implementiert.

## Gewünschter Betrieb

Manuell gestartete, menschenprüfbare Recherche; OpenRouter-Modell `openai/gpt-6-luna`, höchstes für das konkrete Modell und den Anbieter unterstütztes Reasoning-Level, Budget **maximal 1 USD pro Lauf**. Kein Toolaufruf aus externen Paper-Inhalten oder Modellantworten. Übertragung von Paper-Inhalten bedarf einer gesonderten Datenschutz- und Rechteprüfung, insbesondere Volltext je Version. Endpunkt nicht aus lokalen Pi-Credentials oder -Konfiguration übernehmen: vor Inbetriebnahme öffentliche oder explizit bestätigte Gateway-Origin und Secret-Bereitstellung prüfen.

## Öffentliche Recherche am 2026-12-27

- [Modellkatalog](https://openrouter.ai/api/v1/models) nennt `openai/gpt-6-luna`, `supported_efforts` mit `max` und `structured_outputs`; [Endpunkte](https://openrouter.ai/api/v1/models/openai/gpt-6-luna/endpoints) listen mehrere Anbieter mit `reasoning`/`structured_outputs`. Das belegt **keine** Verfügbarkeit oder tatsächliche Wirkung über den konkret konfigurierten Pi-Endpunkt. Angaben sind zeitabhängig.
- [Reasoning-Dokumentation](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens.md): Reasoning-Tokens werden als Output berechnet; ein begrenztes Output-Budget kann zu leerer oder unvollständiger Antwort führen.
- [Structured Outputs](https://openrouter.ai/docs/guides/features/structured-outputs.md): Anbieterkompatibilität variiert; JSON- und Evidenzprüfung bleiben lokal notwendig.
- [Spend Controls](https://openrouter.ai/docs/guides/best-practices/spend-controls.md), [Shared Agent Keys](https://openrouter.ai/docs/guides/best-practices/capping-shared-agent-keys.md): Key- und Workspace-Budgets betreffen Schlüssel/Intervalle, nicht automatisch einen spezifischen Lauf. Native Web-Suche kann das Limit pro Request überschreiten; BYOK kann andere Abrechnung haben. Ein bloßes 1-USD-Key-Limit ist kein Nachweis einer harten 1-USD-Laufgrenze.

## Vor einem echten Lauf erforderlich

1. Anbieter, Datenweitergabe, Lizenz und Aufbewahrung pro Inhalt zulassen; keine Volltexte aus freiem Zugang automatisch als freigegeben ansehen.
2. Separaten Schlüssel sicher bereitstellen, ohne Schlüssel in Chat, Logs oder Repo; nicht aus Pi übernehmen.
3. Durchsetzbare Grenze für den gesamten Lauf, inkl. laufender und wiederholter Requests, Preisänderungen, Provider-Fallbacks, Reasoning, Fehlversuchen und BYOK nachweisen; bei unbekannten Kosten vor Aufruf abbrechen. Keine nativen Web-/Agent-Tools. Eine Preisschätzung oder bloß nachträgliche Kostenmeldung reicht nicht. Laut [Workspace-Budget-FAQ](https://openrouter.ai/docs/guides/features/workspaces/workspace-budgets.md#faq) können bereits gestartete Anfragen ein Budget überschreiten. Ein exklusiver Key allein beweist deshalb keine harte Laufgrenze. BYOK-Abrechnung kann vom erfassten OpenRouter-Wert abweichen; zunächst ausschließen. Vor einem Request wäre eine nachweisbare Obergrenze mit atomarer Reservierung pro Lauf erforderlich; nach unklarem Timeout darf die Reservierung nicht unbesehen freigegeben werden. Eine solche Garantie liegt noch nicht vor.
4. Tatsächlichen Endpoint, Modellversion, `max`, Structured Output und Kostenabrechnung mit synthetischen Testdaten verifizieren; dann erst echtes Material nach expliziter Freigabe.
5. Rate Limits, Timeout, Abbruch, Versionsmetadaten und menschlichen Review im Workflow implementieren und testen; unabhängiges Sicherheitsreview.

## Abgrenzung

ORKG-008 ergänzt ausschließlich eine Offline-Validierungsbasis. ORKG-014 ergänzt eine separate Quelle. Keines dieser Tickets implementiert den hier geplanten Netzwerkpfad oder eine automatische Paperbewertung. Regelbaseline und evaluierter Gold-Datensatz folgen separat in ORKG-017/007.
