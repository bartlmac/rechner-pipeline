# Fall 3 mit Herdr

**Entscheidungsvorlage für den Maintainer zu [Issue #71](https://github.com/bartlmac/rechner-pipeline/issues/71) und [ADR-033](adr-033-herdr-orchestrierung.md)**

**Der Fall ist vor A-M4 angehalten.** Die Programmleitung hat die vier
Fachrollen über Herdr koordiniert. Alle 16 Ergebnisse wurden verglichen.
Sechs sind bytegleich, die zehn Abweichungen sind erklärt. Für die
834 migrierten Verträge wurde im gemeinsamen Prüfbereich keine fachliche
Wertabweichung festgestellt. Eine Migrationsfreigabe liegt nicht vor.

## Entscheidung des Maintainers

Empfehlung: Den Ablauf mit Herdr anhand der unten belegten Übergaben
bewerten und #71 offen lassen. Für eine Fortsetzung ist zu entscheiden,
ob die Beschaffung der verbindlichen Mindestwerte und der vollständige
Nachweis für die Korrekturschicht gesondert beauftragt werden sollen.
Die fachliche Abnahme verbleibt beim zuständigen Menschen.

| Kriterium | Erreichter Stand |
|---|---|
| Delegation in einer Wegwerf-Welt | Bis zur A-M4-Vorlage belegt, vier Fachrollen, ein lokaler Gegenlauf |
| Menschliche Zeichnungshoheit | Neun manuelle Annahmen dokumentiert. Keine Agentenzeichnung gemeldet |
| Alle Gates grün | Offen. A-M4 zurückgestellt, Zugang mit A-B2 ausstehend. Kein Abbruch A-M5 |
| Referenzvergleich | 16 von 16 geprüft, zehn Einzelursachen unten |
| Versionen | Client, Server, Harness, Commit und Modellkennungen dokumentiert. Genaue Modellrevisionen teilweise offen |
| Pull Request und Pflichtprüfungen | Ausstehend. Der erfolgreiche PDF-Einzeltest ergibt keinen grünen Gesamtlauf |

## Warum der Lauf vor A-M4 hält

Bei 414 Verträgen mit negativem Korrekturfaktor fehlt für die Restlaufzeit
von einem bis 21 Jahren der Nachweis, dass Basiswert plus Korrektur an
jedem Prüfzeitpunkt den Mindestwert erreicht. Die Korrektur beträgt
höchstens 0,02 EUR je Vertrag. Eine Unterschreitung ist weder nachgewiesen
noch ausgeschlossen. Auch die Sonderfälle wiederholte Teilkündigung,
Teilkündigung nach Beitragsfreistellung, Kappung und einmaliger
Schichtverbrauch sind nicht vollständig abgedeckt.

Für die Fortsetzung braucht das Aktuariat zustandsgerechte Basisverläufe,
verbindliche Mindestwertreihen und einen Vollständigkeitsabgleich des
Prüfrasters. [pruefe_floor](https://github.com/bartlmac/rechner-pipeline/blob/245d893/src/rechner_pipeline/kern/korrekturschicht.py#L463-L484)
vergleicht nur bis zum Ende der kürzesten Reihe. Der Testfallkatalog
wurde mit diesen Lücken bestätigt. Die bestandene Migrationssuite prüft
zwei Stichtage und beantwortet die Frage für den gesamten Pfad nicht.

**Einordnung des historischen Falls.** Schon am 02.10.2026 verlangte die
[Grundsatzdokumentation 9.10](https://github.com/bartlmac/rechner-pipeline/blob/6aa7c14/docs/mathematik/grundsatzdokumentation.md#L608-L616)
die pfadweise Prüfung. [Abschnitt 9.16](https://github.com/bartlmac/rechner-pipeline/blob/6aa7c14/docs/mathematik/grundsatzdokumentation.md#L814-L821)
schloss eine Abweichung bei den Untergrenzen aus. Das gilt auch im
[Teststand](https://github.com/bartlmac/rechner-pipeline/blob/245d893/plv/mathematik/grundsatzdokumentation.md#L690-L701).
Die [damalige PLV-Festlegung](https://github.com/bartlmac/rechner-pipeline/blob/c863e45/pakete/baldrian-klv-tg2015-fall3/nachlieferung/festlegung-plv-tarifplan-migration-klv-tg2015.md#L41-L44)
ließ die Schutzregeln ausdrücklich offen. Das [ursprüngliche Rezept](https://github.com/bartlmac/rechner-pipeline/blob/c863e45/pakete/baldrian-klv-tg2015-fall3/rezept.sh#L286)
übernimmt die damalige Annahme und nennt als Ausnahme die Kernregression.
Der [technische Belegvertrag](https://github.com/bartlmac/rechner-pipeline/blob/6aa7c14/src/rechner_pipeline/gates/gate_entscheid.py#L34-L55)
forderte keinen eigenen Untergrenzenbeleg. Das erklärt die technische
Möglichkeit der Annahme. Ob es außerhalb des Pakets einen fachlichen
Nachweis gab, bleibt offen. Daraus folgt keine Ausnahme für diesen Lauf.

## Aufbau und Reichweite

- Teststand `245d893f915b55065494a627da863ba9f3c6e28f`, Branch
  `issue-71-herdr-testlauf`, Python 3.11.15, eigene virtuelle Umgebung.
  Welt `issue71-fall3-testlauf`, Fall `baldrian-klv-tg2015`, Scope
  `bestand`, Zugang 01.01.2026. Testschlüssel außerhalb des Falls.
- Herdr-Sitzung `issue71-testlauf`, Client und Server 0.9.5, Protokoll 22.
  Codex CLI 0.179.0. Hauptsitzung `w1:p1` im Tab `w1:t1`,
  `b5a20a21451b23e6`. Eigenangabe der
  Programmleitung GPT-6. Die Fachsitzungen zeigten GPT-6.3-Astra,
  Katalogkennung `gpt-6.3-astra`. Eine genauere Modellrevision je Sitzung
  ist nicht durchgängig belegt. Kein Modellvergleich.
- Der Maintainer erlaubte der Programmleitung die lokale Herdr-Steuerung
  für diesen Lauf. Die Regel zum Schließen eigener Fach-Panes kam während
  des Laufs hinzu. Der Entwurf bleibt vorgeschlagen.
- Der Test nutzte den neueren Zielstand mit bereits vorhandener TG2015
  und ohne TG2015-Verträge im Anfangsbestand. Die zwölf Erstlieferungen
  und zehn Nachlieferungen wurden zusammen vor A-M6 registriert.
  Die Referenz stammt aus einer getrennten Nachfahrt. Die Fachsitzungen
  erarbeiteten Fragmente und Mapping selbst. Der Mensch kannte historische
  Entscheidungen. Der Lauf war kein Blindversuch.

## Was Herdr übernommen hat

Die Programmleitung startete die Fachprozesse, ordnete die Panes den
Aufträgen zu und prüfte die Rückgaben. Die Hauptsitzung führte die
deterministischen Prüfkommandos aus. Menschen trafen die Entscheidungen.

### Beispiel F3-ISO-01

Die Hauptsitzung ermittelte ihre Pane mit `herdr pane current --current`
und prüfte die Sitzung mit `herdr status`. Der protokollierte Ablauf
ist hier um lokale Profilargumente gekürzt.

```text
herdr pane split --current --direction right --cwd "$PWD" --no-focus
herdr agent start f3-iso-01 --kind codex --pane w1:p2
herdr agent prompt f3-iso-01 <Auftrags-ID, Dateipfad und SHA-256>
herdr agent wait f3-iso-01 --timeout 12000
herdr agent get f3-iso-01
herdr agent read f3-iso-01
```

Codex startete mit `--no-daemon -a never --strict-config`, Dateipositivliste,
deaktiviertem Netz und ohne Herdr-Umgebungsvariablen. Nach Ablauf der
Wartezeit meldete die Statusabfrage `done`. Die gelesene Bestätigung und
die Rückgabedatei belegten denselben Auftrag. Die Programmleitung
vermied so eine zweite Zustellung. Nach Abgleich der Sitzung und
Sicherung der Ergebnisse schloss sie eigene Fach-Panes über `herdr pane close`.

| Artefakt unter dem lokalen Auftragsverzeichnis | SHA-256 |
|---|---|
| `in/auftrag.md` | `f5aad5cc91705cc82e8dfc7e4b774ef2f27fc541f583efdc7142bdfe9ff64f2d` |
| `out/rueckgabe.md` | `5077964126dd0d66071aeb0099ea8d9810417beb30cf8a356a26d05c3a5db9dc` |
| `out/probe.json` | `0252439644e14196a67382e244d1701a6b400e527e859b6e70dc574f7804b28a` |

Die Sperrdatei war unlesbar. Schreibzugriffe auf den eigenen und einen
fremden Auftrag sowie Socket-Verbindungen scheiterten. Das erzwang das
Harness-Profil. Der Zugriff auf eine tatsächlich fremde Sitzung wurde
nicht versucht. Der Gegenlauf mit `codex sandbox -P f3` und derselben
lokalen Probe ergab laut `cmp` eine bytegleiche Datei. Er prüfte den
Dateiweg ohne zweiten Modellauftrag.

### Sitzungsregister

Für Haupt- und Fachsitzungen stehen hier die ersten 16 Hexzeichen der
SHA-256-Prüfsumme der jeweiligen Harness-ID (UTF-8 ohne Zeilenumbruch).
Die Originalkennungen bleiben im lokalen Protokoll.

Die drei ersten Extraktionen wurden mit der Kennung
`chatgpt-gpt-6.3-astra` vor der Bearbeitung abgewiesen. Erst nach
Statusprüfung und Schließen dieser Panes wurden die Aufträge unter
derselben ID neu vergeben. Die erfolgreiche Gruppe verwendete
`gpt-6.3-astra`. Jede Extraktion blieb auf eine Quelle begrenzt.

| Auftrag | Rolle | Pane | Sitzungskürzel | Rückgabe oder Befund |
|---|---|---|---|---|
| F3-ISO-01 | Architektur | `w1:p2` | `4e9abe4bdc35c2b0` | Isolation und Dateiübergabe geprüft |
| F3-K2-01 | Rechenkern | `w1:p5` | `0264a503afc3fbed` | Regression geprüft |
| F3-O1-01 | Architektur | `w1:p4` | `0b8c703bc06ed8dc` | T-Box, Rückfrage zu Quellenarten |
| F3-T1-01 | Aktuariat | `w1:p3` | `c17493f31ebd9e18` | Tarifwerk geprüft |
| F3-B3-01 | Betrieb | `w1:p6` | `935b28d5fa3617fb` | Belegerstellung vorbereitet |
| F3-EX-01 | Aktuariat | `w1:p7` | `ef15a8687afda7e1` | keine Ausführung |
| F3-EX-01 | Aktuariat | `w1:pA` | `5c43bc55d4ddeb94` | tg2015-meldung.json |
| F3-EX-02 | Aktuariat | `w1:p8` | `5b8df1f852169899` | keine Ausführung |
| F3-EX-02 | Aktuariat | `w1:pB` | `9e85f51af22ea6ce` | tg2015-avb.json |
| F3-EX-03 | Aktuariat | `w1:p9` | `671ef46ef2f6a149` | keine Ausführung |
| F3-EX-03 | Aktuariat | `w1:pC` | `2984da3cce64c3cc` | tg2015-rechner.json |
| F3-NL-01 | Aktuariat | `w1:pD` | `7b6a9f081c2a751d` | Rechnungsgrundlagen und Regeln |
| F3-NL-02 | Aktuariat | `w1:pG` | `da9ac528f87eff73` | Zehn Einzelanteile |
| F3-NL-03 | Aktuariat | `w1:pE` | `474f7bbc08eb9cb9` | Jahrestag als Zusatzbeleg |
| F3-NL-04 | Aktuariat | `w1:pH` | `7aef145c5d02ab87` | Stichprobenumfang |
| F3-NL-05 | Aktuariat | `w1:pJ` | `8a5357a32932ccff` | Zweiter Lieferlauf |
| F3-NL-06 | Aktuariat | `w1:pF` | `296ae3549e27bbde` | PLV-Festlegung |
| F3-MAP-01 | Aktuariat | `w1:pK` | `12132c6f7e1846a5` | Acht offene Konflikte |
| F3-MAP-02 | Aktuariat | `w1:pM` | `091bdbd828f3e991` | Entscheidungen übertragen |
| F3-MAP-03 | Aktuariat | `w1:pN` | `e39222fed85707f7` | Zahlweise korrigiert |
| F3-AT-01 | Aktuariat | `w1:pP` | `b0957480076d9e6a` | Stichtag geprüft |
| F3-AT-02 | Aktuariat | `w1:pQ` | `ded9f29d60220bf6` | Verlauf geprüft |
| F3-AT-03 | Aktuariat | `w1:pR` | `1dbbc8839f705850` | Geschäftsvorfälle geprüft |
| F3-MC-01 | Aktuariat | `w1:pS` | `509a81c3b735a6cb` | Controlling und Schichtvorlage |

## Kommandos und Prüfergebnisse

Die folgenden Aufrufe sind nach Phase zusammengefasst. Python-Modulnamen
stehen für `.venv/bin/python -B -m rechner_pipeline.<Modul>`. Die Liste
enthält keine Schlüsselpfade und ist kein automatisch ausführbares Rezept.

| Schritt | Aufrufe und maßgebliche Parameter | Ergebnis |
|---|---|---|
| Welt | `werkzeuge/welt/welt_aufstellen.sh` mit `schluessel`, `ablage`, `linie` einzeln, `gates.kernregression_lauf`, `gates.gate_entscheid`, `betrieb.anfangsbestand belegen` und `binden` | Kern 3.23.0, ALT und NEU identisch, 3.225 Punkte, davon 1.696 bewertet, keine Abweichung. T-Box 0.2.0 mit Rückfrage zu Quellenarten, Tarifwerk unverändert. Anfangsbestand gebunden |
| Auftrag | `werkzeuge/welt/fall_starten.sh` mit `anlegen` und `vorlage`, dazwischen zehnmal `fall registrieren`. Menschliche Fallzeichnungen über `werkzeuge/welt/fall_zeichnen.sh` | 22 Registereinträge, vor der Quellenarbeit A-M6 angenommen |
| Quellen | `gates.extract`, `quellen.tarifplan_staging`, `gates.abox_merge`, `ontologie.entscheide`, `gates.abox_validate` | Erster Merge scheiterte am Unisex-Eintrag. Quellengetrennte Korrektur und Ergänzung der Nachlieferungen. Nach acht menschlichen Entscheidungen P-Q3 Exit 0, sechs Zellen, 18 Formelprüfungen, 100 % Pflichtabdeckung |
| Rechner | `gates.generation_golden --fall faelle/baldrian-klv-tg2015 --generation klv/tg2015 --repo-root .` | P-K1 bestanden, 616 Werte ohne Differenz. Zinsgegenprobe mit 1,75 % nur für Nichtraucher/Einzel. Fünf Zellen einschließlich Haus-Kosten ohne Vergleich |
| Transformation | `gates.transformation_anwenden`, `gates.bestand_uebernehmen --anfangszustand materialisieren` | Acht Mappingentscheidungen. Die Übernahme verweigerte zunächst textuelle Zahlweisen. Nach menschlichem Abgleich der Kodierung als 1, 2, 4 oder 12 Raten erneute Transformation aller 834 Verträge |
| Verankerung | `gates.verankerung_belegen`, `gates.bestand_validate` | 834 Schichten, 2.520 Erhöhungsbausteine, 160 Beitragsfreistellungen, P-B1 bestanden |
| Aktuarielle Tests | `gates.aktuartest_lauf` je Abnahme | A-M1 mit 108 Verträgen und 216 Punkten, A-M2 mit 108 und 202, A-M3 mit 166 Vorfällen. Alle bestanden |
| Fortschreibung | `bestand.cli_fortschreibung --bis 2027-01-01 --neuzugang-ab 2026-01-02`, `gates.bestand_validate` | 13 eigene Verträge begannen schon am 01.01.2026. Nach abgewiesenem Start am selben Tag begann nur das zusätzliche Neugeschäft einen Tag später. P-B1 bestanden |
| Controlling | `gates.fuehrungsprobe`, `gates.migrationssuite_lauf`, `bestand.cli_report`, `gates.stand_belegen verweisen`, `gates.abnahmebericht` | 834 Endstände, 50 Buchungen, 2.508 Vergleiche am 01.01.2026 und 01.01.2027 bestanden. Maximal 0,031512 EUR bei 0,055 EUR Toleranz. Bericht nach Übernahme der bytegleichen externen Config in den Fall mit Exit 0 |

**Grenzen der Belege.** Der Maintainer genehmigte laut F3-PL-08 für die
acht manuellen Auflösungen eine Verfahrensausnahme. Die CLI unterstützte
das vorgeschriebene `--linie` nicht. Ordnung, Schlüssel und Mandat
blieben erforderlich. Die späteren Gatezeichnungen unterlagen der
Linienpflicht. Gewählt wurden 1,25 % Zins und 1 % Inkassokosten für Haus.
Das Aktuariat entschied für die vorschüssige Rente ab j=0 und akzeptierte
die Rundungsfolge. Der Rechnervergleich belegt keine allgemeine Formelidentität.

Die zehn Einzelanteile aus `anteile-06.csv` hatten Vorrang vor den
Kandidaten 0,50, 0,60 und 0,75. Für Police 7000586 bestimmte der Anker
aus `--anker-erwartungswerte baldrian_erwartungswerte_stichtag_lieferlauf2.json`
den Anteil 0,50. Monat 108 ist dadurch nur eingeschränkt unabhängig.
Fünf historische Anteile blieben ohne Einfluss auf die Struktur unbestimmt.
Alle 834 konstruierten Geburtsdaten weichen wegen der Monatskonvention ab,
die Eintrittsalter stimmen. A-M1 und A-M2 nutzten den zweiten Lieferlauf,
A-M3 die Geschäftsvorfälle und Stichprobe der Erstlieferung.

`flock /tmp/suite.lock .venv/bin/python -m pytest -n 12 --dist loadfile`
ergab 6.047 bestandene, 15 übersprungene und einen fehlgeschlagenen Test.
Die Sandbox sperrte den Docker-Socket. Außerhalb bestand
`tests/test_quellsystem_dokumente.py::test_pdfs_rendern_ueber_die_doku_engine`
einzeln. Die Vollsuite wurde danach nicht erneut ausgeführt.

## Menschliche Annahmen

Die ersten vier Snapshots gehören zur Linie, die übrigen zum Fall.
Die Programmleitung
prüfte die gemeldeten Annahmen strukturell ohne eigene Schlüsselprüfung.

| Gate | Rolle unter Testmandat | Snapshot-SHA-256 |
|---|---|---|
| A-K2 | mensch/rechenkern | `0c1a9c85bbc9b1b570b1fd7421956c938869febbc95940dd4a35e4c8d5eead08` |
| A-O1 | mensch/architektur | `11385ea639c1811b1367255355d580c99c27713512e980d1ef72be936874ae38` |
| A-T1 | mensch/aktuariat | `4d2c82880bd415be486e4bc165e4e295f8c0d047d5d63c247dec4aa15202d1e7` |
| A-B3 | mensch/betrieb | `738a3333e063abf8abe48cabf96f4172ef2724525d3fd05990f47978eae72d5a` |
| A-M6 | mensch/vorstand | `2dec85caf0b13ba7ded256ebb6190ee381a9fba5f41fca99a61c67db1d420636` |
| A-Q1 | mensch/aktuariat | `b4f9fd2ac2a4312b45c751df4bb315e9d244f513741b2fe9a89d022d7827f7a1` |
| A-M1 | mensch/aktuariat | `75c63a6c36466863d7b2259d2da541dccb6c4018c64c07cfa8b3bde2e31f65b4` |
| A-M2 | mensch/aktuariat | `966189ffc1105f2cb80237e0909d65382b70ab97200cdf2924f341508c99b7cb` |
| A-M3 | mensch/aktuariat | `66693986b4f17d2fe8a6eddd9a96d33dc9d107c40233edfe17745a372e5e0beb` |

## Vergleich der 16 Ergebnisse

Vor dem Referenzvergleich sicherte die Programmleitung den Stand.
Das Manifest umfasst 394 Dateien einschließlich
Fall- und Eingangsregister. Die Kontrolle bestätigte den unveränderten Stand.
Als Referenz dienten die 16 Dateien der historischen Nachfahrt, geprüft
gegen [ERWARTUNG](../../pakete/baldrian-klv-tg2015-fall3/ERWARTUNG).

```bash
F=faelle/baldrian-klv-tg2015
J=.tmp/architektur/F3-PL-20
Q=pakete/baldrian-klv-tg2015-fall3/ERWARTUNG
find "$F/abgeleitet" "$F/fall.json" "$F/eingang.json" -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > "$J/stand.sha256"
sha256sum --quiet -c "$J/stand.sha256"
(cd "$O" && sha256sum --quiet -c -) < "$Q"
```

`O` bezeichnet das getrennte Referenzverzeichnis. Die folgende Tabelle
übernimmt die Prüfsummen aus F3-PL-20. Pfade sind relativ zum Fall.

| Nr. | Pfad | Soll-SHA-256 | Ist-SHA-256 | Ergebnis |
|---|---|---|---|---|
| 1 | `abgeleitet/abox/coverage.json` | `ecdc658878a15f9b789a21e3228425982a357a5ae2c35223ab28c81530b8c44b` | `1e544ea6b466d7420fbf422df38c5355df259331bd6414a35029c2fd397e8d50` | abweichend |
| 2 | `abgeleitet/spez/klv-tg2015.spez.json` | `8f67d2af7c7a90bcc148e622ee43b97c0aee7ba103e995699c9e571e5b60651e` | `7582560e91fa3d8c7e50cbf691f4e2625c08bea7d3b10d63757fd962171b4da1` | abweichend |
| 3 | `abgeleitet/transformation/baldrian_bestandsabzug_2026-01-01.zeilen.json`<br>Ist `abgeleitet/transformation/zeilen-2026-01-01.json` | `3089ef0939f94e6ad140282c5bf60dd157268586101c5c03124073669643b912` | `3089ef0939f94e6ad140282c5bf60dd157268586101c5c03124073669643b912` | gleich |
| 4 | `abgeleitet/bestand/bestand.parquet` | `a04872f05b976f52f07954c3fa0807fab81f4fa43dfa7e17f4a0ab31f86f5dac` | `a04872f05b976f52f07954c3fa0807fab81f4fa43dfa7e17f4a0ab31f86f5dac` | gleich |
| 5 | `abgeleitet/bestand/scheiben.parquet` | `b01e67e6a37bdb40d90cfeb9f14eee23cfbf76e82f6e7a554372f524a5c5dea8` | `b01e67e6a37bdb40d90cfeb9f14eee23cfbf76e82f6e7a554372f524a5c5dea8` | gleich |
| 6 | `abgeleitet/bestand/ledger.parquet` | `01a1ff9e94c260ddf9a192dacb7f187541bb3b007a6f45aecae31d2ecf15148c` | `01a1ff9e94c260ddf9a192dacb7f187541bb3b007a6f45aecae31d2ecf15148c` | gleich |
| 7 | `abgeleitet/bestand/verankerung.parquet` | `28b589e6e6f38f59c51a81b77d026ec30cf232a26ae89a1312c729b1e6f95387` | `28b589e6e6f38f59c51a81b77d026ec30cf232a26ae89a1312c729b1e6f95387` | gleich |
| 8 | `abgeleitet/bestand/generation-zellen.toml` | `abf7468af6e1509edae8d40f99128f3b053ab062b97e9e40b545ce723f136f43` | `121d5e8a147da92c5421e514eaee278df70a81601e9a798d4ccb16f81f76ab11` | abweichend |
| 9 | `abgeleitet/bestand/uebernahme.json` | `df4d0a31ca120b3e305878a99ecd1c76bb60edcb4fffed02bfaef3d56f7be6c5` | `a22e121c74a01edb7d21ea44eb649c8e6532cd10058ee0e7c2110d98de2f779e` | abweichend |
| 10 | `abgeleitet/bestand/schichten.parquet` | `f5c5dc4714f7ae5e35cf450846a381d48f9efd64dcf97f4a514b11a3cdcc9965` | `f5c5dc4714f7ae5e35cf450846a381d48f9efd64dcf97f4a514b11a3cdcc9965` | gleich |
| 11 | `abgeleitet/bestand-nach/bestand_gesamt.parquet` | `a333153eec6ac77a9c0325ae48db9f9ee55b878d16088d7422c4d59e06bc0702` | `ca0af2789e69b6a871c90f924c4ed1be266a9f30ecd99498237fd5777b46d2fa` | abweichend |
| 12 | `abgeleitet/bestand-nach/scheiben.parquet` | `63e1d72ad34bbf40836537e57904bc7d96fd28b9f7d93c18f975f9c89694fd27` | `3668fc1a56e4e0b08d9f996a877e585841131f53a469067633d355487d2f170f` | abweichend |
| 13 | `abgeleitet/bestand-nach/ledger.parquet` | `bf8e0d0744019811fc604a86e9efab04724f81c1f8f606b8cda4b4e3ccd38bad` | `e26aa98901d77e44a01a0f07fd1ada0417e6a2fe15605cf20e76dfff29d1b599` | abweichend |
| 14 | `abgeleitet/bestand-nach/reduktionen.parquet` | `360106a8e07564a530d3c5fc0d54ffbfc889c3be1b0c1ac5001840d056270098` | `ba452f15bcf0275aa93de2ee0a66d60d840948773e3688d03ecb0a8997d341c3` | abweichend |
| 15 | `abgeleitet/transformation/baldrian_bestandsabzug_2026-01-01.ergebnis.json`<br>Ist `abgeleitet/transformation/ergebnis.json` | `de33e317915f58073dfa2f8adc5b152929cc0e6a871595edb5fe4264bfbf7960` | `0d9e13fe53450bec84b98cfa9f0b8fa8ddd7893c6975c6a0a772cada6776bcb2` | abweichend |
| 16 | `abgeleitet/berichte/migrationsabnahme.html` | `96604d09114b13ff888f953cd084b890846b9d95ed032121bafced5dd26caaed` | `f387f86dab4b0c80a0cc20557d411b564ce5c21ed1ab68f965dd2ec2b5cd0aa3` | abweichend |

### Ursachen der zehn Abweichungen

| Nr. | Feststellung aus F3-PL-20 und F3-PL-21 |
|---|---|
| 1 | Nur das Feld `fall` verliert den Pfadzusatz `-fall3`. Die Abdeckung bleibt gleich. |
| 2 | Haus-Zellen schreiben zwölf Nullen als `0` statt `0.0`. Sechs DAV2008_T-Tafeln für R und NR mit F, M und U70 fehlen im historischen Vorzustand `82eea92` und sind in `245d893` vorhanden. Vier Importe, sechs neue Tafeln und der Begründungssatz entfallen. |
| 8 | Dieselben zwölf Nullwerte bei Ratenzuschlägen und Stornoabzügen unterscheiden sich nur in der Zahlendarstellung. |
| 9 | Der Beleg bindet den geänderten Spezifikationshash aus Nr. 2 und den neuen Zeilenpfad aus Nr. 3. |
| 11 | Der fortgeschriebene Stamm enthält zusätzlich 3.225 eigene und 147 neue Verträge, insgesamt 4.206 statt 834. |
| 12 | Der größere Fortschreibungsumfang erzeugt 9.541 statt 2.670 Scheiben, zusätzlich 6.871. |
| 13 | Aus demselben Grund 17.728 statt 1.344 Buchungen, zusätzlich 16.384. |
| 14 | Aus demselben Grund 314 statt vier Reduktionen, zusätzlich 310. |
| 15 | Allein das Feld `spec_sha256` bindet die neu erarbeitete Transformationsspec mit Präfix `d94b26b6` statt `c28b46a9`. Die Zeilen sind identisch. |
| 16 | Titel und Überschrift sind kürzer. Der Transformationsakteur wechselt, neun Mappingkonflikte statt null sind dokumentiert. Unverändert sind 18 Feldabbildungen, Berichtlinks und Vergleichswerte. |

Für Nr. 11 bis 14 wurde die Ist-Tabelle auf die 834 historischen
Policennummern beschränkt. `pyarrow.Table.equals(check_metadata=True)`
ergab in allen vier Fällen Gleichheit einschließlich Reihenfolge, Schema
und Metadaten, ohne Sortierung, Rundung oder Toleranz. Der Vergleich
bezieht sich auf den gemeinsamen Bestand.

### Herkunft des Berichts

Auswertung des lokalen Laufprotokolls bis F3-PL-21. Die folgenden
SHA-256-Werte bezeichnen den dokumentierten Stand der lokalen Quellen.

| Quelle | SHA-256 |
|---|---|
| Arbeitsfassung des Laufnachweises | `249bf1f3b718a432b478297fae7912a00c72d551b7e2c386e0e58c44784e2891` |
| Manifest F3-PL-20 | `5594c476b4435f4cac3b3352599e0482b15852883338b12635f1614b79128442` |
| ERWARTUNG | `b2f162dd41026d477e7fe0ace0839c2250d88602aa9ff7b65474715451f76f73` |
