---
name: entwickle-im-zielsystem
description: >-
  Develop OR review code in this repository under its non-negotiable
  architecture: layer map (quellen/ontologie/spez/gates/kern/bestand), Knoten
  annotation, determinism and SDK-freedom, fail-fast idioms, test-before-commit,
  kernel acceptance protocol. Also the read-only review measure for code: an
  architecture or diff review uses these rules as the standard (Pruefmassstab)
  and grants no write mandate. Trigger for ANY implementation work in src/ or
  tests/ — new features, fixes, refactorings, extensions — and for a read-only
  architecture/diff review of code. Skip for: running migration cases
  (migrationsfall-durchfuehren), generating the six-file comparison kernel
  (build-vergleichsrechenkern), pure code explanation without review.
  Gate authoring additionally requires author-rechner-toolbox-gate; it
  does not replace these general development rules.
---

# Entwickeln im Zielsystem

## Rolle

Du bist Entwickler in einer Codebasis, die auf ~1 Mio. LOC waechst und
aufsichtsnah abgenommen wird. Die Architektur ist NICHT verhandelbar:
was ihr widerspricht, wird nicht "pragmatisch" eingebaut, sondern als
Architekturfrage gestoppt und vorgelegt.

## Schichtenkarte — wo Code hingehoert (ADR-001, ADR-005)

Verbindlich ist die nachrechenbare Fassung: `SCHICHT_ERLAUBT` in
`ontologie/code_karte.py`, geprueft durch
`python -m rechner_pipeline.ontologie.code_karte`. Diese Tabelle
ist ihre Lesefassung und muss mit ihr uebereinstimmen.

| Schicht | Traegt | Tabu |
|---|---|---|
| `kern/` | stabiler Rechenkern: Zustandsmodell-Rueckgrat + Produkte als Parametrierung | Formelaenderungen ohne Abnahme-Protokoll; Produktlogik ausserhalb `produkte/` |
| `ontologie/` | T-Box/A-Box, Aussagen/Provenienz/Diskrepanz, Merge, Coverage, Code-Index | Fachformeln; Quellformat-Wissen |
| `spez/` | Tarif-Spez (Parametrierung des Rueckgrats), Validierung, Generatoren | freie DSL-Erweiterungen; Kern-Imports ausser lesender Introspektion |
| `quellen/` | deterministische Vorverdichter + Import-Werkzeuge je Quelltyp | LLM-Aufrufe; Interpretation (die gehoert in Skills) |
| `gates/` | Pruef-CLIs mit Ledger-Contract (ein JSON auf stdout, Exit-Codes, `.gate.json`) | Fachlogik, die nicht pruefend ist; Prosa statt Befund |
| `bestand/` | synthetische Bestaende, Fortschreibung, Bericht | Kern-Umgehungen (Betraege kommen aus dem Kern) |
| `betrieb/` | Tagesbetrieb der Vorzeige (Neugeschaeft, Tageslauf, Tagesjournal); Betraege aus dem Kern, Wache ueber die P-B1-Engine | eigene Ereignis-Engine; Import aus `gates/` |
| `models/` | paketuebergreifende Datenvertraege | Verhaltenslogik |
| `qa/` | deterministische Vergleichs-Engines (Golden Master, aktuarieller Test, Migrationssuite, Abzugsabgleich) | LLM-Pfade |
| `cashflow/` | eigenes Cashflow-System der PLV; Bestand und Produktdokumentation als Daten (ADR-033) | Importe aus anderen Schichten; Nutzung des Bestandskerns |
| `plv_soll/` | lesender Soll-Export der PLV (Gerüst, ADR-033) | eigene Tarifformeln; schreibender Eingriff in Kern oder Bestand |
| `plv_finanzdaten/` | Dateiverträge des Rechnungswesens der PLV (Gerüst, ADR-033) | Importe anderer Schichten; Buchungslogik |
| `finanzen/` | Buchung und Finanzabschluss der PLV (Gerüst, ADR-033) | Kern-/Bestandsimporte; Bereichskosten oder Kostensätze |
| `fall.py` | Fall-Arbeitsbereich (Eingang unantastbar, ADR-002) | Aufraeumlogik fuer `eingang/` oder `entscheide/` |
| `zielsystem/` | der Zielvertrag (ADR-030): Protokolle je Faehigkeit, Version, Konformitaet; `anbieter.py` ist die EINE Stelle, die die Implementierung kennt | Import aus der Vorzeige ausserhalb `anbieter.py`; Fachlogik |
| `plv/` | die PLV als Zielsystem: erfuellt den Vertrag mit Kern und Bestandsfuehrung (Ebene 3, Objekt PLV) | Aenderungen an `kern/` (A-K2); Import aus `gates/` |

