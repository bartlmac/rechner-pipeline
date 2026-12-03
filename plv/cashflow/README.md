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

Die Schichtenkarte und `tests/test_landeplatz_cashflow.py` prüfen die
statischen Importgrenzen in beide Richtungen. Cashflow darf nur eigene
Module statisch importieren, fremder Code aus `src/`, `werkzeuge/` und
`system/` darf Cashflow nicht importieren. Fremde Bibliotheken wie pandas
sind zulässig.

In Cashflow und den drei Rechnungswesenschichten ist jede AST-Nennung
eines dynamischen Lademechanismus verboten: `importlib`, `runpy`,
`pkgutil`/`zipimport`, `__import__`, `exec`, `eval`, `compile`, Dateilader
und `sys.modules`. Auch unbenutzte oder umbenannte Ursprünge und bekannte kurze oder qualifizierte
Symbolstrings zählen. Das Verbot umfasst die CPython-Ursprünge
`_frozen_importlib`, `_frozen_importlib_external`, `_imp` und das alte `imp`; Kommentare und Docstrings sind Prosa. Dynamische
Eigenimporte bleiben ebenfalls verboten.

Im übrigen Code hält `tests/ladeinventar.py` die zulässigen Dateien mit
Anzahl der Mechanismusnennungen und Begründung fest. Neue Dateien mit
Mechanismen oder höhere Zahlen machen die ursprünglichen Wachen rot,
bis ein Mensch das Inventar ergänzt; es wird nicht automatisch erneuert.
Die Zahl kontrolliert keine Bedeutungsänderung innerhalb desselben Budgets.

Bei importiertem `sys` zählt auch der literale Registryschlüssel
`modules`; Namespace-/Registryzugriffe werden so unabhängig vom Getter
konservativ erfasst. Direkte Zugriffe auf `sys.__dict__` und
`sys.__getattribute__` zählen ebenfalls.

Reexporte derselben unterstützten Laderobjekte aus den bekannten
Standardbibliothek-Namensräumen werden anhand ihrer Objektidentität
derselben Zielprüfung zugeordnet.

Bekannte kurze und qualifizierte Symbolnamen stammen aus den nur lesend
betrachteten Standardbibliothek-Namensräumen der Referenzumgebung
CPython 3.11; Prüflingscode wird dabei nicht ausgeführt.

Zusätzlich löst die Wache bekannte statische Importnamen und literale
Laderargumente auf, auch Tupelaliase, Parameterdefaults und literale
`**`-Schlüsselwörter einschließlich `runpy`. Die unterstützten Ziel-Lader sind in ADR-033 einzeln aufgeführt;
andere APIs werden durch Mechanismusverbot und Inventar erfasst.
Das ist keine allgemeine Datenfluss- oder Scopeanalyse. Berechnete Namen, Reflexion und Weitergaben
zwischen Dateien werden nicht vollständig aufgelöst. Verbot und Inventar
begrenzen diese Lücke; das Review bleibt erforderlich.

Die Summenprobe verlangt endliche numerische Beiträge. Nicht endliche
Werte werden mit einer Fehlermeldung abgewiesen. Dieselbe numerische
Spalte darf für Jahr und Beitrag angegeben werden.

Die Wachen behandeln bekannte kurze Schichtnamen ebenfalls als intern.
Belegte literale Bestandteile eindeutig importierter, nicht neu belegter
`Path`-/`PurePath`-Konstruktoren gelten auch mit Symbolnamen als Datenpfade.
Dies gilt ebenso für einmalig einem solchen Pfad zugewiesene Variablen.
Ausführbare Unteraufrufe übernehmen die Pfadausnahme nicht. Bei anderen
Bindungen entfällt die Ausnahme. Attributänderungen, Sternimporte und
erkannte reflektierende Bindungszugriffe (auch importierte Aliase) in
derselben Datei heben sie vorsorglich insgesamt auf: Ohne allgemeine
Objektanalyse ist die Unverändertheit der Konstruktoren dann nicht belegt.
Nackte bekannte Symbolstrings werden konservativ
als Mechanismusnennung behandelt; eine allgemeine Verwendungsanalyse
findet nicht statt. Ein Pfad zählt nur bei Übergabe an einen erkannten Lader, weil reine
Metadatenoperationen keinen Code laden. Daten- und Dokumentationspfade
bleiben erlaubt. Explizite Dateilader werden unabhängig von Dateiendung
oder Verzeichnisform geprüft.
