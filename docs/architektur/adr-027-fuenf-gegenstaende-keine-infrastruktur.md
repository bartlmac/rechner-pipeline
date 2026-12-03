# ADR-027: Fünf Gegenstände des Repositorys — keine Infrastruktur

**Status:** angenommen am 2026-10-04 (Maintainer, Entscheidung vom
2026-10-03). Was umgesetzt ist, steht unter „Folgen“, was offen ist, unter
„Offen“. Die Tabelle der Gegenstände und ihre Orte sind seit 2026-10-08
durch [ADR-028](adr-028-ordnung-nach-ebenen.md) abgelöst (Ordnung nach
Ebenen); die Pfade unten nennen den Stand vom 2026-10-04.

## Kontext

Mit dem dritten Fall der Baldrian liegt im Repository mehr als ein
Migrationssystem mit seiner Vorzeige: eine Laufzeit, die ohne jede
Migration läuft, ein festgehaltener Fall zum Nachfahren, Routinen, die
daraus eine vollständige Laufzeit aufstellen, und ein Webauftritt. Die
Rahmendokumentation kannte davon nur einen Teil.

Gemessen am Stand vom 2026-10-04:

* Zwei Einteilungen standen nebeneinander: die vier Ebenen aus ADR-017
  und ein Bild mit sieben Komponenten im README. Keine von beiden nannte
  die Routinen oder die Webseite.
* Das Bild wurde über seine Nummern zitiert, an drei Stellen außerhalb
  des README. Eine geänderte Nummer hätte sie still entwertet.
* Drei Dokumente beschrieben den Kommutations-Zweitkern anders, als der
  Code ihn führte.
* Die Einrichtung einzelner Rechner war in das Repository geraten und ist
  wieder herausgenommen.

## Entscheidung

Das Repository trägt fünf Gegenstände und keine Infrastruktur.

| | Gegenstand | Was er ist | Wo |
|---|---|---|---|
| 1 | Laufzeit der PLV | die Pfefferminzia mit ihrem eigenen Geschäft; läuft ohne Migration | `src/rechner_pipeline/kern`, `bestand`, `betrieb`; `configs/` |
| 2 | Migrationssystem | das KI-System mit seinen jeweiligen Fähigkeiten | `src/rechner_pipeline/gates`, `ontologie`, `spez`, `quellen`, `qa`, `fall.py`; die Agentenrollen unter `.claude/` und `.agents/` |
| 3 | Fall-Definitionen | was man braucht, um eine Migration durchzuspielen | `lieferungen/`, `quellsystem/`, `pakete/` |
| 4 | Routinen | deterministisch eine Migration aufspielen und die aktuelle Laufzeit erzeugen | `deploy/welt/`, `deploy/plv/` |
| 5 | Webseite | Code und Werkzeuge des Auftritts: rendern, verknüpfen | `vorzeige-seite/`, `werkzeuge/` |

**Quer zu allen fünf:** `tests/`, `docs/` (Fachdokumentation, ADRs),
`dev-docs/`, `src/rechner_pipeline/models` (Datenverträge), `deploy/dev`
und `.devcontainer` (Entwicklungsumgebung), `.github/` (Prüfläufe und
Image-Bau).

**Zusammenhang.** Das Migrationssystem arbeitet auf der Laufzeit. Die
Fall-Definitionen sind seine Eingabe. Die Routinen setzen die ersten drei
zur aktuellen Laufzeit zusammen. Die Webseite zeigt Laufzeit und Fälle nach
außen. Aus `main` allein ist die Laufzeit reproduzierbar.

**Bewusst nicht im Repository:** die laufende Instanz (Rechner, Schlüssel,
Ablage), das Hosting der Seite, die Einrichtung einzelner Rechner für eine
Vorführung oder eine Schulung, und die Regie mit Drehbüchern und
Auflösungen noch nicht gefahrener Fälle. Die PLV und die Baldrian sind
erfunden; ihre Welt wird reproduziert, nicht abgelöst.

**Regel für Pull Requests.** Mehrere Gegenstände gehen nur dann in einen
Pull Request, wenn sie eine Transaktion sind: wenn `main` mit nur einem
Teil davon unerklärt wäre. Beispiel: Rückbau, dritter Fall und Routine
kamen zusammen. Die Webseite geht nie im selben Pull Request wie die
Gegenstände 1 bis 4: Sie zieht `main` nach und wird eigenständig
veröffentlicht. Infrastruktur geht nie hinein.

## Zwei Stellen, an denen ein Verzeichnis zwei Gegenstände trägt