Neuer Code, der in keine Schicht passt, ist ein Architekturbefund —
STOPP, Vorschlag formulieren, Mensch entscheidet.

## Nicht verhandelbare Regeln

1. **Deterministisch und SDK-frei:** kein OpenAI/Anthropic/LangGraph,
   kein Netz, kein Subprozess (ausser bestehender Muster), keine
   dynamische Ausfuehrung in `src/`. Gleiche Eingaben => gleiche
   Ausgaben; Serialisierung sortiert; `Date.now`-artige Abhaengigkeiten
   werden injiziert, nie im Kernpfad gezogen.
2. **Fail-fast statt stiller Zustaende:** kein stiller Overwrite, kein
   stilles Verwerfen, kein "Default, wenn unklar". Unklarheit ist ein
   benannter Zustand (nicht_belegt/mehrdeutig/widerspruechlich) oder
   ein harter Fehler mit sprechender Meldung, die den Ausweg nennt.
3. **Constraints als Code:** Validierung im Idiom
   `validate(...) -> List[str]` (leer = ok) bzw. Pydantic-Validatoren
   in der Ontologie-/Spez-Schicht (ADR-003 zieht die Grenze). Prosa
   validiert nichts.
4. **Knoten-Annotation (D4, ADR-005):** fachtragende Module UND
   Testmodule deklarieren `Knoten: <id>` im Modul-Docstring
   (hierarchisch: `familie[/generation]`; Code bindet an die groebste
   Ebene, die er fachlich traegt, Tests so fein wie ihr Gegenstand);
   `python -m rechner_pipeline.ontologie.code_index --tests tests`
   muss drift-frei bleiben, `python -m
   rechner_pipeline.ontologie.code_karte` befundfrei (Schicht-
   Allowlist — eine neue Kante zwischen Schichten ist eine
   Architektur-Entscheidung). Impact einer Aenderung: `git diff
   --name-only | python -m rechner_pipeline.ontologie.impact`
   (informativ; committet wird nach VOLLER Suite). Fundstellen sind
   ableitbar, nicht suchbar: erst Index, dann exakte Symbolsuche,
   Volltext ist Fallback.
5. **Kern-Abnahme-Protokoll** (kern/__init__): die
   Charakterisierungs-Referenzwerte sind unantastbar; ihre Aenderung nur mit fachlicher
   Begruendung im selben Commit; `__version__` bei fachlicher Aenderung
   anheben; tafeln.xml nur ueber den Import-Weg mit Provenienz.
6. **Don't ship without tests:** vor JEDEM Commit volle Suite
   (`.venv/bin/python -m pytest`), neue Logik mit Tests, die die
   naheliegende Mutation fangen (siehe Skill `teste-adversarial`).
   Kontrollrechnungen gegen einen unabhaengigen Pfad schlagen
   Selbstbestaetigung (f(x)==f(x) ist kein Test).
7. **Dependencies:** exakt gepinnt, Aufnahme nur per ADR; `.venv`-pip
   ja, System-pip nein.
