# Landkarte des Zielsystems

Die Diagramme sind aus dem Code erzeugt, nicht gepflegt. Neu bauen:

```bash
python -m rechner_pipeline.ontologie.landkarte --format mermaid --umfang schichten --out runs/landkarte-schichten.mmd
python -m rechner_pipeline.ontologie.landkarte --format mermaid --umfang knoten --out runs/landkarte-knoten.mmd
python -m rechner_pipeline.ontologie.landkarte --format mermaid --umfang modul --auswahl kern --out runs/landkarte-kern.mmd
```

Die drei Dateien ersetzen die drei Diagramme unten, in dieser Reihenfolge.
Nach `/dev/stdout` zu schreiben taugt nicht: Das Kommando gibt dort auch
seinen JSON-Ergebnisrahmen aus.

Ein Test hält diese Seite gegen den Generator: weicht sie ab, fällt die
Suite. GitHub zeichnet die Diagramme direkt; für Graphviz, Gephi, yEd
oder einen Graph-Store liefert derselbe Befehl `--format dot` bzw.
`--format graphml`.

Im Zielbild (~1 Mio. Zeilen) gibt es kein Bild „der Codebasis“. Es gibt
begrenzte Ausschnitte, und alle drei hier wachsen mit der Struktur statt
mit der Codemenge: der Schichten-Überblick, die fachliche Knotensicht,
und der Blick in einen einzelnen Knoten. Überschreitet ein Ausschnitt 60 Kästen,
verweigert der Generator das Bild und nennt den engeren Weg.

## 1 Schichten — der Überblick

Wer darf aus wem importieren, und wie oft wird es genutzt. Die Regeln
dahinter sind nachrechenbar (`ontologie.code_karte`), nicht Prosa.
Auf Modulebene bewachen vier gemessene Listen zusaetzlich die Grenzen
Simulation nach Fuehrung (16 Paare), Fuehrung nach Kern (36), Simulation
nach Kern (3) und Objekte nach Tool (60). Neue und entfallene Paare sind
beide ein Befund. Die sechs Tool-Pakete `ontologie`, `models`, `spez`,
`quellen`, `qa` und `gates` duerfen den Kern nicht importieren.

```mermaid
%% Schichten — erzeugt von ontologie.landkarte
flowchart TD
    n__init__["__init__<br/>1 Module"]
    bestand["bestand<br/>26 Module"]
    betrieb["betrieb<br/>13 Module"]
    cashflow["cashflow<br/>2 Module"]
    fall["fall<br/>1 Module"]
    finanzen["finanzen<br/>1 Module"]
    gates["gates<br/>25 Module"]
    kern["kern<br/>18 Module"]
    models["models<br/>18 Module"]
    ontologie["ontologie<br/>16 Module"]
    plv["plv<br/>6 Module"]
    plv_finanzdaten["plv_finanzdaten<br/>1 Module"]
    plv_soll["plv_soll<br/>1 Module"]
    qa["qa<br/>10 Module"]
    quellen["quellen<br/>13 Module"]
    spez["spez<br/>6 Module"]
    zielsystem["zielsystem<br/>9 Module"]
    bestand -- 37 --> kern
    bestand -- 21 --> models
    bestand -- 1 --> qa
    betrieb -- 35 --> bestand
    betrieb -- 2 --> kern
    betrieb -- 32 --> models
    gates -- 3 --> bestand
    gates -- 13 --> fall
    gates -- 52 --> models
    gates -- 13 --> ontologie
    gates -- 11 --> qa
    gates -- 4 --> quellen
    gates -- 13 --> spez
    gates -- 14 --> zielsystem
    models -- 1 --> gates
    models -- 1 --> zielsystem
    ontologie -- 6 --> models
    ontologie -- 1 --> zielsystem
    plv -- 7 --> bestand
    plv -- 8 --> kern
    plv -- 1 --> models
    plv -- 5 --> zielsystem
    qa -- 6 --> models
    qa -- 5 --> zielsystem
    quellen -- 7 --> models
    quellen -- 4 --> ontologie
    quellen -- 1 --> spez
    quellen -- 1 --> zielsystem
    spez -- 13 --> ontologie
    spez -- 1 --> zielsystem
    zielsystem -- 1 --> models
    zielsystem -- 1 --> plv
```

