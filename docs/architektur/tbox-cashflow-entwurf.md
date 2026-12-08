# T-Box für Cashflow-Modelle: erster Entwurf

**Status:** Vorschlag zur fachlichen Besprechung, Stand 08.12.2026.
Begriffe, Feldnamen und Regeln sind ein Schemaentwurf. Sie sind weder eine
befüllte A-Box noch die Spezifikation eines bestimmten Unternehmens.

Grundlage ist die fachliche Modellbeschreibung „Aktuarielles
Projektionsmodell“, Stand 08.12.2026, mit ihren Abschnitten Eingabe,
Modell, Ausgabe und Verwendungszwecke. Sie ist ein Anriss: Die folgenden
Tabellen unterscheiden ausdrücklich genannte Größen von ergänzend
vorgeschlagenen Merkmalen. Eine offene Bedeutung bleibt offen; sie wird
nicht durch die Konvention der vorhandenen Bestandsführung ersetzt.

## 1 Ziel und Ergebnisgrößen

Das Modell projiziert einen aufbereiteten Modellbestand deterministisch
in Monatsschritten. Es liefert Bestandsentwicklung, Cashflows,
HGB-Bilanz- und GuV-Größen sowie eine Gewinnzerlegung über die
Projektionsdauer. Berichte fassen diese Ergebnisse nach Berichtsjahren
und den bei der Bestandsaufbereitung definierten Teilbeständen zusammen
(Modellbeschreibung, Ausgabe).

Der Katalog beginnt beim Ergebnis, damit daraus der Bedarf an Eingaben
und Modellteilen folgt. Die Kennungen sind Vorschläge in der Schreibweise
der vorhandenen [T-Box](../../src/rechner_pipeline/ontologie/tbox.py).
„Stichtag“ und „Periode“ sind verschiedene Größenarten. Geldbeträge
brauchen eine belegte Währung, Richtung und Abgrenzung.

| Kennung | Fachliche Größe aus der Beschreibung | Sicht und Einheit | Zeitlicher Ausweis |
|---|---|---|---|
| `anzahl_vertraege` | Anzahl Verträge | Bestand, erwartete Vertragsanzahl | Stichtagsbestand; Berichtsstichtag noch festzulegen |
| `anzahl_tote` | Anzahl Tote | Bestandsbewegung, erwartete Anzahl Todesfälle | Ereignisse der Periode; Summe im Berichtsjahr |
| `anzahl_storno` | Anzahl Storno | Bestandsbewegung, erwartete Anzahl Stornofälle | Ereignisse der Periode; Summe im Berichtsjahr |
| `anzahl_ablaeufe` | Anzahl Abläufe | Bestandsbewegung, erwartete Anzahl Abläufe | Ereignisse der Periode; Summe im Berichtsjahr |
| `anzahl_invalide` | Anzahl Invalide, nur BU | Bestand oder Bestandsbewegung, erwartete Anzahl | Offen: Bestand im Leistungsbezug oder neue Invalidisierungen; keine Summenregel vor dieser Klärung |
| `gebuchte_praemien` | Gebuchte Prämien | Cashflow laut Beschreibung, Geld | Monatliche Periodenwerte; Jahressumme; Verhältnis von Buchung und Zahlung offen |
| `leistungen_cashflow` | Leistungen | Cashflow, Geld | Monatliche Zahlungsbeträge; Jahressumme, nach Leistungsart |
| `kosten_cashflow` | Kosten | Cashflow, Geld | Monatliche Zahlungsbeträge; Jahressumme, nach Kostenart |
| `deckungsrueckstellung` | Deckungsrückstellung | HGB-Bilanz, Geld | Wert zum Bilanzstichtag |
| `aktivierte_abschlusskosten` | Aktivierte Abschlusskosten | HGB-Bilanz laut Beschreibung, Geld | Wert zum Bilanzstichtag; genaue Postenabgrenzung offen |
| `rfb_entnahmen` | RfB-Entnahmen | Unter Bilanzgrößen genannt; Bewegung, Geld | Zu klären: Periodenentnahme oder gemeinter Bilanzbestand; keine stille Umdeutung |
| `rfb_gebunden_laufend` | Gebundene RfB für laufende Überschüsse | HGB-Bilanz, Geld | Wert zum Bilanzstichtag |
| `rfb_gebunden_schluss` | Gebundene RfB für Schlussüberschüsse | HGB-Bilanz, Geld | Wert zum Bilanzstichtag; Verhältnis zum Schlussüberschussanteilsfonds offen |
| `schlussueberschussanteilsfonds` | Schlussüberschussanteilsfonds | HGB-Bilanz, Geld | Wert zum Bilanzstichtag; Überschneidung mit anderen RfB-Teilen zu klären |
| `verdiente_praemien` | Verdiente Prämien | HGB-GuV, Geld | Monatliche Periodenwerte; Jahressumme |
| `leistungen_guv` | Leistungen | HGB-GuV, Geld | Monatliche Periodenwerte; Jahressumme; Überleitung aus Zahlungen erforderlich |
| `kosten_guv` | Kosten | HGB-GuV, Geld | Monatliche Periodenwerte; Jahressumme; Überleitung aus Zahlungen erforderlich |
| `gewinnzerlegung_hgb` | Gewinnzerlegung HGB | HGB-Ergebnis, Geld je Ergebnisquelle | Periodenwerte; Jahressumme; Quellen und Zielsumme offen |