* `werkzeuge/` trägt die Werkzeuge der Webseite (Gegenstand 5) und vier
  Werkzeuge für den Live-Lauf eines Falls, die zum Migrationssystem
  gehören: `vorfuehrung.py`, `lagebild.py`, `aufzeichnung.py`,
  `sitzungsprobe.py`.
* `deploy/welt/` trägt die Routinen (Gegenstand 4) und die Definition des
  Falls der Vorführung (`fall-baldrian-klv-tg2015.conf`, Gegenstand 3),
  dazu zwei Inhalte der PLV, die das Aufstellen einer Welt braucht: die
  aktuarielle Stellungnahme zur T-Box und die Vorlage des Mandats.

Verschoben wird dafür nichts. Die Dokumentation sagt es an Ort und Stelle.

## Verhältnis zu ADR-017

ADR-017 bleibt in Kraft. Die beiden Einteilungen beantworten verschiedene
Fragen: Die vier Ebenen sagen, wer im Paket wen importieren darf; die
Schichtenkarte misst es je Modul. Die fünf Gegenstände sagen, was im
Repository liegt und wozu.

| Gegenstand | Ebene nach ADR-017 |
|---|---|
| 1 Laufzeit der PLV | Ebene 3 (Vorzeige); die Erzeuger von Bestand, Ereignissen und Neugeschäft darin sind Ebene 4 |
| 2 Migrationssystem | Ebene 2 (KI-Tool) |
| 3 Fall-Definitionen | Ebene 3 (Lieferung, Fall) und Ebene 4 (`quellsystem/`) |
| 4 Routinen | kommt in ADR-017 nicht vor |
| 5 Webseite | in ADR-017 „die Unternehmensseite“ als Teil der Vorzeige |
| quer | Ebene 1 (Entwickler und KI); `models` zählt ADR-017 zum Tool |

„Vorzeige“ heißt in ADR-017 das fiktive Unternehmen, nicht die Webseite.

In einem Punkt ändert dieses ADR ADR-017. Dort gilt: „Regie: Mechanik im
Repo, Auflösungen lokal“. Jetzt gilt: Die Auflösung eines **gefahrenen**
Falls liegt als Paket im Repository (`pakete/`), damit der Fall ohne
Agenten nachfahrbar ist. Die Auflösungen **noch nicht gefahrener** Fälle
bleiben lokal. Eine Sitzung, die einen festgehaltenen Fall live führt,
liest nicht in `pakete/`.

## Der Stand von `main` und die abgenommenen Gegenstände

Dieser Abschnitt beschreibt das bisherige Verfahren. Der Nachtrag vom
03.12.2026 ersetzt seine Bindung an den jeweils aktuellen Baum.

`main` trägt den Stand **nach** dem jüngsten festgehaltenen Fall: Was der
Fall am Zielsystem gebaut hat, liegt im Code. Der Stand davor ist ein
Commit der Geschichte, den das Paket nennt (`STAND`). Die Routine stellt
die Welt auf jenem Stand auf und fährt den Fall auf dem Stand des Baums
nach.

Das Nachfahren übernimmt die Urteile der Zeichnungen des festgehaltenen
Falls. Das trägt nur, wenn der Gegenstand derselbe ist. Zwei Gegenstände
sind abgenommen und dürfen sich deshalb nicht still ändern:

* der **Kernstand** (A-K2): `src/rechner_pipeline/kern`, die eingefrorenen
  Referenzwerte, die Grundsatzdokumentation;
* das **Tarifwerk** (A-T1): `docs/tarifplaene`, die Bestands-Configs.

Ein Test hält am Baum fest, dass er diese Gegenstände so trägt wie der
festgehaltene Fall (`tests/test_pakete.py`). Wer einen davon ändert, ändert
das Zielsystem: Die Änderung braucht eine Abnahme in der Linie, und das
Paket wird auf dem neuen Stand neu festgehalten.

Die damals offene Frage nach einem eigenen Nachfahrstand beantwortet der
folgende Nachtrag.

## Nachtrag 2026-12-03: Paketbindung an den eigenen Kernstand (Weg B)

**Entscheidung des Maintainers vom 03.12.2026:** Ein festgehaltener Fall
bleibt an den Kernstand gebunden, auf dem er gezeichnet wurde. Das Paket
nennt neben dem Stand vor dem Fall einen vollständigen Nachfahrcommit und
den Fingerabdruck seines Kernstands. Die Routine stellt die Welt auf dem
Vorstand auf und fährt den Fall in einem eigenen Codebaum auf dem genannten
Nachfahrstand. Der aktuelle Entwicklungsbaum wird dabei nicht umgeschaltet.
Ein fehlender Stand ist ein blockierender Befund; die Routine weicht nicht
auf einen anderen Kern aus.

