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

Die Schichtenkarte und `tests/test_landeplatz_cashflow.py` sichern zwei
Richtungen: Cashflow importiert und lädt keinen Code aus anderen Schichten;
kein fremder Code aus `src/`, `werkzeuge/` oder `system/` importiert oder
lädt Cashflow. Interne Importe bleiben erlaubt. Fremde Bibliotheken wie
pandas sind zulässig. Die Abhängigkeit von anderen Paketschichten entfällt,
sodass der Code später unverändert in ein eigenes Paket gehoben werden kann.

Die Summenprobe verlangt endliche numerische Beiträge. Nicht endliche
Werte werden mit einer Fehlermeldung abgewiesen. Dieselbe numerische
Spalte darf für Jahr und Beitrag angegeben werden.

Die Wachen behandeln bekannte kurze Schichtnamen ebenfalls als intern.
Ein Verzeichnispfad allein ist kein Laden von Code; explizite Dateilader
werden unabhängig von Dateiendung oder Verzeichnisform geprüft.
