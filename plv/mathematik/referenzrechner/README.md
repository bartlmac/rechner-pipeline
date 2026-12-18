# Referenzrechner zur tariflichen Beitragszerlegung

Der Referenzrechner bildet die tarifliche Beitragszerlegung für
Kapitallebensversicherung und Berufsunfähigkeitsversicherung in einer
makrofreien Tabellenkalkulation ab. Er leitet sich wie der Rechenkern aus
Abschnitt 4.4 der Grundsatzdokumentation und aus Abschnitt 5.1 der
Tarifpläne ab. Die Tarifpläne liefern die Produktausgestaltung; die Generationentabelle und Ausscheidewahrscheinlichkeiten
sind als Daten enthalten. Kosten und Risiko entstehen aus den Tarifprofilen
und Übergängen, nicht als Rest einer Reserveveränderung.

Die eingefrorene Datei deckt 21 von 30 Abnahmefällen mit 127 verglichenen
Größen ab. Erhöhungsbausteine werden für Jahresintervalle einzeln mit ihrer
eigenen Dauer gerechnet und anschließend summiert. Erhöhung als Vorfall,
Herabsetzung, Teilkündigung und Rückkauf sind nicht abgebildet. Daher sind
neun Fälle nicht abgedeckt, einschließlich der davon betroffenen
Intervallzustände und einer Beitragsfreistellung nach solchen Vorgängen.
Die Abdeckung ist auf diese Fälle begrenzt und kein Nachweis für alle
zulässigen Eingaben. Eine Gegenprobe mit verfälschter Eingabe ist nicht
gefahren.

## Herstellung und Herkunft

Das Bauskript baue_referenzrechner.py schreibt die vier Arbeitsblätter,
die feste Generationentabelle, die Tafelwerte und die Formeltexte.
Python wertet die versicherungsmathematischen Formeln dabei nicht aus.
Benötigt werden Python, openpyxl und die Tafeldatei im XML-Format.
Der erste optionale Aufrufparameter bezeichnet die Ausgabedatei, der
zweite die Tafeldatei. Beispielsweise lautet der Aufruf:

```text
python -I baue_referenzrechner.py referenzrechner-beitragszerlegung.xlsx tafeln.xml
```

Nach dem Befüllen muss Excel oder LibreOffice die Formeln neu berechnen.
Die hier eingefrorenen Vergleichsergebnisse stammen aus einer
Neuberechnung mit LibreOffice vom 03.12.2026. Als Vergleichsgrenze gilt
je Größe das Maximum aus 0,000001 EUR und 0,000000001 relativ.
Die ursprüngliche Excel-Datei bleibt bytegleich erhalten; ein erneuter
Bau kann wegen Dateimetadaten andere Dateibytes erzeugen.

Die fachliche Herleitung verwendete die Grundsatzdokumentation mit
Abschnitt 4.4, die Tarifpläne für KLV und BU, die Bestandstarifparameter
und das Tafelwerk. Was Abschnitt 4.4 damals je Produkt festlegte, steht
heute in den Tarifplänen, Abschnitte 5.1 und 9. Die Korrekturschicht
wurde nicht hergeleitet.
Die Regeln für Herabsetzung, Teilkündigung und Vorgangsfolgen sind nicht
Bestandteil dieser Umsetzung. Es wurde kein Programmcode des Rechenkerns
zur Berechnung geladen.

Bei KLV umfasst der Jahresbeitrag die hochgerechneten Zahlbeiträge,
Stückkosten und Zahlweisenaufschläge. Die Reserve ist die gezillmerte
Deckungsrückstellung; der modifizierte Reservewert dient zur Bestimmung
der beitragsfreien Summe. Die Jahresanker unterscheiden die Reserve vor
und nach der Ablaufzahlung. Bei BU bleibt die Dauer der laufenden
Leistungsphase erhalten; nur der Tafelzugriff kappt die Select-Dauer.
Eine Ablaufzahlung darf nicht zusätzlich zum vollständigen Jahresanker
noch einmal als Vorfall addiert werden.

## Bedienung

Datei: `referenzrechner-beitragszerlegung.xlsx` (ohne Makros, alle Rechenwerte als Formeln).
Blaetter: Eingaben, Tafeln, Rechnung, Ausgabe. Nach dem Befuellen in Excel oder
LibreOffice neu berechnen lassen (LibreOffice headless: `--convert-to xlsx`).

