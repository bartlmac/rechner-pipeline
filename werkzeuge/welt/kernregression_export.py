"""Denselben expliziten Datenplan in genau einem Codebaum bewerten.

Dieser feste Helfer wird von der Shell mit getrennten PYTHONPATHs gestartet.
Er zeichnet nichts und aendert weder Bestand noch Abschluesse.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import math
import sys
from pathlib import Path

import pandas as pd

from rechner_pipeline.bestand.auswertung import einzelwerte_am
from rechner_pipeline.bestand.manifest import manifest_aus_bytes, horizont
from rechner_pipeline.bestand.vorbedingungen import lies_und_pruefe_pb1
from rechner_pipeline.bestand.fuehrung import bestand_am
from rechner_pipeline.models.bestand import ABSCHLUSS_ZAHLEN
from rechner_pipeline.gates.kernstand_belegen import kern_modul_hash, kernstand_hash
from rechner_pipeline.gates._provenienz import bytecode_fehler, lebendes_repo, systemstand

# Vor dem Import des zweiten festen Helfers: ein passender Cachekopf sagt
# nichts ueber dessen Code. Dasselbe bestehende Verfahren wie im Paket.
_cachefehler = bytecode_fehler(Path(__file__).parent)
if _cachefehler:
    raise ValueError("Bytecode der Regressionshelfer passt nicht: " + "; ".join(_cachefehler))

from kernregression_auftraege import FUNKTIONEN, beobachte, rechenargumente

HELFER = ("kernregression_export.py", "kernregression_auftraege.py")


def kanonisch(wert):
    return (json.dumps(wert, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def skalar(wert):
    if isinstance(wert, (dt.date, dt.datetime, pd.Timestamp)):
        return wert.isoformat()
    if hasattr(wert, "item"):
        return skalar(wert.item())
    if isinstance(wert, dict):
        return {str(k): skalar(v) for k, v in wert.items()}
    if isinstance(wert, (tuple, list)):
        return [skalar(v) for v in wert]
    return wert


def helfer_hash():
    return hashlib.sha256(kanonisch({
        name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
        for name in HELFER})).hexdigest()


def _nativ(aufruf, repo):
    argv = [str(repo) if a == "@REPO@" else a for a in aufruf["argv"]]
    if aufruf["modul"] == "rechner_pipeline.gates.aktuartest_lauf":
        from rechner_pipeline.gates.aktuartest_lauf import parser, fuehre_test
        return fuehre_test(parser().parse_args(argv))
    if aufruf["modul"] == "rechner_pipeline.gates.migrationssuite_lauf":
        from rechner_pipeline.gates.migrationssuite_lauf import parser, fuehre_suite
        return fuehre_suite(parser().parse_args(argv))
    raise ValueError("fremder Fallrechenweg im Plan")


def erfasse_fallauftraege(plan_pfad: Path, repo: Path):
    """Nach nativer ALT-Validierung feste Auftraege aufnehmen, nichts zeichnen."""
    roh = plan_pfad.read_bytes()
    plan = json.loads(roh)
    if len(plan.get("fallaufrufe", [])) != 4:
        raise ValueError("Auftragsaufnahme braucht alle vier historischen Fallrechnungen")
    for pfad, hashwert in plan["dateien"].items():
        if hashlib.sha256(Path(pfad).read_bytes()).hexdigest() != hashwert:
            raise ValueError(f"Eingabe stimmt nicht mit dem Vorplan ueberein: {pfad}")
    auftraege = []
    for aufruf in plan["fallaufrufe"]:
        art = "migrationssuite" if aufruf["name"] == "Migrationssuite" else "aktuartest"
        argumente, (code, ergebnis) = beobachte(art, lambda: _nativ(aufruf, repo))
        if code or not isinstance(ergebnis, dict):
            raise ValueError(f"native ALT-Validierung fehlgeschlagen: {aufruf['name']}")
        original = json.loads(Path(aufruf["inventarquelle"]).read_bytes())["vertraege"]
        if kanonisch(skalar(ergebnis["vertraege"])) != kanonisch(original):
            raise ValueError(f"native ALT-Rechnung reproduziert den historischen Bericht nicht: {aufruf['name']}")
        fall = Path(aufruf["argv"][aufruf["argv"].index("--fall") + 1])
        for name, hashwert in ergebnis["eingaben"].items():
            p = Path(name) if Path(name).is_absolute() else fall / name
            if plan["dateien"].get(str(p)) != hashwert:
                raise ValueError(f"native Rechnung verwendet ungeplante Eingabe: {p}")
        auftraege.append({"name": aufruf["name"], "art": art,
                          "argumente": argumente, "original": original})
    for pfad, hashwert in plan["dateien"].items():
        if hashlib.sha256(Path(pfad).read_bytes()).hexdigest() != hashwert:
            raise ValueError(f"Eingabe waehrend Auftragsaufnahme getauscht: {pfad}")
    return {"schema_version": 1, "system_alt": systemstand(repo),
            "vorplan_sha256": hashlib.sha256(roh).hexdigest(), "eingaben": plan["dateien"],
            "exporthelfer_sha256": helfer_hash(), "auftraege": auftraege}


def _fuehrungswertargumente(aufruf, repo, lies):
    """Je Paket neu rechnen; aufgenommene ALT-Fuehrungswerte sind kein NEU-Wert."""
    from rechner_pipeline.gates.migrationssuite_lauf import (
        parser, fuehrungswert_rechnen, lade_spez_aus_bytes, spez_pfad, tarifregeln_des_falls,
    )
    from rechner_pipeline.bestand.parquet_io import read_portfolio_aus_bytes
    from rechner_pipeline.models.fuehrungswert import kopf

    args = parser().parse_args([str(repo) if a == "@REPO@" else a for a in aufruf["argv"]])
    fall, bestand_pfad = Path(args.fall), Path(args.bestand)
    spez = lade_spez_aus_bytes(lies(str(spez_pfad(fall, args.generation))))
    regeln = tarifregeln_des_falls(fall, spez)
    bestand_roh, config_roh = lies(str(bestand_pfad)), lies(str(Path(args.config)))

    def neben(name):
        return lies(str(bestand_pfad.parent / name), optional=True)

    konvention, werte = fuehrungswert_rechnen(
        read_portfolio_aus_bytes(bestand_roh), neben, config_roh.decode("utf-8"),
        {"stichtag_1": dt.date.fromisoformat(args.stichtag_1),
         "stichtag_2": dt.date.fromisoformat(args.stichtag_2)},
        tarifwerk_der_spez={args.generation: regeln.tarifwerk}, spez=spez)
    return {"fuehrungswerte": werte,
            "fuehrungswert": kopf(konvention, bestand_sha256=hashlib.sha256(bestand_roh).hexdigest(),
                                  config_sha256=hashlib.sha256(config_roh).hexdigest())}


def fallrechnungen(plan, repo, lies):
    """QA-Datenreplay; keine Wiederabnahme der historischen Schichtprovenienz."""
    aufrufe = plan.get("fallaufrufe", [])
    if not aufrufe:
        return []
    meta = plan.get("fallauftraege")
    if not isinstance(meta, dict):
        raise ValueError("zuerst validierte ALT-Fallauftraege aufnehmen und den Plan abschliessen")
    daten = json.loads(lies(meta["datei"]))
    if type(daten.get("schema_version")) is not int or daten["schema_version"] != 1:
        raise ValueError("unbekannter Fallauftragsvertrag")
    eingaben = {p: h for p, h in plan["dateien"].items() if p != meta["datei"]}
    vorplan = {k: v for k, v in plan.items() if k != "fallauftraege"}
    vorplan["dateien"] = eingaben
    if (daten["eingaben"] != eingaben or daten["system_alt"] != meta["system_alt"]
            or daten["exporthelfer_sha256"] != helfer_hash()
            or daten["vorplan_sha256"] != hashlib.sha256(kanonisch(vorplan)).hexdigest()):
        raise ValueError("Fallauftraege gehoeren zu anderen Eingaben, Helfern oder ALT-Stand")
    erwartete = {a["name"]: a for a in aufrufe}
    if len(daten["auftraege"]) != 4 or {a["name"] for a in daten["auftraege"]} != set(erwartete):
        raise ValueError("Fallauftraege sind unvollstaendig oder doppelt")
    ergebnisse = []
    for auftrag in daten["auftraege"]:
        a = erwartete[auftrag["name"]]
        art = "migrationssuite" if a["name"] == "Migrationssuite" else "aktuartest"
        if auftrag["art"] != art:
            raise ValueError("falscher nativer Rechenweg im Fallauftrag")
        original = json.loads(lies(a["inventarquelle"]))["vertraege"]
        if kanonisch(auftrag["original"]) != kanonisch(original):
            raise ValueError("Fallauftrag nennt andere historische Originalwerte")
        argumente = rechenargumente(art, auftrag["argumente"])
        argumente["system"] = systemstand(repo)
        if art == "migrationssuite":
            argumente.update(_fuehrungswertargumente(a, repo, lies))
        ergebnis = FUNKTIONEN[art](**argumente)
        if systemstand(repo) == meta["system_alt"] and kanonisch(skalar(ergebnis["vertraege"])) != kanonisch(original):
            raise ValueError("ALT-Auftragsreplay reproduziert die native Originalrechnung nicht")
        ergebnisse.append((a["name"], ergebnis))
    return ergebnisse


def pruefe_bewertungsumfang(werte):
    """Der bestehende Abschluss bestimmt Zahlen, nicht eine Producerzeile."""
    zahlen = frozenset(ABSCHLUSS_ZAHLEN) | {"bzb_jahr"}
    texte = {"produkt", "tarif_generation", "status"}
    soll = zahlen | texte | {"bu_leistungsbezug"}
    if set(werte) != soll:
        raise ValueError(f"Bewertungsumfang: fehlen={sorted(soll-set(werte))}, fremd={sorted(set(werte)-soll)}")
    for feld in zahlen:
        wert = werte[feld]
        try:
            gueltig = type(wert) in (int, float) and math.isfinite(wert)
        except OverflowError:
            gueltig = False
        if not gueltig:
            raise ValueError(f"Bewertungsumfang: {feld} ist keine endliche Zahl")
    if any(type(werte[f]) is not str or not werte[f] for f in texte):
        raise ValueError("Bewertungsumfang: Produkt, Generation und Status muessen Zeichenketten sein")
    if type(werte["bu_leistungsbezug"]) is not bool:
        raise ValueError("Bewertungsumfang: bu_leistungsbezug muss boolesch sein")


def exportiere(plan_pfad: Path, repo: Path):
    # Der Leser bindet und parst dieselben Bytes. Der Plan nennt alle Dateien
    # abschliessend; eine unbekannte Nebenrolle wird nicht still ignoriert.
    roh = plan_pfad.read_bytes()
    plan = json.loads(roh)
    if plan.get("schema_version") != 1 or not plan.get("bestaende"):
        raise ValueError("unbekannter oder leerer Regressionsplan")
    eingaben = {}
    gelesen = {}

    def lies(pfad, *, optional=False):
        p = Path(pfad)
        if optional and str(p) not in plan["dateien"]:
            return None
        if str(p) in gelesen:
            return gelesen[str(p)]
        daten = p.read_bytes()
        sha = hashlib.sha256(daten).hexdigest()
        if plan["dateien"].get(str(p)) != sha:
            raise ValueError(f"Eingabe stimmt nicht mit dem Plan ueberein: {p}")
        eingaben[str(p)] = sha
        gelesen[str(p)] = daten
        return daten

    for pfad in plan["dateien"]:
        lies(pfad)
    zeilen = []
    for b in plan["bestaende"]:
        rollen = {r: Path(p) for r, p in b["rollen"].items()}
        manifest = manifest_aus_bytes(lies(b["manifest"]))
        tabellen, _mengen, fehler, usage = lies_und_pruefe_pb1(
            rollen, bis=horizont(manifest), manifest=manifest)
        if fehler or usage:
            raise ValueError(f"Bestand ist kein gueltiges P-B1-Bundle: {usage + fehler}")
        for rolle, hashwert in tabellen["sha256"].items():
            if hashlib.sha256(lies(str(rollen[rolle]))).hexdigest() != hashwert:
                raise ValueError(f"Bestand wurde waehrend der Pruefung getauscht: {rolle}")
        stamm = tabellen["portfolio"]
        if stamm is None or stamm["police_id"].duplicated().any():
            raise ValueError("fehlender Bestand oder doppelte Police")
        config = tabellen["config"]
        ids = sorted(str(x) for x in stamm["police_id"])
        for tag in b["stichtage"]:
            stichtag = dt.date.fromisoformat(tag)
            werte = einzelwerte_am(stamm, tabellen.get("historie"), config, stichtag,
                scheiben=tabellen.get("scheiben"), merkmale=tabellen.get("merkmale"),
                schichten=tabellen.get("schichten"), verankerung=tabellen.get("verankerung"),
                reduktionen=tabellen.get("reduktionen"), konvention=b["konvention"])
            je_police = {}
            for w in werte:
                pid = str(w["police_id"])
                if pid in je_police or pid not in ids:
                    raise ValueError("doppelte oder fremde Bewertungszeile")
                bewertung = skalar({k: v for k, v in w.items() if k != "police_id"})
                pruefe_bewertungsumfang(bewertung)
                je_police[pid] = bewertung
            # Auch nicht in Kraft befindliche Verträge erhalten einen expliziten
            # Punkt. Die In-force-Menge stammt unabhaengig aus dem gefuehrten
            # Zustand, nicht aus der Anzahl gelieferter Bewertungszeilen.
            schnitt = bestand_am(stamm, tabellen.get("historie"), stichtag)
            aktiv = set(str(x) for x in schnitt["police_id"])
            if set(je_police) != aktiv:
                raise ValueError("Bewertungsmenge deckt den gefuehrten In-force-Bestand nicht")
            for pid in ids:
                w = je_police.get(pid, {"bewertet": False})
                if pid in je_police:
                    w["bewertet"] = True
                zeilen.append({"bestand": b["name"], "police_id": pid,
                               "punkt": tag, "werte": w})
    for name, ergebnis in fallrechnungen(plan, repo, lies):
        vertraege = ergebnis["vertraege"]
        if len({str(v["police_id"]) for v in vertraege}) != len(vertraege):
            raise ValueError("doppelte Police im Fallrechenweg")
        for vertrag in vertraege:
            pid = str(vertrag["police_id"])
            kopf = {k: v for k, v in vertrag.items() if k != "pruefungen"}
            if not vertrag["pruefungen"]:
                raise ValueError("Fallrechnung liefert einen Vertrag ohne Vergleichspunkt")
            for i, punkt in enumerate(vertrag["pruefungen"]):
                zeilen.append({"bestand": "fall", "police_id": pid,
                               "punkt": f"{name}/{i}",
                               "werte": {"vertrag": skalar(kopf), "pruefung": skalar(punkt)}})
    if eingaben != plan["dateien"]:
        raise ValueError("Eingangsinventar unvollstaendig")
    # Eine zwischen Pruefung und Verwendung vertauschte Datei macht den
    # gesamten Lauf unbrauchbar, auch wenn sie spaeter wieder gueltig ist.
    for pfad, hashwert in eingaben.items():
        if hashlib.sha256(Path(pfad).read_bytes()).hexdigest() != hashwert:
            raise ValueError(f"Eingabe waehrend der Rechnung veraendert: {pfad}")
    system = systemstand(repo)
    return {"schema_version": 1, "plan_sha256": hashlib.sha256(roh).hexdigest(),
            "bestand_sha256": hashlib.sha256(kanonisch(eingaben)).hexdigest(),
            "eingaben": eingaben, "system": system, "kern_sha256": kern_modul_hash(repo),
            "laufumgebung": {"python": sys.version, "pakete": sorted(
                (d.metadata["Name"], d.version) for d in importlib.metadata.distributions())},
            "exporthelfer_sha256": helfer_hash(),
            "kernstand_sha256": kernstand_hash(repo), "inventar": plan["inventar"],
            "werte": sorted(zeilen, key=lambda z: (z["bestand"], z["police_id"], z["punkt"]))}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", required=True, type=Path)
    p.add_argument("--repo-root", required=True, type=lebendes_repo)
    ziel = p.add_mutually_exclusive_group(required=True)
    ziel.add_argument("--out", type=Path)
    ziel.add_argument("--auftraege-out", type=Path)
    args = p.parse_args(argv)
    try:
        daten = (erfasse_fallauftraege(args.plan, args.repo_root) if args.auftraege_out
                 else exportiere(args.plan, args.repo_root))
        out = args.auftraege_out or args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as f:
            f.write(kanonisch(daten))
        out.chmod(0o400)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"HALT: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
