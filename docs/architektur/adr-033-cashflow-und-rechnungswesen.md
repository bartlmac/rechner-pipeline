# ADR-033: Cashflow und Rechnungswesen erhalten eigene Schichten der PLV

**Status:** angenommen am 2026-12-02 (Maintainer, Auftrag A-128).
Löst die Ortsentscheidung für Cashflow aus dem Nachtrag zu ADR-007 vom
10.11.2026 ab. Die Nummer 032 bleibt für Pull Request #64 reserviert.

## Kontext

Die Pfefferminzia Lebensversicherung AG (PLV) ist das erfundene Unternehmen,
an dem das Migrationssystem gezeigt wird. Neben Rechenkern und
Bestandsführung braucht es eigene Cashflow-Modelle und Rechnungswesen.
Cashflow bezeichnet die zeitliche Folge von Zahlungen. Das Rechnungswesen
soll später gelieferte Werte buchen und zu einem Finanzabschluss verbinden.

Pull Request #72 hat eine Summenprobe und zwei Wachen unter
`plv/cashflow/` vorbereitet. Der bisherige Ort vermischt Quellcode mit
Dokumentation und Konfiguration. Das bestätigte Review benennt außerdem
übersehene Ladeformen, abgeschnittene Dezimaljahre, verlorene Teilbeträge
bei schmalen Gleitkommazahlen und einen Fehlalarm bei ähnlich benannten
Paketen (T104-01 bis T104-04). Der Umzug allein behebt diese Fehler nicht.
Für das Rechnungswesen fehlt bislang eine eigene Struktur.

## Optionen

Der bisherige Ort könnte repariert und der Code erst später verschoben
werden. Das spart zunächst Schichteinträge, verlangt aber einen zweiten
Umzug mit erneuter Anpassung der Wachen. Cashflow unter der bestehenden
Schicht `plv/` hätte schon heute deren Importrechte auf Kern und Bestand;
die gewünschte Unabhängigkeit wäre damit nicht hergestellt.

Für den Soll-Export wäre auch ein Ort in `bestand/` möglich. Er würde
Führung und Abschlusskonsumenten vermischen und eine zusätzliche innere
Grenze brauchen. Eigene Schichten machen die erlaubten Zugriffe sichtbar.
Eine sofortige Aufteilung in getrennte Pakete oder Repositorys wäre
aufwendiger und ist weiterhin nicht entschieden.

## Entscheidung

### Zwei Prüffragen für jeden Ort

Austausch: Steht anstelle der PLV ein anderes Unternehmen, ändern sich nur
dessen Code und Dokumente. Das KI-System erreicht das Objekt über einen
Vertrag, nie durch einen direkten Import seiner Implementierung.

Trennung: Jeder Anwendungsfall lässt sich allein herausnehmen und allein
ansprechen. Er hat eine eigene Schicht, einen eigenen Vertrag zum
KI-System und eine eigene Wache. Zwischen Anwendungsfällen gibt es keine
Importe. Die folgenden Orte und erlaubten lesenden Kanten konkretisieren
diese Regeln für die PLV. Sie erweitern keinen Vertrag des KI-Systems.

### Cashflow als System der PLV

Cashflow gehört wie Bestandsführung und Rechenkern zum Unternehmen, auf
Ebene 3. Sein Code zieht jetzt nach `src/rechner_pipeline/cashflow/`, als
eigene Schicht neben `kern/` und `bestand/`. Er liegt außerhalb der Schicht
`plv/`; Spezifikation und Konfiguration bleiben in `plv/cashflow/`.

Cashflow importiert und lädt keinen Code aus anderen Schichten des Pakets.
Bestand und Produktdokumentation kommen als Daten; der Rechenkern der
Bestandsführung wird nicht verwendet. Interne Importe bleiben erlaubt.
Kein fremder Code aus `src/`, `werkzeuge/` oder `system/` importiert oder
lädt Cashflow. Damit kann dieser Code später ohne Änderung in ein eigenes
Paket gehoben werden. Die Probe bleibt eine Summe je vorkommendem Jahr,
noch kein aktuarielles Rechenwerk.

Simulationswerkzeuge hängen an der PLV als Ganzem, nie an einem ihrer
Bestandteile. Sie gehören auf Ebene 4 zu `werkzeuge/`, weder in die
Cashflow-Schicht noch nach `plv/cashflow/`. Dort wird jetzt kein neues
Simulationswerkzeug angelegt.