## Eingaben (Blatt "Eingaben", Spalte B; Beschriftung A, Einheit C, Name D)

| Name | Zelle | Bedeutung | Einheit | Beispiel |
|---|---|---|---|---|
| e_Produkt | B4 | Produkt | Text `KLV` oder `BU` | KLV |
| e_Generation | B5 | Tarifgeneration, Schluessel der Generationentabelle (A62:A80) | Text | KLV-2012, TG2015-NR-einzel, BU-2017 |
| e_Geschlecht | B6 | Geschlecht; Tafelname wird um `_M`/`_F` ergaenzt, wenn es die Spalte gibt (sonst Unisex-Tafel) | `M`/`F` | M |
| e_Alter | B7 | Eintrittsalter x (ganzzahlig) | Jahre | 40 |
| e_Dauer_n | B8 | Versicherungsdauer n, 1..60 | Jahre | 25 |
| e_Dauer_t | B9 | Beitragszahlungsdauer t, 1..n (nur KLV; BU zahlt bis n) | Jahre | 20 |
| e_Summe | B10 | Versicherungssumme S (nur KLV) | EUR | 50000 |
| e_Rente | B11 | BU-Jahresrente R (nur BU) | EUR p. a. | 12000 |
| e_Zahlweise | B12 | Zahlweise zw (nur KLV) | 1, 2, 4, 12 | 12 |
| e_PEX_Jahr | B14 | Beitragsfreistellung am Jahrestag a0 (nur KLV, 0 < a0 < t), 0 = keine | Vertragsjahr | 8 |
| e_INV_Jahr | B15 | Invalidisierung am Jahrestag (nur BU, 1 <= a < n), 0 = keine | Vertragsjahr | 10 |
| e_REA_Jahr | B16 | Reaktivierung am Jahrestag (nur BU, INV < a < n), 0 = keine | Vertragsjahr | 14 |
| e_TP_von | B18 | Beginn der Teilperiode | volle Vertragsmonate | 30 |
| e_TP_bis | B19 | Ende der Teilperiode (<= 12 n) | volle Vertragsmonate | 54 |
| e_Endphase | B20 | `gewoehnlich` (Ende vor Ablaufzahlung) oder `nach_Ablauf` (mit Ablaufzahlung) | Text | gewoehnlich |
| e_Zins | B22 | Rechnungszins i | dezimal | 0.0125 |
| e_Tafel | B23 | Sterbetafel KLV (Kopf in Tafeln ohne `_M/_F`) | Name | DAV2008_T |
| e_alpha | B24 | Abschlusskostensatz (Zillmer) je EUR S und Beitragsjahr | dezimal | 0.025 |
| e_beta1 | B25 | Inkassokosten auf den Jahresbeitrag | dezimal | 0.025 |
| e_gamma1 | B26 | Verwaltungskosten beitragspflichtig, je EUR S p. a. | dezimal | 0.0008 |
| e_gamma2 | B27 | Verwaltungskosten nach Beitragsende, je EUR S p. a. | dezimal | 0.00125 |
| e_gamma3 | B28 | Verwaltungskosten beitragsfrei gestellt, je EUR S p. a. | dezimal | 0.0025 |
| e_kappa | B29 | Stueckkosten | EUR p. a. | 30 |
| e_ratzu | B30 | Ratenzuschlag zur gewaehlten Zahlweise | dezimal | 0.05 |
| e_zillmer | B31 | Zillmerdauer z (Amortisation in V_MRV) | Jahre | 5 |
| e_Tafel_aktiv | B32 | BU Aktivensterblichkeit | Name | DAV1997_TAA |
| e_Tafel_i | B33 | BU Invalidisierung | Name | DAV1997_I |
| e_Tafel_ri | B34 | BU Reaktivierung, Select (Spalten `<name>_<sex>|d0..d5`) | Name | DAV1997_RI |
| e_Tafel_ti | B35 | BU Invalidensterblichkeit, Select | Name | DAV1997_TI |
| e_Zuschlag | B36 | BU proportionaler Kostenzuschlag auf den Nettobeitrag | dezimal | 0.05 |