Die Beschreibung nennt die Verwendungszwecke Input für Bewertungsmodelle,
Planungsrechnungen und Asset-Liability-Management. Das sind Zwecke der
Ergebnisse, keine Festlegung zusätzlicher Rechenmethoden. Der Abschnitt
„Typische Berichte“ der Beschreibung enthält noch keinen Bericht.
`Berichtsanforderung` muss deshalb Größen, Gliederungen, Berichtsjahr,
Bilanzstichtag und Horizont ausdrücklich benennen; es gibt keinen
vorgegebenen Standardbericht und keinen vorgegebenen Projektionshorizont.

## 2 Begriffe und Beziehungen

| Begriff | Definition und Beziehung | Art |
|---|---|---|
| `CashflowABox` | Aussagen eines Modells zur hier entworfenen T-Box; verweist auf Quellen, Tarifgenerationen, Eingangsvorschriften, Annahmensätze, Modellteile und Ergebnisspezifikation. | Wurzelklasse, vorgeschlagen |
| `Quelle` | Fachliche Unterlage mit Datei, Prüfsumme und Quellenart. Aussagen tragen zusätzlich eine Fundstelle. | Klasse, vorhandenes Muster |
| `Aussage` | Wert mit Zustand und Provenienz; auch `nicht_belegt`, `mehrdeutig` und `widerspruechlich` sind ausdrückliche Zustände. | Klasse, vorhandenes Muster |
| `Tarifgeneration` | Fachlicher Stand eines Tarifs mit seinen Rechnungsgrundlagen und Geltungsbereichen; die Modellbeschreibung nennt bisher nur Produkt und Tarif. | Klasse, ergänzender Vorschlag |
| `Modellpunkt` | Rechnende Einheit eines aufbereiteten Bestands; trägt Merkmale und eine Startanzahl. Er kann einen Einzelvertrag oder eine Verdichtung repräsentieren. | Feldvokabular für Laufzeitdaten |
| `Modellbestand` | Menge der Modellpunkte zu einem Stichtag mit Herkunft und Bezug zur Bestandsaufbereitung. | Laufzeitdaten |
| `Abzugsvertrag` | Belegter Feldbedarf, Selektion, Kodierung und Plausibilitätsregeln des Eingangs aus der Bestandsführung. | Klasse, ergänzender Vorschlag |
| `Verdichtungsvorschrift` | Verfahren und Merkmalsbehandlung der Bestandsaufbereitung einschließlich Gewichtung und Abstimmung. | Klasse, ergänzender Vorschlag |
| `Teilbestand` | Definierte Auswertungsmenge; ihre Mitgliedschaft entsteht bei der Modellpunktbildung und bleibt für die Ergebnisaggregation nachvollziehbar. | Klasse, in der Beschreibung gefordert |
| `Rechnungsgrundlagensatz` | Tarifparameter und Grundlagen erster Ordnung für einen belegten Geltungsbereich und Bewertungszweck. | Klasse |
| `Annahmensatz` | Annahmen zweiter Ordnung mit Geltungsbereich, Fassung, Gültigkeit und Herkunft. | Klasse |
| `Modellannahme` | Annahmeart mit Differenzierungsmerkmalen, Form, Bezugsgröße und belegten Werten oder Verweisen auf Tafeln. | Klasse |
| `Projektionsvorschrift` | Monatsraster, Horizont, Zeitkonventionen, Übergänge und Abhängigkeiten der Modellteile. | Klasse |
| `Modellteil` | Abgegrenzte Berechnung erster oder zweiter Ordnung mit benannten Ein- und Ausgabegrößen. | Klasse |
| `Bestandsuebergang` | Veränderung einer Zustandsbesetzung mit Anlass, Ausgangs- und Zielzustand, Annahmenbezug und Reihenfolge. | Klasse, ergänzender Vorschlag |
| `Ergebnisgroesse` | Kennung aus Abschnitt 1 mit Größenart, Einheit, Rechenebene, Herkunft im Modell und Aggregationsregel. | Klasse |
| `Ergebnisspezifikation` | Auswahl und fachliche Definition der geforderten Größen, Berichte, Aggregationen und Vergleiche. | Klasse |
| `Laufkonfiguration` | Stichtag und Bindung der für einen Lauf verwendeten Bestands-, Parameter-, Annahmen- und Modellfassungen. | Laufzeitvertrag, ergänzender Vorschlag |

