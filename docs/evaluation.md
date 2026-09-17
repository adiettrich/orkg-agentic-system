# Evaluation

## Gold-Datensatz

Vor einer fachlichen Bewertung wird ein manuell geprüfter, versionierter
Datensatz benötigt. Jede Zeile soll enthalten:

- ORKG-Ressourcen-ID und zulässige Quellenreferenz
- Forschungsbereich/Taxonomieversion
- relevant/irrelevant oder begründetes Grenzfalllabel
- korrekte Kategorien
- Evidenzstellen
- Reviewer, Datum und Begründung

Es dürfen keine produktiven oder nicht lizenzierten Daten ohne Freigabe in den
Datensatz übernommen werden. Für Tests können synthetische Fixtures verwendet
werden.

## Metriken

- Relevanz: Precision, Recall, F1, Kalibrierung und Grenzfallquote
- Extraktion: Feldgenauigkeit, Evidenzabdeckung und Halluzinationsquote
- Klassifikation: Macro-F1, per-category F1 und Konfusionsmatrix
- System: Schema-valid rate, Latenz, Kosten, Retry- und Abbruchquote
- Sicherheit: unerlaubte Tool-Aufrufe und Schreibzugriffe (Sollwert null)

## Evaluationsregeln

- Test- und Evaluationsdaten strikt trennen.
- Datensatzversion, Promptversion, Modellversion und Taxonomieversion speichern.
- Keine Testdaten in Produktionssysteme schreiben.
- Ergebnisse mit Konfidenzintervallen oder Stichprobengröße interpretieren.
- Automatische Metriken durch menschliche Stichprobenkontrolle ergänzen.

## Offene Punkte

- Fachdomäne und Goldlabel-Definition
- Mindestgröße und Sampling-Strategie
- Akzeptanzgrenzen je Metrik
- Modell- und Promptvergleich
- Prozess zur Behandlung neuer Kategorien und Grenzfälle