### Rechnungswesen als leeres Gerüst

Der Soll-Export ist eine eigene lesende Schicht `plv_soll/`. Er darf Kern,
Bestandsführung und `plv_finanzdaten/` lesen. Er soll später Mengengerüst
und Soll-Rechnung als getrennte Dateien liefern und enthält keine
Tarifformeln. Mengengerüst bedeutet hier die datierten Mengen und
Zahlungsgrößen für Bereichsmeldungen; die Soll-Rechnung enthält die
Bewertung für das Rechnungswesen. Die Eingaben bleiben unverändert.

Die Dateiverträge liegen in `plv_finanzdaten/`, außerhalb der gemeinsamen
Verträge des KI-Systems in `models/`. Diese Schicht importiert keine
andere Schicht. Buchung und Abschluss liegen in `finanzen/`, das nur
`plv_finanzdaten/` importieren darf. Eigene interne Importe sind in allen
drei Schichten erlaubt. Es entsteht keine Importerlaubnis vom KI-System
auf diese Schichten. Die Strukturwache weist Zugriffe auf alle drei
Schichten aus fremdem Code unter `src/`, `werkzeuge/` und `system/` zurück.

Sätze und Beschreibung der Bereiche haben ihren Ort unter
`plv/bereiche/<bereich>/`: Versicherungsbetrieb, Kapitalanlage,
Informationstechnik (`it`) und Finanzen. Versicherungsbetrieb als Bereich
ist vom Tagesbetrieb und dessen Laufzeitimage zu unterscheiden. Fiktive
Erzeuger der Bereichsmeldungen gehören zu den Simulationswerkzeugen der
PLV. Sie liefern Dateien, lesen keine Soll-Rechnung und importieren
weder Module aus `rechner_pipeline` noch einander. Finanzen erzeugt keine
Bereichskosten und kennt keine Kostensätze.

Jetzt entstehen nur drei Paketinitialisierer mit Zweck und Grenze sowie
die Beschreibung der Bereichsorte und Importwachen. Es entstehen keine
Vertragsschemata, Exporte, Buchungen, Kostenparameter oder Erzeuger.

### Orte und Wachen

Die Tabelle unterscheidet vorhandene Importwachen von später nötigen
fachlichen Prüfungen. Die Ebene bezeichnet die Ordnung aus ADR-017.

| Gegenstand | Ort | Ebene | Wache |
|---|---|---|---|
| Cashflow-Code, bisher nur die Summenprobe | `src/rechner_pipeline/cashflow/` | 3, Objekt PLV | Schichtenkarte sowie W1 und W2 im Cashflow-Test; keine fremden Schichten in beide Richtungen, eigene Importe erlaubt |
| Cashflow-Spezifikation und Konfiguration | `plv/cashflow/` | 3, Objekt PLV | Trennung vom Code; Bindung von Parameterständen ist später zu bauen |
| Soll-Export, nur Gerüst | `src/rechner_pipeline/plv_soll/` | 3, Objekt PLV | Nur lesende Kanten zu Kern, Bestand und Finanzdatenverträgen; unveränderte Eingabebytes sind später am Export zu prüfen |
| Finanzdatenverträge, nur Gerüst | `src/rechner_pipeline/plv_finanzdaten/` | 3, Objekt PLV | Keine fremde Schicht; Schema, Version und Eingabehashes sind später zu prüfen |
| Buchung und Abschluss, nur Gerüst | `src/rechner_pipeline/finanzen/` | 3, Objekt PLV | Nur Finanzdatenverträge; Vollständigkeit und Bilanz sind später zu prüfen |
| Bereichssätze und Beschreibung, nur Ortsbeschreibung | `plv/bereiche/<bereich>/` | 3, Objekt PLV | Keine Sätze in Kern, Führung oder Buchung; Bindung der Parameterstände ist später zu bauen |
| Fiktive Erzeuger, noch nicht vorhanden | Simulationswerkzeuge unter `werkzeuge/` | 4, Simulation | Künftige Erzeuger brauchen Wachen gegen Paketimporte, gegenseitige Importe und Lesen der Soll-Rechnung |

### Ablösung von Pull Request #72

Der neue Pull Request übernimmt die fünf Sachcommits von #72 mit ihrer
Urheberschaft und löst #72 ab. Er bringt den Umzug und Korrekturen für
T104-01 bis T104-04 mit eigenen Regressionstests. Das ist keine Freigabe
durch den externen Prüfer; Review und Merge bleiben beim Menschen.