Die A-Box enthält Vorschriften und belegte fachliche Aussagen. Konkrete
Modellpunkte, Monatsergebnisse und Laufnachweise sind Laufzeitdaten; eine
T-Box enthält deren Begriffe und Feldbedarf, keine konkreten Bestände oder
Ergebnisse. Welche Felder das neue Modell liest, muss sich aus diesen
Vorschriften ergeben und im Abzugsvertrag wiederfinden.

## 3 Eingabe: Modellpunkte

Die Beschreibung nennt typische Datenfelder, keinen abgeschlossenen
Pflichtfeldvertrag. Die folgende Zuordnung übernimmt jedes genannte Feld.
Vorhandene Bezeichner sind Orientierung für ein später zu belegendes
Mapping, keine Zusage, dass eine Tabelle bereits alles liefert.

| Feld der Modellbeschreibung | Vorgeschlagene Kennung | Bedeutung oder noch benötigte Abgrenzung |
|---|---|---|
| Produkt | `produkt` | Produktkennung; Produktfamilie und konkrete Produktausprägung unterscheiden. |
| Tarif | `tarif` | Tarifkennung; Beziehung zur `tarif_generation` und zu Merkmalen der Parametrierungszelle belegen. |
| Versicherungssumme | `sum_insured` | Leistungsgröße je repräsentiertem Vertrag oder Summe des Modellpunkts: Bezugsart belegen. Für BU ist die Jahresrente gesondert erforderlich. |
| Vertragsstatus | `status_code` | Zustand zum Startstichtag; Kodierung und Umfang je Produkt belegen. |
| Anzahl Start | `anzahl_start` | Gewicht beziehungsweise Startbesetzung des Modellpunkts; endlich und nicht negativ, erwartete Anzahlen dürfen gebrochen sein. |
| Eintrittsalter | `entry_age` | Alter bei Versicherungsbeginn; Altersberechnung und Rundung belegen. |
| Geschlecht | `sex` | Biometrisches Merkmal; Kodierung und Verwendung in Kalkulation beziehungsweise Reservierung belegen. |
| Versicherungsbeginnjahr | `versicherungsbeginnjahr` | Kalenderjahr des Versicherungsbeginns, gemeinsam mit Beginnmonat. |
| Versicherungsbeginnmonat | `versicherungsbeginnmonat` | Monat 1 bis 12; Bezug zu `insurance_start`, Tag und Monatslage offen. |
| Versicherungsdauer | `duration` | Vereinbarte Gesamtdauer; Einheit und Ende der Laufzeit belegen. |
| Beitragszahlungsdauer | `premium_duration` | Dauer der Beitragspflicht; Einheit und Ende belegen. |
| Beitragszahlweise | `zahlweise` | Beitragsfälligkeiten; Kodierung, Fälligkeitsmonate und Zahlungszeitpunkt belegen. |
| Zahlbeitrag | `zahlbeitrag` | Betrag je Fälligkeit oder Jahresbetrag; Abgrenzung zu Tarifbeitrag, Überschussverrechnung und tatsächlich gezahltem Betrag offen. |
| Stornogruppe | `stornogruppe` | Schlüssel zum Geltungsbereich der Stornoannahme; Gruppen müssen im Annahmensatz aufgelöst sein. |
| Sterblichkeitsgruppe | `sterblichkeitsgruppe` | Schlüssel zum Geltungsbereich der Sterblichkeitsannahme; nicht mit dem Tafelnamen erster Ordnung gleichsetzen. |
| Jahresnettobeitrag | `jahresnettobeitrag` | Nettobeitrag je Jahr; Umfang, Bezugsart und Verwendung im Modell erster Ordnung belegen. |