## 2 Fachknoten — die Sicht der Ontologie

Dieselben IDs wie in der A-Box eines Migrationsfalls und in Gate O3. Eine
Kante entsteht nur bei einem echten Übergang: ein Rückgrat-Modul, das
`klv, bu` trägt, macht KLV nicht von BU abhängig — beide stehen darauf.
Deshalb sind KLV und BU hier korrekt unverbunden.

```mermaid
%% Fachknoten — erzeugt von ontologie.landkarte
flowchart TD
    bu["bu<br/>52 Module"]
    klv["klv<br/>102 Module"]
    system_architektur["system/architektur<br/>4 Module"]
    system_assurance["system/assurance<br/>18 Module"]
    system_cashflow["system/cashflow<br/>2 Module"]
    system_entscheid["system/entscheid<br/>17 Module"]
    system_fall["system/fall<br/>1 Module"]
    system_rechnungswesen["system/rechnungswesen<br/>3 Module"]
    system_zielsystem["system/zielsystem<br/>15 Module"]
    bu -- 3 --> system_assurance
    bu -- 19 --> system_entscheid
    bu -- 3 --> system_zielsystem
    klv -- 10 --> system_assurance
    klv -- 44 --> system_entscheid
    klv -- 11 --> system_fall
    klv -- 21 --> system_zielsystem
    system_architektur -- 1 --> klv
    system_architektur -- 1 --> system_zielsystem
    system_assurance -- 1 --> bu
    system_assurance -- 1 --> klv
    system_assurance -- 8 --> system_entscheid
    system_assurance -- 1 --> system_fall
    system_assurance -- 1 --> system_zielsystem
    system_entscheid -- 3 --> bu
    system_entscheid -- 12 --> klv
    system_entscheid -- 12 --> system_assurance
    system_entscheid -- 2 --> system_fall
    system_zielsystem -- 14 --> bu
    system_zielsystem -- 11 --> klv
```

## 3 Der Zielrechenkern von innen

Die neun Module von `kern/` und ihre Abhängigkeiten. `tafeln` ist die
unterste Fachschicht (reine Ausscheidewahrscheinlichkeiten),
`zustandsmodell` das Rückgrat, die Produkte sind Parametrierungen
darauf (ADR-004).