## Verhältnis zu den bisherigen Entscheidungen

[ADR-007](adr-007-parallele-migrationen-ein-kern.md) gilt für den einen
Bestandskern unverändert. Auch die zwei Rechenkerne aus seinem Nachtrag
vom 10.11.2026 bleiben getrennt. Nur der dort vorgesehene Zwischenort
außerhalb von `src/` wird durch die eigene Cashflow-Schicht ersetzt.

[ADR-017](adr-017-vier-ebenen.md) ordnet Code und Dokumente weiter nach
Ebenen. [ADR-028](adr-028-ordnung-nach-ebenen.md) behält diese Ordnung im
Repository; seine Tabelle und der Landeplatzsatz werden nachgezogen.
Die Trennung von System und Objekt bleibt gemäß Festlegung vom
10.11.2026 logisch, durch Vertrag und Wache. Getrennte Pakete sind dafür
keine Voraussetzung. Für Cashflow werden die eigene Schicht und Wachen
jetzt hergestellt.

[ADR-030](adr-030-zielvertrag-der-plv.md) regelt den Zielvertrag des
Migrationssystems. Es entstehen weder eine neue Fähigkeit in diesem
Vertrag noch eine neue erlaubte Kante vom KI-System zur PLV. Der
fehlende Cashflow-Vertrag wird nicht durch einen direkten Import ersetzt.

## Konsequenzen und Nachweis

Die Schichtenkarte führt die vier neuen Schichten auf Ebene 3. Alle
Module nennen ihren Knoten. Die beiden Spiegel des Entwickler-Skills und
die Modulübersicht folgen denselben Schichten. Die erzeugte Landkarte
wird aus Code-Karte und Code-Index neu gebaut. Die JSON-Ausgaben der beiden
Prüfkommandos bleiben Laufartefakte und werden nicht eingecheckt.

Seit dem beauftragten Nachtrag vom 03.12.2026 gilt in `cashflow`,
`plv_soll`, `plv_finanzdaten` und `finanzen` ein vollständiges Verbot
dynamischer Lademechanismen. Schon eine AST-Nennung von `importlib`,
`runpy`, `pkgutil`/`zipimport`, `__import__`, `exec`, `eval`, `compile`,
einem Dateilader oder `sys.modules` ist ein Befund. Das gilt auch für
unbenutzte Ursprünge, Aliase und bekannte kurze oder qualifizierte
Symbolstrings. Auch die CPython-Ursprünge `_frozen_importlib`,
`_frozen_importlib_external`, `_imp` und das alte `imp` sind gesperrt. Kommentare und
Docstrings zählen als Prosa. Statische eigene Importe und die beschlossenen
lesenden Kanten bleiben erlaubt; dynamische Eigenimporte sind verboten.

Für den übrigen Code unter `src/`, `werkzeuge/` und `system/` hält
`tests/ladeinventar.py` je Datei die gemessene Zahl nicht überlappender
AST-Nennungen und deren Begründung fest. Eine neue Datei mit einem
Mechanismus oder eine höhere Zahl scheitert an den ursprünglichen Wachen,
bis ein Mensch den Inventareintrag ergänzt. Verringerungen sind erlaubt.
Die initialen Einträge werden mit diesem Nachtrag erfasst. Eine automatische
Erneuerung gibt es nicht. Ein unverändertes Budget beweist weder unveränderte
Bedeutung noch eine erlaubte Verwendung; diese Grenze bleibt im Review.

Bei importiertem `sys` zählt auch der literale Registryschlüssel
`modules`; Namespace-/Registryzugriffe werden so unabhängig vom Getter
konservativ erfasst. Direkte Zugriffe auf `sys.__dict__` und
`sys.__getattribute__` zählen ebenfalls.

Reexporte derselben unterstützten Laderobjekte aus den bekannten
Standardbibliothek-Namensräumen werden anhand ihrer Objektidentität
derselben Zielprüfung zugeordnet.

Das Symbolvokabular umfasst kurze eigene Funktions-/Klassennamen und
qualifizierte Namen der bekannten Lader-Namensräume in der
Referenzumgebung CPython 3.11. Diese Standardbibliothek-Namensräume werden
nur gelesen; es wird weder Prüflingscode ausgeführt noch ein Prüflingsname
importiert. Ein bloßes Dateipräfix wie `runpy.json` ist kein Symbol.