Zusätzlich vorgeschlagen sind `modellpunkt_id`, Bestandsstichtag,
`tarif_generation`, Herkunft, Teilbestandszuordnung, Währung und die
Bezugsart der Geld- und Leistungsgrößen. Bei BU können Startbesetzung im
Leistungsbezug und Verweildauer benötigt werden. Weitere Felder entstehen
aus dem nachgewiesenen Bedarf der Tafeln und Modellteile, nicht durch
stilles Auffüllen eines Standarddatensatzes.

Die Startanzahl ist das Gewicht der bereits aufbereiteten Einheit. Eine
separate zweite Gewichtung wird nicht unterstellt. Der Einzelvertrag
ist der Sonderfall mit Gewicht eins. Geldgrößen müssen kennzeichnen,
ob sie je repräsentiertem Vertrag oder bereits für den ganzen Modellpunkt
gelten; nur im ersten Fall werden sie mit der Besetzung gewichtet.

Für jede Teilbestandsgliederung ist zu belegen, ob sie den Modellbestand
überschneidungsfrei und vollständig zerlegt. Alternative Berichtssichten
dürfen denselben Modellpunkt enthalten; sie dürfen dadurch keine zweite
Zählung im Gesamtbestand erzeugen. Bei echten Aufteilungen braucht es
belegte Anteile und eine Erhaltung der Startanzahl und Bezugsgrößen.

## 4 Eingabe: Grundlagen und Annahmen

### 4.1 Erste Ordnung

Die Beschreibung nennt Sterbetafeln und Kostenparameter. Die T-Box führt
dafür `Rechnungsgrundlagensatz`, zugeordnet zu Tarifgeneration,
Merkmalskombination und Verwendungszweck. Ein Tafelnachweis enthält
Identität, Fassung, Aufbau, erforderliche Merkmale und die Bindung der
Wertedatei. Ein Kostenparameter enthält Kostenart, Bezugsgröße, Einheit,
Anwendungszeitpunkt und eine `Aussage` zum Satz oder Betrag.

Ergänzend müssen Rechnungszins, Beitrags- und Leistungsregeln,
Rückkaufswert, beitragsfreie Leistung sowie die Bewertungsgrundlagen der
Reserve erhoben werden. Die vorhandene T-Box nennt dafür unter anderem
`zins`, `tafel`, `alpha`, `beta1`, `gamma1` bis `gamma3`, `policy_fee`
und Stornoabzugsparameter. Das ist ein Bedarfshinweis, keine Übernahme
dieser Parametrierung für sämtliche Cashflow-Produkte.

Die Beschreibung legt weder die Zinsen noch die Leistungs- und
Reservierungsverfahren fest. Insbesondere bleiben Abweichungen zwischen
Beitragskalkulation und Reservierung ausdrücklich zu erheben; auch die
Feststellung, dass keine Abweichung besteht, braucht einen Beleg.

### 4.2 Zweite Ordnung

Genannt sind Sterbetafeln, Stornoannahmen und Kostenannahmen. Ein
`Annahmensatz` bündelt sie mit Zweck, Gültigkeitsbeginn, Fassung und
Herkunft. Eine `Modellannahme` verweist auf eine Art und ihren
Geltungsbereich, insbesondere Storno- oder Sterblichkeitsgruppe, Produkt,
Tarifgeneration und Status. Differenzierungen können Alter, Geschlecht,
abgelaufene Dauer und Verweildauer sein; benötigte Merkmale folgen aus
der belegten Annahmeform.

