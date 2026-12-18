# Objekt PLV

Die Pfefferminzia Lebensversicherung AG (PLV), ein erfundenes Unternehmen:
die übernehmende Gesellschaft. Ihre Laufzeit läuft ohne jede Migration; ein
Fall bringt einen übernommenen Bestand in ihre Ablage.

| Was | Wo |
|---|---|
| Rechenkern, Bestandsführung und Tagesbetrieb | `src/rechner_pipeline/kern`, `src/rechner_pipeline/bestand`, `src/rechner_pipeline/betrieb` |
| Grundsatzdokumentation (abgenommen, Teil des Kernstands) | [mathematik/](mathematik/README.md) |
| Tarifpläne (abgenommen, Teil des Tarifwerks) | [tarifplaene/](tarifplaene/README.md) |
| Referenzrechner zur tariflichen Beitragszerlegung (Dokumentation des Zielsystems wie die Tarifpläne, nicht Teil von Kernstand oder Tarifwerk) | [mathematik/referenzrechner/](mathematik/referenzrechner/README.md) |
| Parametrierung der Tarifgenerationen (abgenommen, Teil des Tarifwerks) | [configs/](configs/README.md) |
| Image, Compose und Dienst der Laufzeit | [betrieb/](betrieb/README.md) |
| Quellen des Auftritts, der Vorzeigeseite | [seite/](seite/) |
| Cashflow-Code (Probe), Spezifikation und Konfiguration | `src/rechner_pipeline/cashflow/`, [cashflow/](cashflow/README.md) |
| Soll-Export, Finanzdatenverträge, Buchung und Finanzabschluss (nur Gerüst) | `src/rechner_pipeline/plv_soll/`, `src/rechner_pipeline/plv_finanzdaten/`, `src/rechner_pipeline/finanzen/` |
| Bereichssätze und Beschreibungen (bisher nur Ortsbeschreibung) | [bereiche/](bereiche/README.md) |

Kernstand und Tarifwerk ändern sich nur mit einer neuen Abnahme (A-K2,
A-T1); auch ein Umzug ist eine Änderung
([ADR-028](../docs/architektur/adr-028-ordnung-nach-ebenen.md)).

Die Orte und Grenzen von Cashflow und Rechnungswesen stehen in
[ADR-033](../docs/architektur/adr-033-cashflow-und-rechnungswesen.md).
Fiktive Erzeuger gehören zur PLV als Ganzem und zu den Simulationswerkzeugen,
nicht zu einer Unternehmenskomponente.

Wie Bestand und Tagesbetrieb der PLV entstehen, beschreibt
[docs/simulation/](../docs/simulation/README.md); gebaut wird die Seite mit
den Werkzeugen unter [werkzeuge/](../werkzeuge/README.md).
