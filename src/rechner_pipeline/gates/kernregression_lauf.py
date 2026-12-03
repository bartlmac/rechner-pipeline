"""Kernregression aus vollstaendigen Einzelvertragsexporten belegen.

Die getrennten Prozesse und ihre Datenkopie stellt werkzeuge/welt bereit.
Dieser Produzent rekonstruiert das Inventar aus den gebundenen Rohdaten,
rechnet jede Differenz nach und zeichnet keine Abnahme.

Knoten: system/assurance
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path

from rechner_pipeline.gates._common import (
    Eingangsbindung, Exit, ToolboxResult, GateArgumentError, GateArgumentParser,
    GateCliContract, _argv_option, add_request_json_arg, parse_gate_args,
    begin_gate_ledger_attempt, build_result, finalize_gate_ledger,
    run_command,
)
from rechner_pipeline.gates._provenienz import (
    PAKET_ENDUNGEN, git_dateien, git_inhalt, lebendes_repo,
    laufumgebung, paket_sha256_aus_bytes, systemstand,
)
from rechner_pipeline.gates.kernstand_belegen import (
    KernstandFehler, _ersetze, kernstand_hash, kernstand_hash_commit,
    nachgerechnet, rendere_sicht,
)
from rechner_pipeline.models import kernabnahme as ka
from rechner_pipeline.qa.kernregression import Regressionsfehler, json_bytes, sha256, historischer_punktvertrag
from rechner_pipeline.qa.kernregressionsbeleg import baue_beleg, pruefe_beleg
from rechner_pipeline.models.schemas import GateLedgerEntry
from rechner_pipeline.models.standabnahme import bereich_art
from rechner_pipeline.zielsystem import anbieter

COMMAND = "kernregression_lauf"
GATE = "A-K2.kernregression"
GATE_VERSION = "1.0.0"
CLI_CONTRACT = GateCliContract(command=COMMAND, gate=GATE,
                               gate_version=GATE_VERSION, diagnostics_from="fall")


class _BereichsParser(GateArgumentParser):
    """Auch erkannte Abkuerzungen bei einem spaeteren Parserfehler behalten."""

    def parse_args(self, args=None, namespace=None):
        namespace = namespace if namespace is not None else argparse.Namespace()
        try:
            return super().parse_args(args, namespace)
        except GateArgumentError as exc:
            exc.namespace = namespace
            raise


@lru_cache(maxsize=16)
def historischer_pakethash(repo: Path, commit: str) -> str:
    """Den ganzen alten Anbieter im Commit binden, nicht nur sein kern/."""
    wurzel = "src/rechner_pipeline"
    namen = git_dateien(repo, commit, wurzel)
    if not namen:
        raise Regressionsfehler("historischer Paketstand fehlt in der lokalen Geschichte")
    eintraege = []
    for name in namen:
        if Path(name).suffix in PAKET_ENDUNGEN:
            roh = git_inhalt(repo, commit, name)
            if roh is None:
                raise Regressionsfehler(f"historischer Paketeingang fehlt: {name}")
            eintraege.append((name[len(wurzel) + 1:], roh))
    return paket_sha256_aus_bytes(eintraege)


def exporthelfer_hash(repo: Path, bindung: Eingangsbindung) -> str:
    return sha256({Path(name).name: bindung.binde(repo / name).sha256
                   for name in ka.REGRESSIONSHELFER})


def pruefe_ergebnis(daten: dict, bereich: Path, aenderung: dict, repo: Path,
                   *, regression_sha256: str, aenderung_sha256: str) -> list[str]:
    """Gemeinsamer Leser fuer A-K2 und A-M4; Zaehler werden nie geglaubt."""
    bindung = Eingangsbindung(bereich)
    try:
        if not isinstance(daten, dict):
            raise Regressionsfehler("Regressionsbeleg ist kein Objekt")
        for art in ("alt", "neu", "plan"):
            quelle = bindung.binde(Path(daten["quellen"][art]))
            if json_bytes(quelle.json()) != json_bytes(daten[art]):
                raise Regressionsfehler(f"eingebettete {art}-Daten weichen von ihrer Quelle ab")
        inventar = eingangsinventar(daten["plan"], bindung)
        fehler = pruefe_beleg(daten, aenderung, inventar=inventar)
        if fehler:
            return fehler
        if daten["neu"]["system"] != systemstand(repo):
            raise Regressionsfehler("neuer Export gehoert nicht zum lebenden Paketstand")
        if daten["alt"]["system"]["quellcode_sha256"] != historischer_pakethash(repo, aenderung["git"]["referenz_commit"]):
            raise Regressionsfehler("alter Export gehoert nicht zum vollstaendigen historischen Paketstand")
        if daten["alt"]["kernstand_sha256"] != kernstand_hash_commit(repo, aenderung["git"]["referenz_commit"]):
            raise Regressionsfehler("alter Export gehoert zu einem anderen vollstaendigen Kernstand")
        if json_bytes(daten["neu"]["laufumgebung"]) != json_bytes(laufumgebung()):
            raise Regressionsfehler("Exporte gehoeren zu einer anderen Laufumgebung")
        if daten["neu"]["kernstand_sha256"] != kernstand_hash(repo):
            raise Regressionsfehler("neuer Export gehoert zu einem anderen Kernstand")
        if daten["neu"]["exporthelfer_sha256"] != exporthelfer_hash(repo, bindung):
            raise Regressionsfehler("Exporte stammen von einem anderen Exporthelfer")
        ledger = GateLedgerEntry.from_dict(json.loads(
            (bereich / "abgeleitet/diagnostics/kernregression_lauf.gate.json").read_bytes()))
        if (ledger.command != COMMAND or ledger.gate != GATE or ledger.gate_version != GATE_VERSION
                or ledger.status != "passed" or ledger.required is not True
                or type(ledger.summary.get("exit_code")) is not int or ledger.summary["exit_code"] != 0):
            raise Regressionsfehler("der letzte Regressionslauf ist nicht erfolgreich abgeschlossen")
        if ledger.summary.get("output_hashes", {}).get(ka.REGRESSION_RELATIV) != regression_sha256:
            raise Regressionsfehler("Laufledger gehoert zu einem anderen Regressionsbeleg")
        bindung.registriere(bereich / ka.AENDERUNG_RELATIV, aenderung_sha256)
        for name, hashwert in bindung.als_beleg().items():
            if ledger.input_hashes.get(name) != hashwert:
                raise Regressionsfehler(f"Laufledger bindet andere Eingaben: {name}")
    except (OSError, ValueError, KeyError, TypeError, OverflowError, KernstandFehler) as exc:
        return [str(exc)]
    return []


def eingangsinventar(plan: dict, bindung: Eingangsbindung) -> list[dict]:
    """Auftrag aus Tabellen und eingefrorenen historischen Punktlisten lesen."""
    if not isinstance(plan, dict) or not isinstance(plan.get("dateien"), dict) or not plan["dateien"]:
        raise Regressionsfehler("Regressionsplan ohne Dateiinventar")
    gelesen = {}
    for name, soll in plan["dateien"].items():
        if type(name) is not str or Path(name).name.startswith(".env"):
            raise Regressionsfehler("ungueltiger Eingabepfad im Regressionsplan")
        datei = bindung.binde(Path(name))
        if datei.sha256 != soll:
            raise Regressionsfehler(f"Eingangsdatei weicht vom Regressionsplan ab: {name}")
        gelesen[name] = datei.roh

    def roh(name):
        try:
            return gelesen[name]
        except KeyError as exc:
            raise Regressionsfehler(f"ungeplanter Eingang: {name}") from exc

    paket = plan.get("nachfahrpaket")
    if paket is not None:
        manifest = roh(paket["manifest"])
        if hashlib.sha256(manifest).hexdigest() != paket["sha256"]:
            raise Regressionsfehler("Nachfahrpaket hat eine andere Manifestidentitaet")
        zeilen = [z.split("  ", 1) for z in manifest.decode("utf-8").splitlines()]
        if any(len(z) != 2 for z in zeilen) or len({z[1] for z in zeilen}) != len(zeilen):
            raise Regressionsfehler("ungueltiges Paketmanifest")
        if set(paket["dateien"]) != {z[1] for z in zeilen} or not {
            "STAND", "ERWARTUNG", "rezept.sh", "fall.conf"} <= set(paket["dateien"]):
            raise Regressionsfehler("unvollstaendiges Nachfahrpaket im Plan")
        for hashwert, name in zeilen:
            if hashlib.sha256(roh(paket["dateien"][name])).hexdigest() != hashwert:
                raise Regressionsfehler(f"Paketdatei weicht vom Manifest ab: {name}")
        standzeilen = [z.split("=", 1) for z in roh(paket["dateien"]["STAND"]).decode("utf-8").splitlines()]
        if (len(standzeilen) != 3 or any(len(z) != 2 for z in standzeilen)
                or dict(standzeilen) != paket["stand"]
                or set(paket["stand"]) != {"VOR", "NACH", "KERNSTAND_SHA256"}):
            raise Regressionsfehler("Paketstand entspricht nicht seiner Rohdatei")
    welt = plan.get("nachfahrwelt")
    if welt is not None:
        if paket is None:
            raise Regressionsfehler("Nachfahrwelt ohne Paketbindung")
        stand = paket["stand"]
        erwartet = " ".join((paket["sha256"], stand["VOR"], stand["NACH"], stand["KERNSTAND_SHA256"]))
        if roh(welt["bindung"]).decode("utf-8").strip() != erwartet:
            raise Regressionsfehler("Nachfahrwelt bindet ein anderes Paket")
        if not any(z.startswith(f"NACHGEFAHREN: {welt['fallname']},")
                   for z in roh(welt["protokoll"]).decode("utf-8").splitlines()):
            raise Regressionsfehler("Fallnachfahrt nicht abgeschlossen")

    zielsystem = anbieter.zielsystem()
    daten = zielsystem.faehigkeit("bestandsdaten")
    pruefer = zielsystem.faehigkeit("bestandspruefung")
    inventar = []
    if not isinstance(plan.get("bestaende"), list) or not plan["bestaende"]:
        raise Regressionsfehler("kein Vollbestand im Regressionsplan")
    for b in plan["bestaende"]:
        for p in b["rollen"].values():
            roh(p)
        manifest = json.loads(roh(b["manifest"]))
        if manifest.get("schema_version") != 1:
            raise Regressionsfehler("unbekanntes Laufmanifest")
        rollen = {r: Path(p) for r, p in b["rollen"].items()}
        if not {"portfolio", "historie", "ledger", "scheiben", "config"} <= set(rollen):
            raise Regressionsfehler("Regressionsbestand verliert eine Pflichtrolle des gefuehrten Bundles")
        for name, hashwert in manifest["ausgaben"].items():
            if Path(name).name != name or name in {".", ".."} or "\\" in name:
                raise Regressionsfehler("ungueltiger Ausgabepfad im Laufmanifest")
            p = rollen["portfolio"].parent / name
            if hashlib.sha256(roh(str(p))).hexdigest() != hashwert:
                raise Regressionsfehler(f"Laufmanifest bindet andere Ausgabebytes: {name}")
        pruefung = pruefer.pruefe_eingaenge(
            rollen, bis=dt.date.fromisoformat(manifest["horizont"]), manifest=manifest)
        if pruefung.fehler or pruefung.bedienfehler:
            raise Regressionsfehler(f"Regressionsbestand ist kein gueltiges P-B1-Bundle: {pruefung.fehler + pruefung.bedienfehler}")
        for rolle, hashwert in pruefung.tabellen["sha256"].items():
            if hashlib.sha256(roh(str(rollen[rolle]))).hexdigest() != hashwert:
                raise Regressionsfehler(f"Bestand waehrend Inventarpruefung getauscht: {rolle}")
        stamm = pruefung.tabellen["portfolio"]
        ids = [str(x) for x in stamm["police_id"]]
        if not ids or len(ids) != len(set(ids)):
            raise Regressionsfehler("leerer oder doppelter Vollbestand")
        tage = b["stichtage"]
        if not isinstance(tage, list) or not tage or len(set(tage)) != len(tage):
            raise Regressionsfehler("Bestand ohne eindeutige Stichtage")
        for tag in tage:
            aktiv = set(str(x) for x in daten.stichtagssicht(
                stamm, pruefung.tabellen["historie"], dt.date.fromisoformat(tag))["police_id"])
            inventar += [{"bestand": b["name"], "police_id": pid, "punkt": tag,
                          "bewertet": pid in aktiv} for pid in sorted(ids)]
    aufrufe = plan.get("fallaufrufe", [])
    if aufrufe and ({a["name"] for a in aufrufe} != {"A-M1", "A-M2", "A-M3", "Migrationssuite"} or len(aufrufe) != 4):
        raise Regressionsfehler("historischer Fall braucht alle drei aktuariellen Strecken und die Migrationssuite")
    auftraege = {}
    if aufrufe:
        meta = plan["fallauftraege"]
        daten = json.loads(roh(meta["datei"]))
        eingaenge = {p: h for p, h in plan["dateien"].items() if p != meta["datei"]}
        vorplan = {k: v for k, v in plan.items() if k != "fallauftraege"}
        vorplan["dateien"] = eingaenge
        if (type(daten.get("schema_version")) is not int or daten["schema_version"] != 1
                or daten["eingaben"] != eingaenge or daten["system_alt"] != meta["system_alt"]
                or daten["vorplan_sha256"] != sha256(vorplan)
                or daten["exporthelfer_sha256"] != meta["exporthelfer_sha256"]):
            raise Regressionsfehler("Fallauftraege gehoeren zu anderen Eingaben oder ALT-Stand")
        if len(daten["auftraege"]) != 4 or {a["name"] for a in daten["auftraege"]} != {a["name"] for a in aufrufe}:
            raise Regressionsfehler("unvollstaendige oder doppelte Fallauftraege")
        auftraege = {a["name"]: a for a in daten["auftraege"]}
    for a in aufrufe:
        if a["modul"] not in {"rechner_pipeline.gates.aktuartest_lauf", "rechner_pipeline.gates.migrationssuite_lauf"}:
            raise Regressionsfehler("unbekannter Fallrechenweg")
        bericht = json.loads(roh(a["inventarquelle"]))
        auftrag = auftraege[a["name"]]
        if (auftrag["art"] != ("migrationssuite" if a["name"] == "Migrationssuite" else "aktuartest")
                or json_bytes(auftrag["original"]) != json_bytes(bericht["vertraege"])):
            raise Regressionsfehler("Fallauftrag nennt andere historische Originalwerte")
        vertraege = bericht["vertraege"]
        ids = [str(v["police_id"]) for v in vertraege]
        if not ids or len(ids) != len(set(ids)):
            raise Regressionsfehler("leeres oder doppeltes historisches Vertragsinventar")
        for v in vertraege:
            if not v["pruefungen"]:
                raise Regressionsfehler("historischer Vertrag ohne Vergleichspunkt")
            inventar += [{"bestand": "fall", "police_id": str(v["police_id"]),
                          "punkt": f"{a['name']}/{i}",
                          **historischer_punktvertrag(v, punkt)} for i, punkt in enumerate(v["pruefungen"])]
    return sorted(inventar, key=lambda z: (z["bestand"], z["police_id"], z["punkt"]))


def main(argv=None) -> ToolboxResult:
    p = _BereichsParser(gate_contract=CLI_CONTRACT, description=__doc__)
    z = p.add_mutually_exclusive_group()
    z.add_argument("--fall", default=None)
    z.add_argument("--linie", default=None)
    p.add_argument("--repo-root", type=lebendes_repo, default=None)
    for name in ("plan", "alt", "neu", "diagnostics-dir"):
        p.add_argument("--" + name, default=None)
    add_request_json_arg(p)
    try:
        args = parse_gate_args(p, argv)
    except GateArgumentError as exc:
        # Der Standardhandler kennt die Fall-Routingregel. Der Linienalias
        # muss auch bei einem fruehen Parserfehler denselben Lauf sperren.
        roh = list(argv if argv is not None else sys.argv[1:])
        # argparse selbst bestimmt eindeutige akzeptierte Abkuerzungen.
        # Ein type-Fehler kann auftreten, bevor der Zielschalter gelesen wird.
        normalisiert = []
        for token in roh:
            treffer = p._get_option_tuples(token) if token.startswith("--") and token != "--" else []
            if len(treffer) == 1:
                _aktion, name, wert = treffer[0]
                token = name + ("=" + wert if wert is not None else "")
            normalisiert.append(token)
        ns = exc.namespace or argparse.Namespace()
        bereich = (getattr(ns, "fall", None) or getattr(ns, "linie", None)
                   or _argv_option(normalisiert, "fall") or _argv_option(normalisiert, "linie"))
        if bereich:
            exc.namespace = argparse.Namespace(
                diagnostics_dir=str(Path(bereich) / "abgeleitet/diagnostics"),
                repo_root=_argv_option(roh, "repo_root"))
        raise
    ziel = Path(args.fall or args.linie) if args.fall or args.linie else None
    diagnose = ziel / "abgeleitet/diagnostics" if ziel else Path(args.diagnostics_dir or "runs/diagnostics")
    fehlstart = begin_gate_ledger_attempt(command=COMMAND, gate=GATE, gate_version=GATE_VERSION,
                                          diagnostics_dir=diagnose,
                                          command_line=argv if argv is not None else sys.argv[1:])
    if fehlstart is not None:
        return fehlstart

    def fertig(code, fehler=None, **werte):
        return finalize_gate_ledger(build_result(
            command=COMMAND, gate=GATE, gate_version=GATE_VERSION, exit_code=code,
            errors=[{"code": "kernregression", "message": fehler}] if fehler else [], **werte))

    if ziel is None or (args.fall and args.linie):
        return fertig(Exit.USAGE, "genau --fall oder --linie angeben")
    if bereich_art(ziel) is None:
        return fertig(Exit.USAGE, f"kein Fall- oder Linienbereich: {ziel}")
    if any(getattr(args, feld) is None for feld in ("plan", "alt", "neu", "repo_root")):
        return fertig(Exit.USAGE, "--plan, --alt, --neu und --repo-root sind erforderlich")
    if args.diagnostics_dir is not None and Path(args.diagnostics_dir).resolve() != diagnose.resolve():
        return fertig(Exit.USAGE, "der Laufledger liegt verbindlich unter --diagnostics-dir <bereich>/abgeleitet/diagnostics")
    bindung = Eingangsbindung(ziel)
    try:
        repo = lebendes_repo(args.repo_root)
        aenderung = bindung.binde(ziel / ka.AENDERUNG_RELATIV).json()
        if json_bytes(nachgerechnet(repo, aenderung)) != json_bytes(aenderung):
            raise Regressionsfehler("Aenderungsbeleg passt nicht zum lebenden Stand")
        plan = bindung.binde(Path(args.plan)).json()
        alt = bindung.binde(Path(args.alt)).json()
        neu = bindung.binde(Path(args.neu)).json()
        inventar = eingangsinventar(plan, bindung)
        beleg = baue_beleg(alt, neu, plan, aenderung, inventar=inventar,
                          quellen={art: str(Path(getattr(args, art)).resolve()) for art in ("alt", "neu", "plan")})
        if neu["system"] != systemstand(repo) or alt["system"]["quellcode_sha256"] != historischer_pakethash(repo, aenderung["git"]["referenz_commit"]):
            raise Regressionsfehler("Exporte gehoeren nicht zu den vollstaendigen alten/neuen Paketstaenden")
        if alt["kernstand_sha256"] != kernstand_hash_commit(repo, aenderung["git"]["referenz_commit"]):
            raise Regressionsfehler("alter Export gehoert zu einem anderen vollstaendigen Kernstand")
        if json_bytes(neu["laufumgebung"]) != json_bytes(laufumgebung()):
            raise Regressionsfehler("Exporte gehoeren zu einer anderen Laufumgebung")
        if neu["exporthelfer_sha256"] != exporthelfer_hash(repo, bindung):
            raise Regressionsfehler("Exporte wurden mit einem anderen Exporthelfer erstellt")
        if neu["kernstand_sha256"] != kernstand_hash(repo):
            raise Regressionsfehler("Export gehoert zu einem anderen Kernstand")
        payload = json_bytes(beleg)
        sicht = rendere_sicht(aenderung, beleg).encode("utf-8")
        _ersetze(ziel / ka.REGRESSION_RELATIV, payload)
        _ersetze(ziel / ka.SICHT_RELATIV, sicht)
    except (ValueError, KeyError, TypeError, argparse.ArgumentTypeError, KernstandFehler) as exc:
        return fertig(Exit.FILE_CONTRACT, str(exc), input_hashes=bindung.als_beleg())
    except OSError as exc:
        return fertig(Exit.INTERNAL, f"Regressionsbeleg nicht vollstaendig geschrieben: {exc}", input_hashes=bindung.als_beleg())
    return fertig(Exit.OK, input_hashes=bindung.als_beleg(),
                   output_hashes={ka.REGRESSION_RELATIV: hashlib.sha256(payload).hexdigest(),
                                  ka.SICHT_RELATIV: hashlib.sha256(sicht).hexdigest()},
                   paths={"regression": str(ziel / ka.REGRESSION_RELATIV)},
                   summary={k: beleg[k] for k in ("vertraege_gesamt", "vertraege_geprueft", "punkte_geprueft", "groesste_abweichung")} | {"abweichungen": len(beleg["abweichungen"])})


if __name__ == "__main__":
    raise SystemExit(run_command(main))