Vorgeschlagene Formen sind eigene Tafel, Anteil einer Bezugstafel, Rate,
Betrag und Satz. Eine Rate braucht Zeitbasis und Umrechnungsvorschrift,
ein Kostenbetrag oder -satz seine Bezugsgröße und Fälligkeit. Grenzwerte
wie null und eins sind bei Wahrscheinlichkeiten ausdrücklich darstellbar;
fehlende Werte sind keine Nullannahmen. Die Beschreibung legt weder
Umrechnungen noch Kosteninflation oder weitere Annahmearten fest.

BU ist durch die Ausgabe „Anzahl Invalide“ fachlich angesprochen.
Invalidisierung, Reaktivierung sowie Aktiven- und Invalidensterblichkeit
sind deshalb gesonderter Erhebungsbedarf. Eine reine Sterbetafel
beschreibt die BU-Übergänge nicht vollständig. Ob BU schon im ersten
rechnenden Umfang liegt, bleibt offen.

### 4.3 Trennung der Ordnungen und weiterer Eingaben

Erste Ordnung bestimmt im vorgeschlagenen Zuschnitt die tariflichen
Beiträge, Leistungsbeträge und Bewertungswerte. Zweite Ordnung bestimmt
die erwartete Bestandsbewegung und tatsächliche Kosten. Das bewertete
Gesamtergebnis kann damit von beiden abhängen. Die Trennung verbietet
keine solche Abhängigkeit; sie verhindert, dass eine Erwartungsannahme
unbemerkt einen Tarifparameter ersetzt.

„Zweite Ordnung“ bezeichnet hier die Annahmen der Cashflow-Projektion.
Eine Gleichsetzung mit gleich oder anders benannten Annahmen der
Bestandssimulation wird nicht unterstellt.

Für RfB, Überschüsse, vollständige HGB-Ergebnisse oder eine gekoppelte
Aktivseite können weitere Eingaben erforderlich sein: Startkonten,
Deklarationen, Steuerungswerte, Kapitalanlagebestand und
Kapitalmarktdaten. Der Anriss nennt sie nicht. Die T-Box hält solche
Bedarfe als offene Erweiterung fest; sie setzt weder eine vollständige
Aktivseite noch ein bestimmtes Steuerungsverfahren voraus.

## 5 Modellteile und Abhängigkeiten

| Modellteil | Eingaben | Fachliche Aufgabe | Ausgaben und Grenze |
|---|---|---|---|
| Erste Ordnung | Modellpunktmerkmale, Tarifparameter, Rechnungsgrundlagen und Bewertungszeitpunkt | Tarifliche Fortschreibung und Berechnung bei Geschäftsvorfällen | Prämien, Leistungen bei Geschäftsvorfällen, Bewertungsgrößen als Grundlage der HGB-Bilanz; Umfang kollektiv berechneter Posten offen |
| Zweite Ordnung: Bestandsentwicklung | Startbesetzung, Vertragsstatus, Übergangsregeln und Annahmensatz | Erwartete Besetzungen und Ereignisanzahlen auf dem Monatsraster | Bestandsentwicklung; Ursachen und Zustandswechsel getrennt ausweisen |
| Zweite Ordnung: Cashflows | Besetzungen und Übergänge, Beträge erster Ordnung, Kostenannahmen und Fälligkeiten | Gewichtung von Zustands- und Übergangszahlungen sowie Kostenprojektion | Prämien, Leistungen und Kosten; Gewichtung genau einmal |
| Zweite Ordnung: HGB-Ausweis und Gewinnzerlegung | Bewertungsgrößen erster Ordnung, Bestandsentwicklung, Cashflows und gegebenenfalls weitere Eingaben aus Abschnitt 4.3 | Abgrenzung von Zahlungen und GuV, Fortschreibung der Bilanzposten und Zerlegung des Ergebnisses | HGB-GuV, Bilanzgrößen und Gewinnzerlegung; vollständige Überleitungen noch zu spezifizieren |

Das sind fachliche Modellteile eines Cashflow-Modells, keine Festlegung
auf zwei Softwarepakete innerhalb dieses Modells. Die Aussage der
Beschreibung, das Modell erster Ordnung entspreche strukturell im
Wesentlichen dem Rechenkern der Bestandsführung, liefert einen Ansatz
für dieselben Fachbegriffe und Vergleichsgrößen. Sie belegt keine
Identität aller Methoden, Zeitkonventionen oder Datenbedarfe.

