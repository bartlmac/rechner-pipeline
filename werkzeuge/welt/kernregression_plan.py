"""Eingaben einer Kernregression in einer privaten Kopie festhalten.

Der Plan nennt explizite Bestands-Bundles und optional die Rechnungen eines
historisch nachgefahrenen Falls. Er enthaelt keine Schluessel und zeichnet
nichts. Bestandsabbild und Nachfahrwelt benutzen dieselbe Eingabestruktur.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from rechner_pipeline.bestand.manifest import PFLICHT_ROLLEN, lies_manifest, rollen_dateien
from rechner_pipeline.bestand.fuehrung import bestand_am
from rechner_pipeline.bestand.parquet_io import read_portfolio
from rechner_pipeline.qa.kernregression import historischer_punktvertrag


def kanonisch(daten):
    return (json.dumps(daten, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def weltbestand(welt: Path) -> Path:
    """Den vorhandenen atomaren Standzeiger einmal auf seine Fassung aufloesen.

    Die Ablage fuehrt stand -> stand-<kennung>. Nur dieser bekannte Zeiger
    ist erlaubt; die anschliessende Datenkopie akzeptiert keine Symlinks.
    """
    wurzel = welt / "daten"
    if any(p.is_symlink() for p in (wurzel, *wurzel.parents)):
        raise ValueError("Symlink in der Wurzel der Nachfahrablage")
    zeiger = wurzel / "stand"
    if not zeiger.is_symlink():
        if not zeiger.is_dir():
            raise ValueError("Stand der Nachfahrwelt fehlt")
        return zeiger
    zielname = zeiger.readlink()
    ziel = wurzel / zielname
    if (zielname.parent != Path(".") or not zielname.name.startswith("stand-")
            or ziel.is_symlink() or not ziel.is_dir()):
        raise ValueError("Standzeiger nennt keine unmittelbare Standfassung der Nachfahrablage")
    return ziel


def baue_plan(ziel: Path, bestaende: list[dict], *, fall: Path | None = None,
              paket: Path | None = None, welt: Path | None = None) -> Path:
    """Kopieren, dann nur die kopierten Bytes inventarisieren."""
    ziel.mkdir(parents=True, exist_ok=False, mode=0o700)
    dateien = {}

    def kopiere(quelle: Path, relativ: Path) -> Path:
        if quelle.is_symlink() or any(p.is_symlink() for p in quelle.parents):
            raise ValueError(f"Symlink als Regressionseingang: {quelle}")
        if quelle.name.startswith(".env") or quelle.suffix.lower() in {".key", ".pem"}:
            raise ValueError("Umgebungs- und Schluesseldateien sind keine Regressionseingaenge")
        inhalt = quelle.read_bytes()
        p = ziel / "eingaben" / relativ
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as f:
            f.write(inhalt)
        p.chmod(0o400)
        dateien[str(p)] = hashlib.sha256(inhalt).hexdigest()
        return p

    plan = {"schema_version": 1, "bestaende": [], "fallaufrufe": [], "inventar": []}
    for i, eintrag in enumerate(bestaende):
        lauf, config = Path(eintrag["lauf"]), Path(eintrag["config"])
        lieferung = lies_manifest(lauf)
        rollendateien = rollen_dateien(lieferung["erzeuger"])
        basis = Path(f"bestand-{i}")
        eingaenge = {r: lauf / name for r, name in rollendateien.items()
                    if r in PFLICHT_ROLLEN or (lauf / name).is_file()}
        eingaenge["config"] = config
        rollen = {r: str(kopiere(p, basis / p.name)) for r, p in eingaenge.items()}
        manifest = str(kopiere(lauf / "laufmanifest.json", basis / "laufmanifest.json"))
        # Auch bereits in den Stamm eingegangene Zugangstabellen bleiben
        # gebunden. Der Lieferschein darf keine unsichtbare Ausgabe tragen.
        for name, hashwert in lieferung["ausgaben"].items():
            if Path(name).name != name or name in {".", ".."} or "\\" in name:
                raise ValueError(f"ungueltiger Ausgabepfad im Laufmanifest: {name}")
            ausgabe = ziel / "eingaben" / basis / name
            if str(ausgabe) not in dateien:
                kopiere(lauf / name, basis / name)
            if dateien[str(ausgabe)] != hashwert:
                raise ValueError(f"Ausgabe weicht vom Laufmanifest ab: {name}")
        tage = eintrag["stichtage"]
        if not tage or len(set(tage)) != len(tage):
            raise ValueError("jeder Bestand braucht ausdrueckliche eindeutige Stichtage")
        for tag in tage:
            dt.date.fromisoformat(tag)
        stamm = read_portfolio(Path(rollen["portfolio"]))
        ids = [str(x) for x in stamm["police_id"]]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("leerer Bestand oder doppelte Police")
        plan["bestaende"].append({"name": eintrag["name"], "rollen": rollen,
                                   "manifest": manifest, "stichtage": tage,
                                   "konvention": eintrag["konvention"]})
        historie = read_portfolio(Path(rollen["historie"]))
        for tag in tage:
            aktiv = set(str(x) for x in bestand_am(stamm, historie, dt.date.fromisoformat(tag))["police_id"])
            plan["inventar"] += [{"bestand": eintrag["name"], "police_id": pid,
                                  "punkt": tag, "bewertet": pid in aktiv}
                                 for pid in sorted(ids)]
    if fall is not None:
        neuer_fall = ziel / "eingaben" / "fall"
        # Entscheidungen und Signaturen sind keine Bewertungseingaben.
        # Der Export ruft nur die vorhandenen schreibfreien Rechenfunktionen.
        for quelle in sorted(fall.iterdir()):
            if quelle.is_file():
                kopiere(quelle, Path("fall") / quelle.name)
        for wurzel in ("eingang", "abgeleitet"):
            for quelle in sorted((fall / wurzel).rglob("*")):
                if quelle.is_file() or quelle.is_symlink():
                    kopiere(quelle, Path("fall") / quelle.relative_to(fall))
        berichte = (("A-M1", "aktuartest.json", "rechner_pipeline.gates.aktuartest_lauf"),
                    ("A-M2", "aktuartest-A-M2.json", "rechner_pipeline.gates.aktuartest_lauf"),
                    ("A-M3", "aktuartest-A-M3.json", "rechner_pipeline.gates.aktuartest_lauf"),
                    ("Migrationssuite", "migrationssuite.json", "rechner_pipeline.gates.migrationssuite_lauf"))
        for name, dateiname, modul in berichte:
            bericht_pfad = neuer_fall / "abgeleitet" / "berichte" / dateiname
            bericht = json.loads(bericht_pfad.read_bytes())
            argv = list(bericht["aufruf"])
            for flag in ("--bestand", "--config", "--zeilen"):
                if flag in argv:
                    j = argv.index(flag) + 1
                    if Path(argv[j]).is_absolute():
                        raise ValueError(f"historischer Aufruf enthaelt fremden absoluten Pfad: {argv[j]}")
                    argv[j] = str(neuer_fall / argv[j])
            argv += ["--fall", str(neuer_fall), "--repo-root", "@REPO@"]
            plan["fallaufrufe"].append({"name": name, "modul": modul, "argv": argv,
                                        "inventarquelle": str(bericht_pfad)})
            for vertrag in bericht["vertraege"]:
                pid = str(vertrag["police_id"])
                if not vertrag["pruefungen"]:
                    raise ValueError(f"historischer Vertrag ohne Vergleichspunkt: {name}/{pid}")
                plan["inventar"] += [{"bestand": "fall", "police_id": pid,
                                      "punkt": f"{name}/{i}",
                                      **historischer_punktvertrag(vertrag, punkt)}
                                     for i, punkt in enumerate(vertrag["pruefungen"])]
    if paket is not None:
        from paketstand import pruefe_paket, lies_stand

        manifest, stand = pruefe_paket(paket)
        paketdateien = {}
        for zeile in manifest.decode("utf-8").splitlines():
            hashwert, name = zeile.split("  ", 1)
            p = kopiere(paket / name, Path("nachfahrpaket") / name)
            if dateien[str(p)] != hashwert:
                raise ValueError(f"Paket waehrend Kopie geaendert: {name}")
            paketdateien[name] = str(p)
        m = kopiere(paket / "SHA256SUMS", Path("nachfahrpaket/SHA256SUMS"))
        paket_sha = hashlib.sha256(manifest).hexdigest()
        if dateien[str(m)] != paket_sha:
            raise ValueError("Paketmanifest waehrend Kopie geaendert")
        plan["nachfahrpaket"] = {"sha256": paket_sha, "manifest": str(m),
                                  "stand": lies_stand(stand), "dateien": paketdateien}
    if welt is not None:
        if fall is None or paket is None:
            raise ValueError("Nachfahrwelt braucht ihren Fall und ihr Paket")
        protokoll = kopiere(welt / "nachfahren.log", Path("welt/nachfahren.log"))
        bindung = kopiere(welt / "nachfahrbindung", Path("welt/nachfahrbindung"))
        if not any(z.startswith(f"NACHGEFAHREN: {fall.name},") for z in protokoll.read_text().splitlines()):
            raise ValueError("Nachfahrt des benannten Falls nicht abgeschlossen")
        stand = plan["nachfahrpaket"]["stand"]
        erwartet = " ".join((plan["nachfahrpaket"]["sha256"], stand["VOR"], stand["NACH"], stand["KERNSTAND_SHA256"]))
        if bindung.read_text().strip() != erwartet:
            raise ValueError("Nachfahrwelt gehoert zu einem anderen Paket")
        plan["nachfahrwelt"] = {"fallname": fall.name, "protokoll": str(protokoll), "bindung": str(bindung)}
    plan["dateien"] = dict(sorted(dateien.items()))
    plan["inventar"].sort(key=lambda z: (z["bestand"], z["police_id"], z["punkt"]))
    identitaeten = [(z["bestand"], z["police_id"], z["punkt"]) for z in plan["inventar"]]
    if len(identitaeten) != len(set(identitaeten)):
        raise ValueError("doppelte Bestands-/Policen-/Punktidentitaet im Plan")
    pfad = ziel / ("plan-vorbereitung.json" if fall is not None else "plan.json")
    pfad.write_bytes(kanonisch(plan))
    pfad.chmod(0o400)
    return pfad


def ergaenze_auftraege(vorplan: Path, auftraege: Path) -> Path:
    """Den Vorplan unveraendert behalten; erst der Abschluss wird verglichen."""
    if (auftraege.is_symlink() or any(p.is_symlink() for p in auftraege.parents)
            or auftraege.name.startswith(".env") or auftraege.suffix != ".json"):
        raise ValueError("Auftragsdatei ist keine erlaubte JSON-Eingabe")
    plan_roh, auftrag_roh = vorplan.read_bytes(), auftraege.read_bytes()
    plan, daten = json.loads(plan_roh), json.loads(auftrag_roh)
    if not plan.get("fallaufrufe") or "fallauftraege" in plan:
        raise ValueError("nur einen offenen Fall-Vorplan abschliessen")
    if (type(daten.get("schema_version")) is not int or daten["schema_version"] != 1
            or daten["vorplan_sha256"] != hashlib.sha256(plan_roh).hexdigest()
            or daten["eingaben"] != plan["dateien"]):
        raise ValueError("Auftragsaufnahme gehoert zu einem anderen Vorplan")
    for pfad, hashwert in plan["dateien"].items():
        if hashlib.sha256(Path(pfad).read_bytes()).hexdigest() != hashwert:
            raise ValueError(f"Eingabe vor Planabschluss geaendert: {pfad}")
    pfad = str(auftraege.resolve())
    if pfad in plan["dateien"]:
        raise ValueError("Auftragsdatei war schon ein Vorplaneingang")
    plan["dateien"][pfad] = hashlib.sha256(auftrag_roh).hexdigest()
    plan["dateien"] = dict(sorted(plan["dateien"].items()))
    plan["fallauftraege"] = {"datei": pfad, "system_alt": daten["system_alt"],
                              "exporthelfer_sha256": daten["exporthelfer_sha256"]}
    ziel = vorplan.with_name("plan.json")
    with ziel.open("xb") as f:
        f.write(kanonisch(plan))
    ziel.chmod(0o400)
    return ziel


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bestand", type=Path)
    p.add_argument("--welt", type=Path)
    p.add_argument("--config", type=Path)
    p.add_argument("--stichtag", action="append")
    p.add_argument("--konvention")
    p.add_argument("--fall", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--vorplan", type=Path)
    p.add_argument("--auftraege", type=Path)
    a = p.parse_args()
    if a.vorplan is not None or a.auftraege is not None:
        if a.vorplan is None or a.auftraege is None or any(
            v is not None for v in (a.bestand, a.welt, a.config, a.stichtag, a.konvention, a.fall, a.out)
        ):
            p.error("Planabschluss: nur --vorplan und --auftraege gemeinsam angeben")
        print(ergaenze_auftraege(a.vorplan, a.auftraege))
        return
    if a.welt is not None:
        if a.bestand is not None or a.config is not None or a.fall is None:
            p.error("Nachfahrwelt: --welt und --fall, kein --bestand/--config")
        if any(v is None for v in (a.stichtag, a.konvention, a.out)):
            p.error("Nachfahrwelt: ausdrueckliche --stichtag, --konvention und --out angeben")
        bestaende = [{"name": "nachfahrwelt", "lauf": weltbestand(a.welt),
                     "config": a.welt / "daten/configs/bestand.toml",
                     "stichtage": a.stichtag, "konvention": a.konvention}]
        for name, verzeichnis in (("fall_anfang", "bestand"), ("fall_folge", "bestand-nach")):
            lauf = a.fall / "abgeleitet" / verzeichnis
            manifest = lies_manifest(lauf)
            bestaende.append({"name": name, "lauf": lauf,
                              "config": a.fall / "abgeleitet/bestand-config/bestand_gesamt.toml",
                              "stichtage": [manifest["horizont"]], "konvention": a.konvention})
        print(baue_plan(a.out, bestaende, fall=a.fall, paket=a.welt / "nachfahrpaket", welt=a.welt))
        return
    if any(v is None for v in (a.bestand, a.config, a.stichtag, a.konvention, a.out)):
        p.error("Planaufbau: --bestand, --config, --stichtag, --konvention und --out angeben")
    print(baue_plan(a.out, [{"name": "vollbestand", "lauf": a.bestand,
                           "config": a.config, "stichtage": a.stichtag,
                           "konvention": a.konvention}], fall=a.fall))


if __name__ == "__main__":
    main()