Als zweite Linie prüfen die Wachen statisch lesbare Importziele und
Argumente bekannter Lader, einschließlich relativer `import_module`-Ziele,
Tupelaliase, Parameterdefaults und literaler entpackter Schlüsselwörter,
auch bei `runpy`. Spätere Aliasneubelegungen löschen frühere Laderursprünge
nicht. Ganze Namenssegmente erlauben Geschwisterpakete; bekannte kurze
Schichtnamen zählen als intern. Belegte literale Bestandteile eindeutig importierter, nicht neu belegter
`Path`-/`PurePath`-Konstruktoren gelten auch mit Symbolnamen als Datenpfade.
Dies gilt ebenso für einmalig einem solchen Pfad zugewiesene Variablen.
Ausführbare Unteraufrufe übernehmen die Pfadausnahme nicht. Bei anderen
Bindungen entfällt die Ausnahme. Attributänderungen, Sternimporte und
erkannte reflektierende Bindungszugriffe (auch importierte Aliase) in
derselben Datei heben sie vorsorglich insgesamt auf: Ohne allgemeine
Objektanalyse ist die Unverändertheit der Konstruktoren dann nicht belegt.
Nackte bekannte Symbolstrings werden konservativ
als Mechanismusnennung behandelt; eine allgemeine Verwendungsanalyse
findet nicht statt. Ein Pfad zählt nur bei Übergabe an einen
erkannten Lader, weil reine Metadatenoperationen keinen Code laden.
Daten- und Dokumentationspfade bleiben erlaubt. Explizite Dateilader
werden unabhängig von Dateiendung oder Verzeichnisform geprüft.

Die zweite Linie wertet Modulnamen bei `importlib.import_module`,
`__import__`, `runpy.run_module`, den Bootstrapfunktionen `_gcd_import`,
`_find_and_load` und `_find_and_load_unlocked` sowie `pkgutil.resolve_name`
aus. Dateipfade werden bei `spec_from_file_location`, den drei
`SourceFileLoader`-/`SourcelessFileLoader`-/`ExtensionFileLoader`-Klassen
und `runpy.run_path` ausgewertet. Andere APIs, insbesondere native Lader
mit Spec- oder Bytecodeobjekten, unterliegen der Mechanismus- und
Inventarwache; eine Zielauflösung dafür wird nicht behauptet.

Diese Prüfung ist keine allgemeine Datenfluss-, Scope- oder
Ausführungsanalyse. Beliebige berechnete Namen, Reflexion und
Weitergaben zwischen Dateien werden nicht vollständig aufgelöst. Das
Verbot an den Mechanismusursprüngen und das Inventar begrenzen diese
Lücke, ersetzen aber kein Review. Gegenproben laden synthetischen Zielcode
tatsächlich und rufen die ursprünglichen Wachen auf. Für das Paket gelten
zusätzlich die vorhandenen Wachen der Code-Karte.

Die numerischen Regressionstests verwenden echte Parquet-Dateien.
Dezimaljahre dürfen keinen Nachkommateil verlieren; die Summierung darf
nicht im schmalen Eingabetyp Teilbeträge verlieren oder überlaufen.
Die Probe verlangt endliche Beiträge und weist nicht endliche Werte
ausdrücklich ab; identische Namen für Jahres- und Beitragsspalte sind zulässig.
Mutationsproben müssen die echten Wachen rot machen. Die volle Suite
bleibt die Bedingung jedes lokalen Commits. Rechenkern, Bestandsführung,
Tagesbetrieb, Configs, Tarifpläne und Grundsatzdokumentation bleiben
unverändert.

## Lücken und bewusst nicht Bestandteil

Ein Vertrag zwischen KI-System und Cashflow fehlt. Sein Umfang und seine
Fähigkeiten werden später eigens entschieden; heute ist Cashflow über
das KI-System noch nicht ansprechbar.

System und Objekt liegen weiterhin im selben Python-Paket. Die logische
Trennung durch Vertrag und Wache ist keine physische Paketteilung. Eine
solche Teilung bleibt ein eigener Schritt, kein Ergebnis dieses Auftrags.

Nicht gebaut werden ein Cashflow-Rechenwerk, ein Finanzabschluss,
Dateischemata, Bereichssätze oder Simulationserzeuger. Auch das Format des
Bestandsabzugs und fachliche Rechnungswesenregeln werden hier nicht
festgelegt. Wachen für deren spätere Datenflüsse entstehen mit der
jeweiligen Funktion.