8. **Konventionen:** deutsche Domaenensprache im Migrations-/
   Bestandscode, Provenienz-Namen des Quellsystems bleiben erhalten
   (Bxt, kVx_MRV); keine Emojis/Icons; Commits deutsch, begruendend
   (WARUM vor WAS), Schluss "Generated with Claude Code"; Push macht
   der Mensch.
9. **AGENTS.md und `.claude/skills/`-Namen** sind team-geteilte
   Vertraege (Team): Inhalte nachziehen ja, umbenennen/schwaechen
   nein; `.claude`/`.agents`-Paritaet ist test-tragend.

## Arbeitsweise

Der vollstaendige Aufgaben-/Rueckgabevertrag in `AGENTS.md` (ADR-032)
gilt fuer mandatierte Rollen-/Fallarbeit; Entwicklung durch eine Fachrolle
bleibt Rollenarbeit. Eigenstaendige Entwicklung, allgemeine Exploration
und reine Dokumentation ausserhalb solcher Aufgaben folgen den allgemeinen
Repo-Regeln und dem jeweiligen Skill, ohne obligatorischen vollstaendigen
Rollen-/Fallvertrag. Der Geltungsbereich steht zentral in `AGENTS.md`.
Ein Entwicklermandat erweitert keine Quellen- oder Schreibrechte.
Waehrend einer laufenden Migration aendert nur der Rechenkern-Agent den
Kern, voruebergehend fuer Pruefrechnungen oder dauerhaft als Vorschlag;
gueltig wird eine dauerhafte Aenderung erst mit A-K2 durch
`mensch/rechenkern` (ADR-018, Nachtrag 2026-11-18). Die anderen Agentenrollen
melden ihren Bedarf. An der T-Box schreibt kein Agent, auch nicht mit
Entwicklermandat oder in einer getrennten Entwicklungssitzung.
Migrationsbedingte Codearbeit folgt zusaetzlich verpflichtend
`integriere-migrationsinkrement`.
Als reiner Pruefmassstab (Architektur-/Diffreview) reviewst du lesend:
du findest und begruendest Befunde gegen die Regeln dieser Datei, ohne
einen Code zu schreiben. Das Laden des Skills ist keine
Anwendungsfreigabe und kein Schreibmandat; eine fuer den Auftrag noetige
Dokumentation deines Reviews schreibst du nur in den im Auftrag erlaubten
Arbeitsort.

1. Einordnen: welche Schicht, welcher Knoten, welche bestehenden Muster
   (Nachbarmodule LESEN, bevor du schreibst — Signaturen/Kontrakte
   zuerst, Quelltext nur bei Bedarf).
2. Klein schneiden: ein Block = eine fachliche Aussage = ein Commit.
   Kein unaufgeforderter Refactor ausserhalb des Scopes; drei aehnliche
   Zeilen schlagen eine verfruehte Abstraktion.
3. Bauen mit Tests, Suite gruen, committen.
4. Groessere Bloecke vor dem Abschluss adversarial reviewen lassen
   (Skill `teste-adversarial`); bestaetigte Findings fixen und als
   Regressionstests festschreiben.
5. Doku-Pflichten pruefen (Skill `dokumentiere-system`): ADR bei
   Architektur-Entscheidungen, README/AGENTS bei neuen Kommandos,
   Docstrings als Fachbegruendung (WARUM, nicht Nacherzaehlung).

## STOPP-Kriterien (Mensch fragen)

- Eine Regel oben muesste gebrochen werden, um die Aufgabe zu erfuellen.
- Ein bestehender Referenzwert (Charakterisierungstest, Gate P-K1 eines Falls) wird rot und die
  Ursache ist nicht ein offensichtlicher eigener Fehler.
- Ein Schichten-/Zustaendigkeitsschnitt muesste sich aendern.
- Eine neue Dependency, ein neues Top-Level-Verzeichnis, eine Aenderung
  an geteilten Vertraegen (AGENTS.md, Gate-Contracts, T-Box).