Eine Änderung am aktuellen Kern erzwingt damit kein Neufesthalten eines
unberührten Falls. Stattdessen beweist eine Regression auf identischen
Eingaben die Gleichheit seiner Ergebnisse mit dem festgehaltenen Stand,
einzelvertraglich und ohne Aufhebung gegenläufiger Abweichungen. Das setzt
ADR-007, Regeln 2 und 3, um. Die historische Nachfahrt prüft weiterhin die
Ergebnisprüfsummen des Pakets. Der Vergleich mit dem neuen Kern übernimmt
keine alten Abnahmeurteile für den geänderten Gegenstand.

Neu festgehalten wird ein Fall erst, wenn seine Ergebnisse sich tatsächlich
ändern und der Mensch die Änderung entschieden hat. Die menschliche
Kernabnahme A-K2 und Tarifwerkabnahme A-T1 bleiben erforderlich; eine grüne
Regression ersetzt sie nicht. Die besondere Kernregression legt zusätzlich
die Wirkung auf jeden Vertrag des ausdrücklich benannten Vollbestands vor.
Die Frage nach dem maßgeblichen Abnahmebestand entscheidet der Mensch.

Die Standard-Suite prüft die schnellen Paketbindungen. Historische Nachfahrt
und Kernregression laufen auf ausdrückliche Anforderung und in einem eigenen
manuell ausgelösten CI-Lauf; sonst erscheint der schwere Test sichtbar als
übersprungen mit Grund. Die automatische Vollnachfahrt ohne vorbereitete Welt
verlängerte die Standardprüfung um rund vierzig Minuten. Diese umkehrbare
Aufteilung vom 03.12.2026 ändert weder Bindungsprüfungen noch die fachliche
Abnahme: A-K2 verlangt weiterhin den Regressionsbeleg des Werkzeugs.

Die Nachfahrbindung und die gezeichneten Gegenstände sind getrennte
Prüfungen: Ein Commit identifiziert den ausführbaren Baum, Fingerabdrücke
seinen Kern und sein Tarifwerk. Die Ergänzung der Paketmetadaten ändert
deren Prüfsummen, nicht die festgehaltenen Ergebnisprüfsummen. Eine bereits
begonnene Welt behält ihre ursprüngliche Paketidentität.

Bewusst unverändert bleiben Kernformeln, Referenzwerte, normative Mathematik
und Tarifwerk. Es entstehen weder Kernforks je Migration noch automatische
Freigaben. Die zuvor nötige Neufesthaltung bei bloßer Codeänderung entfällt.

## Folgen

* README, `AGENTS.md` und `CONTRIBUTING.md` folgen den fünf Gegenständen.
  Das Bild mit sieben Komponenten entfällt. Ein Test hält die Tabelle der
  Gegenstände im README mit dem Baum zusammen: Jedes Verzeichnis der
  obersten Ebene ist zugeordnet (`tests/test_readme_gegenstaende.py`).
* Der Kommutations-Zweitkern (ADR-004, ADR-013) ist kein Gegenstand. Er
  ist aus dem Paket entfernt und lebt als Zeuge der Kern-Tests
  (`tests/kommutationszeuge.py`). An ihm hängt das Äquivalenzprinzip auf
  dem produktiven Beitragspfad; deshalb bleibt er als Zeuge. Der Kern des
  Quellsystems (`quellsystem/`) ist davon unberührt: Er erzeugt die
  Lieferungen.
* Der Stand vor und der Stand nach dem dritten Fall tragen Namen: die Tags
  `fall3-vor` und `fall3-nach`.
* Ein Verzeichnis der Fälle (`docs/faelle/README.md`) und eine
  Beschreibung der Pakete (`pakete/README.md`) sagen, welche Fälle es gibt
  und was davon nachfahrbar ist.

## Offen

* `deploy/plv/` trägt neben dem Image der Laufzeit die Vorlage einer
  Instanz: `compose.yml`, `env.beispiel`, einen Dienst und einen Timer. Ein
  Timer ist Betrieb einer Instanz und damit nach diesem ADR Infrastruktur.
  Die vier Dateien bleiben vorerst, weil ein Test sie an das Image bindet
  und die Bedienfolgen in `deploy/plv/README.md` auf ihnen stehen. Zu
  entscheiden ist das zusammen mit der Frage, was von `deploy/plv/` neben
  den Routinen in `deploy/welt/` noch gebraucht wird.

## Was bewusst nicht in diesem ADR steht

* Kein Verzeichnis wird verschoben oder umbenannt.
* Die Schichten im Paket und ihre Importregeln ändern sich nicht.
