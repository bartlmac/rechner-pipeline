# Bereiche der PLV

Die Bereiche gehören zum Objekt Pfefferminzia Lebensversicherung AG (PLV),
dem erfundenen Unternehmen dieser Vorzeige. Ihre Sätze und Beschreibungen
haben je einen eigenen Ort. Bisher gibt es nur diese Ortsbeschreibung,
keine Sätze, Meldungsdateien oder Erzeuger.

| Bereich | Vorgesehener Ort für Sätze und Beschreibung | Grenze |
|---|---|---|
| Versicherungsbetrieb | `plv/bereiche/versicherungsbetrieb/` | Kostenbereich; vom Tagesbetrieb und seinem Laufzeitimage unter `plv/betrieb/` zu unterscheiden |
| Kapitalanlage | `plv/bereiche/kapitalanlage/` | Eigene Meldungen; keine Soll-Rechnung als Eingabe |
| Informationstechnik | `plv/bereiche/it/` | Eigene Meldungen; Sätze gehören zum Bereich |
| Finanzen | `plv/bereiche/finanzen/` | Bereichsmeldung ist von der Buchung unter `src/rechner_pipeline/finanzen/` getrennt |

Die eigene lesende Schicht `plv_soll/` liefert später Mengengerüst und
Soll-Rechnung. Die Dateiverträge liegen in `plv_finanzdaten/`, außerhalb
von `models/`; Buchung und Abschluss in `finanzen/`. Jetzt enthalten diese
drei Pakete nur dokumentierende Initialisierer. Finanzen erzeugt keine
Bereichskosten und liest keine Kostensätze. Bereichsparameter gehören
weder in den Rechenkern noch in Bestandsführung oder Buchung.

Fiktive Erzeuger der Bereichsmeldungen hängen an der PLV als Ganzem.
Ihr Code gehört zu den Simulationswerkzeugen auf Ebene 4 unter
`werkzeuge/`, nie in eine Unternehmenskomponente oder nach `plv/bereiche/`
oder `plv/cashflow/`. Jeder Erzeuger liefert Dateien, importiert keine Module aus
`rechner_pipeline` und keinen anderen Erzeuger und liest keine Soll-Rechnung. Die Bindung von Sätzen,
Mengengerüst und Meldungsständen sowie die Wachen der künftigen Erzeuger
entstehen mit deren Implementierung.

Die Entscheidung steht in
[ADR-033](../../docs/architektur/adr-033-cashflow-und-rechnungswesen.md).