Nach dem [Nachtrag zu ADR-007](adr-007-parallele-migrationen-ein-kern.md)
haben Cashflow-Modelle eigene Rechenwerke ohne Import des Bestandskerns.
ADR-033 in PR #89 hält an dieser Grenze fest. Deshalb enthält die
T-Box eine fachliche Beschreibung der ersten Ordnung, keine Bindung
an die Implementierung des Bestandskerns. Ein Vergleich gegen dessen
gelieferte Werte braucht gleiche Eingaben, Bewertungszeitpunkte und
Konventionen; Referenzdaten bleiben von Spezifikationsquellen getrennt.

Noch zu belegen sind Reihenfolge konkurrierender Übergänge,
unterjährige Umrechnung, Lage von Beiträgen und Leistungen im Monat,
Bewertung zwischen Vertragsjahrestagen, Behandlung terminaler Zustände
und Restbestand am Projektionsende. Das Monatsraster allein beantwortet
keine dieser Fragen.

## 6 Aggregation

### 6.1 Zeit

Für eine Stromgröße ist der Jahreswert die Summe der monatlichen
Periodenbeträge, die zum belegten Berichtsjahr gehören. Für eine
Bilanzgröße ist er der Wert zum belegten Bilanzstichtag. Anfangs- und
Endbesetzungen werden getrennt von Ereignisanzahlen geführt.
Stichtagswerte werden nicht über Monate summiert.

`Aggregationsregel` nennt Ergebnisgröße, Größenart, Zeitbezug und
Verfahren. Die vorgeschlagenen Verfahren sind `summe` für Stromgrößen
und `stichtagswert` für Bestandsgrößen. Ein unklarer Typ, wie bei
`anzahl_invalide` und `rfb_entnahmen`, blockiert die endgültige Regel.
Beginn und Ende des Berichtsjahres sowie Rumpfjahre sind zu belegen;
ein Kalenderjahr wird nicht still unterstellt.

Gebuchte Prämien werden nicht mit verdienten Prämien gleichgesetzt.
Leistungs- und Kostenzahlungen werden nicht ohne Überleitung zu
GuV-Aufwand. Die Überleitungsregeln gehören zur Spezifikation des
HGB-Ausweises. Ebenso werden RfB-Entnahmen nicht mit dem Endbestand
eines RfB-Teils gleichgesetzt.

### 6.2 Teilbestände und Gewichtung

Die Bestandsaufbereitung definiert die Teilbestände, auf denen der
Ausweis erfolgen soll (Modellbeschreibung, Aggregation über
Teilbestände). Jede Ergebniszeile bleibt auf Modellpunkt, Monat,
Größe und gegebenenfalls Status, Ereignis-, Leistungs- oder Kostenart
zurückführbar. Für kollektiv berechnete Größen ist stattdessen die
kollektive Rechenebene zu nennen; eine Verteilung auf Modellpunkte
braucht eine eigene belegte Regel.

Bei einer überschneidungsfreien vollständigen Gliederung ergibt sich
der Gesamtwert additiver Größen aus den Teilbeständen. Bereits
gewichtete Modellpunktwerte werden direkt summiert. Einheitswerte
werden zuerst mit der zu ihrem Anlass gehörenden Besetzung oder
Ereignisanzahl gewichtet. Die Startanzahl wird nicht erneut auf einen
schon gewichteten Wert angewandt. Quoten und andere nicht additive
Kennzahlen benötigen ihre eigene Regel.

Gewinnzerlegung, RfB-Teile und Reservebestandteile dürfen nur summiert
werden, wenn ihre Abgrenzung Überschneidungen ausschließt. Die
Beschreibung reicht noch nicht für eine additive Zerlegung der
Deckungsrückstellung oder der gebundenen RfB aus.

## 7 Schemaform und Belegpflicht

Die Struktur folgt den vorhandenen Mustern `Quelle`, `Aussage`,
`Merkmalsdimension`, `Parametrierungszelle` und `Tarifgeneration`.
Die folgende Feldübersicht ist eine Kurzform wie die Klassenskizzen
der T-Box; sie ist kein ausführbares Schema und enthält keine
Instanzwerte.

