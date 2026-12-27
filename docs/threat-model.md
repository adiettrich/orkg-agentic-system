# Bedrohungsmodell

- Status: Draft

## Schutzgüter

- Integrität von ORKG- und lokalen Forschungsdaten
- Nachvollziehbarkeit von Evidenz, Agentenläufen und Freigaben
- Secrets, Tokens und personenbezogene Daten
- Verfügbarkeit und Kostenbudget externer Dienste
- Taxonomie- und Klassifikationsversionen

## Vertrauensgrenzen

1. Benutzer/API zu Anwendung
2. Anwendung zu ORKG
3. Anwendung zu LLM-Anbieter
4. Externe Ressourcentexte zu Agentenprompt
5. Anwendung zu Datenbank/Rohdatenarchiv
6. CI zu Paket- und Secret-Quellen

## Bedrohungen und Gegenmaßnahmen

| Bedrohung | Wirkung | Gegenmaßnahme | Status |
|---|---|---|---|
| Prompt Injection in Ressourcentext | unerlaubte Tool-Aufrufe/Datenabfluss | untrusted Markierung, Tool-Allowlist, Policy-Gateway, Human Review | offen |
| Gestohlene API-/LLM-Secrets | Kosten/Datenabfluss | Secret-Manager, Rotation, keine Logs, least privilege | offen |
| Falsche LLM-Aussage | fachliche Fehlklassifikation | Evidenzpflicht, Schema-Validierung, Gold-Datensatz, Review | teilweise |
| ORKG-Rate-Limit oder Ausfall | Verzögerung/Fehler | Timeout, Backoff, Cache, Circuit-Breaker | offen |
| Unkontrollierter ORKG-Schreibzugriff | irreversible Datenänderung | Read-only default, getrennte Credentials, Freigabe, Audit/Rollback | vorgesehen |
| Manipulierte Abhängigkeit | Codeausführung | Lockfile, Dependency Review, Scanning, minimale Abhängigkeiten | teilweise |
| Sensible Daten in Logs/Prompts | Datenschutzverletzung | Klassifikation, Redaction, Providerfreigabe, Retention | offen |
| Migration ohne Review | Datenverlust | Review-Gate, Backup, isolierter Test und Rollback | vorgesehen |

## Sicherheitsanforderungen

- Jede externe Eingabe wird validiert und kontextgetrennt.
- Berechtigungen werden außerhalb des LLM-Textes entschieden.
- Tool-Argumente sind schema-validiert und auditierbar; Secrets werden maskiert.
- Jede Aktion besitzt ein Budget für Zeit, Kosten und Iterationen.
- Schreibaktionen brauchen eine explizite Freigabe und eine nachvollziehbare
  Identität.

## Offene Fragen

- Welche Daten dürfen an welches Modell gesendet werden?
- Welche Identitäts- und Rollenverwaltung wird verwendet?
- Welche regulatorischen Anforderungen und Löschfristen gelten?
- Wie wird eine Freigabe kryptografisch oder technisch gebunden?