Die Tarifparameter B22:B36 sind mit Formeln aus der Generationentabelle (Eingaben!A61:S80)
vorbelegt. Fremde Parameter: die Zelle mit einer Zahl bzw. einem Tafelnamen ueberschreiben.
e_Generation muss trotzdem ein Name aus der Tabelle sein (Eingabepruefung). Eine neue Tafel
gehoert als Spalte ins Blatt Tafeln (Kopf Zeile 1, Alter 0..123 in Zeilen 2..125; Select-Tafeln
je Dauer eine Spalte `<name>|d<k>`, k = 0..5, nebeneinander); die Bereiche Tafel_Kopf/Tafel_Daten
sind dann zu erweitern.

## Ausgabe (Blatt "Ausgabe")

* B2 (`a_Status`): `OK` oder `Zerlegungsfehler: <Feld>` (erste verletzte Pruefung).
* B5:B13: Kennzahlen (KLV: Bxt, Pxt, BJB, BZB, P = zw*BZB, C_AK, beitragsfreie Summe; BU: Netto-/Bruttobeitrag p. a.); fuer das andere Produkt `-`.
* A16:H21: lokale Vorfaelle Zugang, Beitragsfreistellung, Invalidisierung, Reaktivierung, Ablaufabschnitt: wirksam, Jahrestag, V_vor, V_nach, H, C_AK, J = V_nach - V_vor + H + C_AK.
* B24:B30: Teilperiode [e_TP_von, e_TP_bis]: P, C, R_Ris, S, Z, H_v, H_n.
* A35:C42: Kontrollzeilen K1..K8 mit Abweichung (B) und `geschlossen`/`OFFEN` (C), Toleranz 1E-6 EUR; C43 `ja`, wenn Status OK und alle geschlossen.
* Periodentabelle: Kopf Zeile 46, Zeile 47 + a fuer Vertragsjahr a = 0..59 (Monate 12a bis 12a+12); ab a >= n leer.
  Spalten: A a, B Monat von, C Monat bis, D Alter, E Zustand (beitragspflichtig/ausfinanziert/beitragsfrei bzw. aktiv/bu), F Dauer d (BU exakt), G V0 (Reserve am Periodenanfang, nach den Vorfaellen), H P, I C, J R_Ris, K S (Sparanteil), L Z (Zinsanteil), M H_v, N H_n, O V1 vor Auszahlung, P V1 nach Auszahlung, Q J bei Tod am Periodenende, R J bei Wechsel aktiv/bu am Periodenende (nur BU), S Kontrolle K1.

Groessen in EUR, ungerundet (4.4: keine Rundung, negative Anteile zulaessig).

## Grenzen

Hoechstens 60 Perioden (n <= 60; Rechnung hat die Zeilen 21..81 fuer a = 0..60, a = 60 ist
Terminalzeile). Tafelalter bis 123 (x + n - 1 <= 123). BU zusaetzlich: Wegzugsumme <= 1
(DAV 1997 I fuehrt ab Alter 70 die Invalidisierung als 1). Im Blatt Rechnung stehen in den
Spalten des nicht gewaehlten Produkts Fehlerwerte (#N/A, leere Tafelnamen); das ist erwartet,
die Ausgabe liest nur den gewaehlten Pfad.


Weitere Grenzen aus der Herleitung: Flexible Ablaufphase, Rückkaufswert,
Stornoabzug und Korrekturschicht sind nicht enthalten. Es gibt höchstens
eine Beitragsfreistellung, eine Invalidisierung und eine Reaktivierung;
der Verlauf beginnt beim Zugang. Monatliche BU-Renten und Vorfälle außerhalb
des Jahrestagsgitters sind nicht unterstützt. Unterjährige Zahlweise wird
nur über den Zahlbeitrag einschließlich Ratenzuschlag erfasst. Die
Eingangsprüfung ist nicht vollständig: Sie prüft einzelne Parametertypen
nur teilweise und meldet KLV-Tafelerschöpfung nur bei Wahrscheinlichkeit
eins vor dem letzten Jahr. Die vorbelegten Ratenzuschläge der eigenen
KLV-Generationen sind null und überschreibbar; die vorbelegte Zillmerdauer
ist fünf Jahre. Daraus folgt keine weitergehende Genauigkeits- oder
Zulässigkeitszusage für Extremtarife.