| Klasse | Vorgeschlagene Felder und Beziehungen |
|---|---|
| `CashflowABox` | eigene T-Box-Version, Bezugsfassung des gemeinsamen Vokabulars, `quellen`, `generationen`, `abzugsvertrag`, `verdichtung`, `teilbestaende`, `rechnungsgrundlagen`, `annahmensaetze`, `projektion`, `ergebnisse`, `diskrepanzen` |
| `Feldbedarf` | `feld`, `einheit`, `bezugsart`, `geltungsbereich`, `verwender`, `pflicht`, `herleitung` als belegte Aussagen; Feldnamen aus Abschnitt 3 |
| `Teilbestand` | `id`, `name`, `gliederung`, belegte Mitgliedschafts- oder Aufteilungsregel; Beziehung zu den Modellpunkten |
| `Rechnungsgrundlagensatz` | `id`, `ordnung=erste`, Generationen und Merkmalskombinationen, Bewertungszweck, Fassung und Gültigkeit, Tafelverweise und Parameter als Aussagen |
| `Modellannahme` | `id`, `art`, `form`, `geltungsbereich`, `differenzierung`, `bezugstafel`, `bezugsgroesse`, `zeitbasis`, Stützstellen mit Aussagen |
| `Annahmensatz` | `id`, `ordnung=zweite`, Zweck, Fassung, Gültigkeit, Quellen und Modellannahmen |
| `Projektionsvorschrift` | `zeitraster=monatlich`, `projektionsart=deterministisch`, belegter Horizont, Bestandsumfang, Zeitkonventionen, Übergänge und Modellteile |
| `Modellteil` | `id`, `ordnung`, `eingaben`, `ausgaben`, belegte Berechnungsvorschrift und Abhängigkeiten |
| `Ergebnisgroesse` | `id`, `sicht`, `groessenart`, `einheit`, `bezugsart`, `rechenebene`, `modellteil`, Dimensionen und Definition; Kennungen aus Abschnitt 1 |
| `Aggregationsregel` | Ergebnisgröße, belegtes Berichtsjahr beziehungsweise Stichtag, Gliederung, Verfahren und Gewichtungsbezug |
| `Berichtsanforderung` | Zweck, Ergebnisgrößen, Teilbestandsgliederung, Zeitumfang und Ausweisform |
| `Referenzregel` | Ergebnisgröße, unabhängige Referenzart, Ebene, Perioden und belegtes Kriterium; keine Toleranzvorgabe |
| `Ergebnisspezifikation` | Größen, Aggregationsregeln, Berichte, Abstimm- und Referenzregeln |

Vorgeschlagene Kataloge sind `ORDNUNGEN` mit `erste` und `zweite`,
`ERGEBNISSICHTEN` mit `bestand`, `cashflow`, `bilanz`, `guv` und
`gewinnzerlegung` sowie `GROESSENARTEN` mit `stichtag`, `periode` und
`quote`. Ein noch ungeklärter Größencharakter wird als offene Aussage
geführt und nicht als zusätzlicher rechenbarer Typ behandelt.

Alle fachlichen Festlegungen einschließlich Zuordnungen,
Zeitkonventionen und Kriterien sind belegt oder ausdrücklich offen.
Es gibt keine stillen Vorgaben für Zinssätze, Tafeln, Kosten,
Wahrscheinlichkeiten, Horizonte oder Toleranzen. Eine unbekannte
Kennung ist ein Erweiterungsbedarf, kein frei ausführbarer Ausdruck.
Die spätere Umsetzung folgt dem Pydantic-Muster aus
[ADR-003](adr-003-pydantic-fuer-ontologie.md); die Berechnung bleibt
außerhalb der Ontologie.

## 8 Vorgesehene Prüfregeln

Diese Regeln beschreiben Anforderungen an die spätere Schema- und
Modellprüfung. Mit diesem Dokument sind sie noch nicht implementiert.

1. Jede geforderte Ergebnisgröße hat eine Definition, Einheit,
   Rechenebene, Herkunft im Modell und eine belegte Aggregationsregel.
   Offene Bedeutungen erscheinen als Lücke.
2. Jeder Modellpunkt und jede Teilbestandszuordnung ist eindeutig
   identifizierbar. Die Aufbereitung erhält Startanzahlen und die
   vereinbarten Bezugsgrößen oder weist Abweichungen gegen belegte
   Kriterien aus. Ausschlüsse bleiben sichtbar.