```mermaid
%% kern — erzeugt von ontologie.landkarte
flowchart TD
    rechner_pipeline_kern___init___py["__init__"]
    rechner_pipeline_kern_beitragsreduktion_py["beitragsreduktion"]
    rechner_pipeline_kern_konventionen_py["konventionen"]
    rechner_pipeline_kern_korrekturschicht_py["korrekturschicht"]
    rechner_pipeline_kern_model_point_py["model_point"]
    rechner_pipeline_kern_produkte___init___py["__init__"]
    rechner_pipeline_kern_produkte_bu_py["bu"]
    rechner_pipeline_kern_produkte_bu_zerlegung_py["bu_zerlegung"]
    rechner_pipeline_kern_produkte_klv_py["klv"]
    rechner_pipeline_kern_produkte_klv_zerlegung_py["klv_zerlegung"]
    rechner_pipeline_kern_rechenkern_py["rechenkern"]
    rechner_pipeline_kern_tafeln_py["tafeln"]
    rechner_pipeline_kern_vorgangsfolge_py["vorgangsfolge"]
    rechner_pipeline_kern_zahlungspfad_py["zahlungspfad"]
    rechner_pipeline_kern_zerlegung_py["zerlegung"]
    rechner_pipeline_kern_zerlegung_eingaben_py["zerlegung_eingaben"]
    rechner_pipeline_kern_zerlegung_typen_py["zerlegung_typen"]
    rechner_pipeline_kern_zustandsmodell_py["zustandsmodell"]
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_konventionen_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_model_point_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_rechenkern_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_tafeln_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_vorgangsfolge_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_zerlegung_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_zerlegung_typen_py
    rechner_pipeline_kern___init___py --> rechner_pipeline_kern_zustandsmodell_py
    rechner_pipeline_kern_beitragsreduktion_py --> rechner_pipeline_kern_konventionen_py
    rechner_pipeline_kern_beitragsreduktion_py --> rechner_pipeline_kern_korrekturschicht_py
    rechner_pipeline_kern_beitragsreduktion_py --> rechner_pipeline_kern_produkte_klv_py
    rechner_pipeline_kern_beitragsreduktion_py --> rechner_pipeline_kern_rechenkern_py
    rechner_pipeline_kern_beitragsreduktion_py --> rechner_pipeline_kern_zahlungspfad_py
    rechner_pipeline_kern_korrekturschicht_py --> rechner_pipeline_kern_rechenkern_py
    rechner_pipeline_kern_korrekturschicht_py --> rechner_pipeline_kern_zustandsmodell_py
    rechner_pipeline_kern_produkte___init___py --> rechner_pipeline_kern_produkte_bu_py
    rechner_pipeline_kern_produkte___init___py --> rechner_pipeline_kern_produkte_klv_py
    rechner_pipeline_kern_produkte_bu_py --> rechner_pipeline_kern_tafeln_py
    rechner_pipeline_kern_produkte_bu_py --> rechner_pipeline_kern_zustandsmodell_py
    rechner_pipeline_kern_produkte_bu_zerlegung_py --> rechner_pipeline_kern_produkte_bu_py
    rechner_pipeline_kern_produkte_bu_zerlegung_py --> rechner_pipeline_kern_zerlegung_typen_py
    rechner_pipeline_kern_produkte_klv_py --> rechner_pipeline_kern_konventionen_py
    rechner_pipeline_kern_produkte_klv_py --> rechner_pipeline_kern_model_point_py
    rechner_pipeline_kern_produkte_klv_py --> rechner_pipeline_kern_tafeln_py
    rechner_pipeline_kern_produkte_klv_py --> rechner_pipeline_kern_zustandsmodell_py
    rechner_pipeline_kern_produkte_klv_zerlegung_py --> rechner_pipeline_kern_zerlegung_typen_py
    rechner_pipeline_kern_rechenkern_py --> rechner_pipeline_kern_beitragsreduktion_py
    rechner_pipeline_kern_rechenkern_py --> rechner_pipeline_kern_model_point_py
    rechner_pipeline_kern_rechenkern_py --> rechner_pipeline_kern_produkte___init___py
    rechner_pipeline_kern_rechenkern_py --> rechner_pipeline_kern_produkte_klv_py
    rechner_pipeline_kern_tafeln_py --> rechner_pipeline_kern_konventionen_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_beitragsreduktion_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_konventionen_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_korrekturschicht_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_model_point_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_produkte_klv_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_rechenkern_py
    rechner_pipeline_kern_vorgangsfolge_py --> rechner_pipeline_kern_zahlungspfad_py
    rechner_pipeline_kern_zahlungspfad_py --> rechner_pipeline_kern_model_point_py
    rechner_pipeline_kern_zahlungspfad_py --> rechner_pipeline_kern_produkte_klv_py
    rechner_pipeline_kern_zahlungspfad_py --> rechner_pipeline_kern_tafeln_py
    rechner_pipeline_kern_zahlungspfad_py --> rechner_pipeline_kern_zustandsmodell_py
    rechner_pipeline_kern_zerlegung_py --> rechner_pipeline_kern_produkte_bu_zerlegung_py
    rechner_pipeline_kern_zerlegung_py --> rechner_pipeline_kern_produkte_klv_zerlegung_py
    rechner_pipeline_kern_zerlegung_py --> rechner_pipeline_kern_zerlegung_eingaben_py
    rechner_pipeline_kern_zerlegung_py --> rechner_pipeline_kern_zerlegung_typen_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_beitragsreduktion_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_model_point_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_produkte_bu_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_produkte_klv_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_rechenkern_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_tafeln_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_vorgangsfolge_py
    rechner_pipeline_kern_zerlegung_eingaben_py --> rechner_pipeline_kern_zerlegung_typen_py
    rechner_pipeline_kern_zerlegung_typen_py --> rechner_pipeline_kern_produkte_bu_py
    rechner_pipeline_kern_zerlegung_typen_py --> rechner_pipeline_kern_rechenkern_py
    rechner_pipeline_kern_zerlegung_typen_py --> rechner_pipeline_kern_vorgangsfolge_py
    rechner_pipeline_kern_zustandsmodell_py --> rechner_pipeline_kern_konventionen_py
    rechner_pipeline_kern_zustandsmodell_py --> rechner_pipeline_kern_tafeln_py
```
