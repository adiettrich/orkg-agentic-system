# ADR-0003: Agenten-Orchestrierung

- Status: Proposed
- Datum: 2025-02-14
- Verantwortlich: Projektteam — zu benennen
- Betroffene Komponenten: `agents`, `workflows`, Tool-Gateway,
  Observability, Review API

## Kontext

Relevanzbewertung, Extraktion und Klassifikation können voneinander abhängen,
teilweise parallel laufen und bei Unsicherheit menschliche Prüfung benötigen.
Eine unbeschränkte autonome Schleife wäre nicht akzeptabel.

## Entscheidung

Der Bootstrap definiert versionierte Workflow-Verträge, aber noch kein
konkretes Orchestrierungsframework. Vorläufig wird ein zentraler Supervisor
mit expliziten Workflow-Schritten, begrenzter Parallelität und einem
Human-in-the-loop-Eskalationspunkt angenommen. Jeder Lauf hat Zeit-, Kosten-,
Tool- und Iterationsbudgets sowie explizite Abbruchzustände.

Synchronous versus asynchronous execution, Queue und Framework werden nach
Prototypmessungen und Betriebsanforderungen entschieden.

## Begründung

Ein zentraler Supervisor erleichtert Autorisierung, Audit und Abbruch. Explizite
Schritte sind am Anfang nachvollziehbarer als freie Agentenkommunikation.
Parallelität kann später für unabhängige Lese-/Analyseaufgaben eingeführt
werden, ohne Freigabepunkte zu umgehen.

## Alternativen

- Workflow-Graph mit langlebigen asynchronen Tasks
- eventgetriebene Agenten über Queue
- vollständig synchroner Service-Aufruf
- freies Multi-Agenten-Debattieren ohne zentralen Supervisor — verworfen wegen
  schlechterer Kontrollierbarkeit

## Konsequenzen

- Retry- und Timeout-Policy werden Teil des Workflow-Vertrags.
- Jeder Tool-Aufruf muss vor Ausführung policy-geprüft und nachher auditiert
  werden.
- Menschliche Entscheidungen sind terminale oder fortsetzende Ereignisse und
  dürfen nicht vom Modell simuliert werden.
- Laufzustand und Idempotenz werden persistiert.

## Offene Punkte

- Framework und Task-/Queue-Technologie
- synchrone versus asynchrone Ausführung je Use Case
- Parallelitätsgrenzen und faire Ressourcenverteilung
- konkrete Budgets und Retry-Anzahl
- UI/Prozess für Human-in-the-loop
