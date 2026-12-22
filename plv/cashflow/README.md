# Cashflow-Modelle der PLV

Cashflow bezeichnet die zeitliche Folge von Zahlungen. Das Cashflow-System
gehört zur Pfefferminzia Lebensversicherung AG (PLV), dem erfundenen
Unternehmen dieser Vorzeige. Es steht neben Bestandsführung und Rechenkern.
Die Ortsentscheidung steht in [ADR-033](../../docs/architektur/adr-033-cashflow-und-rechnungswesen.md).

## Einordnung

Der Quellcode liegt in `src/rechner_pipeline/cashflow/`, als eigene Schicht
auf Ebene 3. Hier in `plv/cashflow/` bleiben Spezifikation und Konfiguration;
bisher enthält der Ort nur diese Beschreibung. Die Rechenwerke lesen
Bestand und Produktdokumentation als Daten. Den Rechenkern der
Bestandsführung verwenden sie nicht.

Simulationswerkzeuge gehören zur PLV als Ganzem, auf Ebene 4 unter
`werkzeuge/`. Sie liegen weder bei diesem Dokument noch im Cashflow-Code.
Ein Vertrag zwischen dem KI-System und Cashflow fehlt und wird später
eigens entschieden. Es gibt heute keinen Zugang über den Zielvertrag.

## Stand und Grenzen

`src/rechner_pipeline/cashflow/probe.py` summiert eine Beitragsspalte je
vorkommendem Jahr. Das ist eine Probe, ohne Zins und Sterblichkeit, noch
kein aktuarielles Rechenwerk. Die Spalten nennt der Aufrufer; das Format
des Bestandsabzugs ist noch nicht festgelegt. Die Eingabedatei bleibt
bytegleich. Die Probe belegt keine aktuarielle Aussage.

## Wachen

Die Schichtenkarte und die ursprünglichen Cashflow-/Rechnungswesenwachen
prüfen die Importgrenzen. Cashflow darf innerhalb des Pakets nur eigene
Module statisch importieren. Für externe Importe gilt die zentrale
[Erlaubnisliste](../../tests/schichtregeln.py) mit den fünf vorhandenen
Direktabhängigkeiten der Probe und einem Satz je Eintrag. Ein gesonderter
Symboleintrag erlaubt ausschließlich `from __future__ import annotations`
für später ausgewertete Typannotationen, keine weiteren Future-Importe.
Benannte Symbole
aus diesen Modulen sind erlaubt, beliebige Untermodule nicht pauschal.
Die internen lesenden Kanten der drei Rechnungswesenschichten kommen aus
der Schichtenkarte. Aliase erhalten keine weiteren Rechte; nicht
auflösbare relative Importe werden zurückgewiesen. Ein statischer Test
macht jede Erweiterung der Liste sichtbar. Die dort benannten
Ausführungsbuiltins bleiben per Name verboten, auch unter einem Alias.

Außerhalb der vier geschützten Schichten gelten die Zielauflösung für
lesbare Argumente der in ADR-033 benannten APIs und das Inventar bekannter
Mechanismen. Der Katalog erfasst auch Serialisierung, Unterprozesse und
Bytecode sowie verwandte bekannte native Lade- und Interpreter-APIs.
Sternimporte entsprechender Namensräume zählen konservativ einmal, ohne
deren Exporte auszuführen oder einzeln aufzulösen. Literale Positionssterne
und Schlüsselwortabbildungen werden vor der Zielprüfung normalisiert;
nicht statisch auswertbare
Sternargumente erkannter Lader werden ausdrücklich gemeldet.
`tests/ladeinventar.py` nennt je Datei die gemessene Anzahl und einen
Begründungssatz. Neue Dateien oder höhere Zahlen machen die ursprünglichen
Wachen rot, bis ein Mensch den Eintrag ergänzt. Keine automatische
Erneuerung; gleiche Zahlen beweisen keine gleiche Bedeutung.

Reine Daten- und Dokumentationspfade bleiben erlaubt: Nur die Übergabe an
einen erkannten Lader zählt als Ladeziel. Die vorsichtige Ausnahme für
belegte literale Path-Bestandteile umfasst literale Sternargumente;
ausführbare Unteraufrufe und uneindeutige oder veränderte Bindungen
übernehmen sie nicht. Einzelheiten und die unterstützten Ziel-APIs stehen
in ADR-033. Kommentare und Docstrings sind Prosa, ausgewählte nackte
Symbolstrings werden konservativ behandelt.

Die Wachen schützen vor versehentlicher Kopplung. Sie geben keine Garantie
gegen absichtliche Umgehung über Reflexion, Ladefunktionen erlaubter
Bibliotheken, berechnete Namen oder Datenfluss zwischen Dateien. Eine
allgemeine Datenfluss-, Scope- oder Ausführungsanalyse findet nicht statt.
Absichtliche Umgehung bleibt Aufgabe des Reviews. Der Code Owner entscheidet,
ob dieser Schutzumfang im gemeinsamen Paketbaum genügt.

Die Summenprobe verlangt endliche numerische Beiträge. Nicht endliche
Werte werden mit einer Fehlermeldung abgewiesen. Dieselbe numerische
Spalte darf für Jahr und Beitrag angegeben werden.
