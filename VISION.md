# Vision

Diese Datei beschreibt, wohin die Rechner-Pipeline will. Die Vorhaben und Issues zu dieser Vision stehen auf dem Board
unter der Karte #95.

## Übergreifende Vision: ein KI-System für aktuarnahe Aufgaben

Versicherer betreiben ihre Rechenwerke über Jahrzehnte: Bestandsführungen, Projektionsmodelle, Tarifrechner in
Tabellenkalkulationen. Wer sie ablöst, überführt oder erweitert, benötigt heute den Erfahrungsschatz einzelner Fachleute
und baut viel von Hand.

Die Rechner-Pipeline ist ein KI-System, das solche Rechenwerke aufbaut, überführt, pflegt und erweitert, nachvollziehbar
und unter menschlicher Verantwortung:

- **Aus Unterlagen statt aus dem Kopf.** Agenten lesen die fachlichen Unterlagen eines Unternehmens und schreiben
  daraus Spezifikationen. Menschen nehmen ab, statt selbst zu schreiben.
- **Deterministisch rechnen, Herkunft führen.** Agenten machen Vorschläge, deterministischer Code prüft und rechnet.
  Jede Aussage trägt ihre Quelle, und gleiche Eingaben ergeben gleiche Ergebnisse.
- **Der Mensch entscheidet an benannten Stellen.** Wo Quellen sich widersprechen oder ein Zielsystem erweitert werden
  muss, entscheidet ein Mensch. Seine Abnahme ist an den abgenommenen Stand gebunden und bleibt reproduzierbar.

**Gemeinsame Bausteine.** Alle Anwendungsfälle nutzen dieselben Bausteine:

- **T-Box und A-Box.** Die T-Box gibt der Spezifikation ihre Form: welche Merkmale es gibt und welche Werte sie annehmen
  dürfen. Sie ist versioniert und wird abgenommen. Das KI-System analysiert die Unterlagen und befüllt daraus die A-Box:
  Agenten lesen jede Quelle für sich und schlagen Aussagen vor, Code führt sie zusammen und prüft sie gegen die T-Box.
  Zu jeder Aussage wird ihre Herkunft angegeben: Datei, Prüfsumme, Fundstelle.
- **Gates.** Prüf-Gates prüfen deterministisch und halten bei einem Fehler an. An menschlichen Gates nimmt ein Mensch
  ab und zeichnet mit seinem Schlüssel.
- **Rollen und Skills.** Agentenrollen legen vor, jede mit einem menschlichen Gegenstück, das zeichnet. Skills tragen
  das Wissen, mit dem die Rollen urteilen.
- **Referenz.** Ergebnisse werden gegen eine unabhängige Referenz geprüft, etwa gelieferte Erwartungswerte oder
  unabhängig erstellte Referenzrechner.

## Anwendungsfälle

Die Anwendungsfälle unterscheiden sich vor allem darin, was führt: Bei der Migration von Beständen führt das
Zielsystem. Bei der Überführung von Cashflow-Modellen gibt das bestehende Modell mit seinen Unterlagen und
Ergebnissen den Maßstab vor. Bei Excel-Rechenwerken ist das Ziel anfangs unter Umständen gar nicht definiert; es muss
mit explorativen Methoden aus dem fachlichen Kontext abgeleitet und von Fachexperten festgelegt werden.

### Migration von Beständen

**Gegenstand.** Ein Lebensversicherer übernimmt einen Bestand in ein anderes System: Tarife und Verträge, jeden Vertrag
mit dem Zustand, den seine Geschichte hinterlassen hat.

**Die Frage.** Wie übernimmt ein KI-System einen Bestand von der Lieferung bis in den täglichen Betrieb?

**Zielbild.**

- **Unterlagen** sind die Lieferung der abgebenden Seite: Tarifrechner, Tarifbeschreibung, Bedingungen, Bestandsabzüge
  und Erwartungswerte. Die abgebende Seite liefert, sie zeichnet nichts.
- **T-Box für Tarife.** Die T-Box beschreibt Tarife je Tarifgeneration, dazu Geschäftsvorfälle, Vertragsstatus und den
  Zustand der Verträge. Aus der abgenommenen A-Box eines Falls entsteht die Parametrierung des Tarifs für das
  Zielsystem.
- **Bestandsabzug.** Ein Skill schlägt die Abbildung des gelieferten Bestandsabzugs auf das Vokabular des Zielsystems
  vor; deterministischer Code wendet sie an und prüft sie.
- **Zielsystem.** Das Zielsystem ist abgenommen, bevor ein neuer Migrationsfall beginnt; in einem Migrationsfall kann
  nur das gezeichnet werden, was innerhalb dieses Falles geändert wird. Kennt das Zielsystem die Leistungen eines Tarifs
  schon, wird es parametriert, sonst erweitert, und die Erweiterung wird abgenommen. Mehrere Migrationen teilen ein
  Zielsystem, ohne einander zu berühren. Das KI-System spricht es über eine fest vereinbarte Schnittstelle an, so dass
  ein anderes Versicherungsunternehmen sein eigenes Zielsystem mitbringen kann.
- **Referenz.** Maßstab sind die gelieferten Erwartungswerte: Jeder Vertrag einer Stichprobe wird an seinen eigenen
  Rechenpunkten geprüft, der ganze Bestand an zwei Stichtagen.
- **Betrieb.** Nach der Übernahme wird der Bestand Tag für Tag im Zielsystem geführt.

### Excel-Rechenwerke

*Platzhalter.* Gegenstand und Zielbild folgen.

### Überführung von Cashflow-Modellen

**Gegenstand.** Ein Unternehmen hat ein Cashflow-Modell und will es in ein neues System überführen. Der Sonderfall ist
die Ablösung eines Standardsystems. Nicht Gegenstand ist der Bau eines Modells aus dem Nichts: Wer umsteigt, hat ein
Modell und eine Beschreibung seiner Annahmen. Fehlt das, ist es eine Vorstufe, die Fachleute vorbereiten müssen und die
sich nicht allein mit KI-Werkzeugen erledigen lässt; sie gehört nicht zum Gegenstand.

**Die Frage.** Wie überführt ein KI-System ein solches Modell vollständig in das neue System, in welchen groben
Schritten, und wie pflegt und erweitert es das Modell danach im produktiven Betrieb?

**Zielbild.**

- **Unterlagen** sind alles, was hilft, die Spezifikation zu erstellen: fachliche Beschreibung, Beispiele von
  Berichten, Auszüge der Ergebnisse, aktuelle Annahmenberichte. Keine Unterlagen sind die technische Beschreibung des
  bestehenden Systems und sein Quellcode.
- **T-Box für Cashflow-Modelle.** Die T-Box gibt der Spezifikation eines Cashflow-Modells ihre Form. Aus ihr ergibt
  sich auch, was das Modell am Eingang aus der Bestandsführung braucht.
- **Bestandsabzug als Werkzeug.** Ein Skill analysiert die Dokumentation der Bestandsführung und baut anhand der
  Spezifikation das Abzugswerkzeug; er schreibt und testet es. Gibt es ein Abzugsskript, passt er es an die
  Spezifikation des neuen Modells an; gibt es keines, baut er das Werkzeug neu. Das Werkzeug einzusetzen ist danach eine
  Laufzeitaufgabe des Cashflow-Modells.