3. Jeder Feldzugriff eines Modellteils ist durch den Abzugsvertrag
   gedeckt. Jeder Tarif-, Gruppen- und Tafelverweis löst eindeutig auf;
   nicht belegte oder überlappende Geltungsbereiche sind Befunde.
4. Grundlagen beider Ordnungen werden getrennt aufgelöst. Die zweite
   Ordnung ersetzt keine Tarifparameter erster Ordnung. Eine
   ausdrücklich nicht vorhandene Annahme braucht einen Beleg.
5. Monatsraster, Fälligkeit und Bewertungskonvention passen zusammen.
   Die Fortschreibung erhält den Bestand über Überlebende,
   Statuswechsel und Abgänge gemäß den belegten Übergangsregeln.
6. Stromgrößen werden über Perioden addiert, Bestandsgrößen nur zum
   gleichen Stichtag und additive Größen nur über zulässige
   Teilbestände. Die Gewichtung erfolgt genau einmal.
7. Reserve-, RfB- und Ergebniszerlegungen brauchen überschneidungsfreie
   Komponenten und eine benannte Zielsumme. Ein unaufgeklärter Rest
   bleibt ausgewiesen.
8. Referenzen für Teilberechnungen und für den Gesamtvergleich bleiben
   getrennt. Referenzdaten werden nicht als Herkunft derselben
   Spezifikationsaussagen verwendet. Kriterien sind vor dem Vergleich
   festgelegt; fehlende Referenzen sind Prüflücken.
9. Ein Lauf bindet Eingaben, Vorschriften, Annahmenstände und
   Rechenwerkstand mit Prüfsummen. Eine weitere erforderliche Eingabe
   wie Startbilanz oder Kapitalmarktdaten muss ausdrücklich gebunden
   werden. Gleiche gebundene Eingaben liefern gleiche Ergebnisse.

## 9 Einordnung und Ort

Die unternehmensunabhängige T-Box gehört gemäß
[ADR-017](adr-017-vier-ebenen.md), Abschnitt Entscheidung, zum
KI-System. Vorgeschlagen ist eine eigene Cashflow-Versionslinie mit
eigener Wurzel `CashflowABox` und späterem Modul neben
`ontologie/tbox.py`. Die vorhandene T-Box 0.2.0 wird durch diesen
Entwurf nicht erweitert. Die genaue gemeinsame Begriffsbasis und ihr
Versionsvertrag müssen bei der Umsetzung festgelegt werden.

Dieser lesbare Entwurf liegt als Architektur-Beschreibung unter
`docs/architektur/`. Er ist die Diskussionsgrundlage für das Schema.
Das Cashflow-Rechenwerk hat nach ADR-033 in PR #89 seinen Ort unter
`src/rechner_pipeline/cashflow/`; konkrete Spezifikation und
Konfiguration gehören dort zu `plv/cashflow/`. Diese Objektorte sind
kein Ablageort für ein unternehmensunabhängiges T-Box-Vokabular.
ADR-033 ist auf dem Basisstand dieses Entwurfs noch nicht enthalten;
die Ortsangaben beschreiben den Stand des offenen Pull Requests.

## 10 Bewusst nicht Bestandteil dieses Entwurfs

Nicht ausgeführt werden eine A-Box-Befüllung, ein Bestandsabzug,
eine Modellpunktbildung, ein Projektionslauf oder eine fachliche
Abnahme. Es entstehen keine neuen ausführbaren Schemas, Gates,
Berechnungsformeln oder Änderungen am Bestandskern. Die vorgesehenen
Prüfregeln aus Abschnitt 8 sind Anforderungen, kein Prüfbeleg.

Der weitere Zielumfang mit vollständiger Aktivseite,
Überschusssteuerung und vollständigem Bilanzschluss ist damit nicht
spezifiziert. Stochastische Projektion, Neugeschäft sowie andere
Rechnungslegungssichten sind kein festgelegter erster Rechenumfang.
Die Einbindung in Bewertungsmodelle und ALM ist als Verwendungszweck
aufgenommen; sie liefert noch keinen Dateivertrag zu diesen Systemen.

Offene fachliche Abgrenzungen bleiben an den betroffenen Begriffen
sichtbar. Die vergleichende Lückenliste zu Vision, Architektur und
Bestandsdatenmodell sowie die offenen Fragen zum weiteren Zielbild
stehen im begleitenden Pull-Request-Text.
