"""Der Export bindet P-B1-Tabellen und deckt auch terminale Policen ab.

Knoten: system/assurance
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from tests.test_bestand_abschluss import (
    CONFIG, HORIZONT, REPO_ROOT, _fortschreibung, bundle, config, lauf,
)
from rechner_pipeline.bestand.parquet_io import read_portfolio
from rechner_pipeline.qa.kernregression import vergleiche


def _helfer(name):
    pfad = REPO_ROOT / "werkzeuge" / "welt" / f"kernregression_{name}.py"
    if str(pfad.parent) not in sys.path:
        sys.path.insert(0, str(pfad.parent))
    spez = importlib.util.spec_from_file_location(f"kernregression_{name}", pfad)
    modul = importlib.util.module_from_spec(spez)
    spez.loader.exec_module(modul)
    return modul


@pytest.mark.parametrize("cache_extern", [False, True])
def test_exporthelfer_verweigert_ausgefuehrten_bytecode_anderer_quellen(tmp_path, monkeypatch, cache_extern):
    """Unveraenderte .py-Hashes belegen keine passende importierte .pyc."""
    import hashlib
    import marshal
    import os
    import shutil
    import struct
    import subprocess

    if cache_extern:
        prefix = str(tmp_path / "cache")
        monkeypatch.setattr(sys, "pycache_prefix", prefix)
        monkeypatch.setenv("PYTHONPYCACHEPREFIX", prefix)

    for name in ("kernregression_export.py", "kernregression_auftraege.py"):
        shutil.copyfile(REPO_ROOT / "werkzeuge/welt" / name, tmp_path / name)
    quelle = tmp_path / "kernregression_auftraege.py"
    roh = quelle.read_bytes()
    probe = "import kernregression_export as e; print(e.helfer_hash())"
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "src") + os.pathsep + str(tmp_path),
           "PYTHONDONTWRITEBYTECODE": "1"}

    def lauf():
        return subprocess.run([sys.executable, "-c", probe], env=env, cwd=tmp_path,
                              capture_output=True, text=True, timeout=30)

    kontrolle = lauf()
    assert kontrolle.returncode == 0, kontrolle.stderr
    cache = Path(importlib.util.cache_from_source(str(quelle)))
    cache.parent.mkdir(parents=True)
    st = quelle.stat()
    code = compile(roh + b"\ndef kodieren(wert):\n    return 0.0\n", str(quelle), "exec")
    cache.write_bytes(importlib.util.MAGIC_NUMBER + struct.pack("<III", 0, int(st.st_mtime), st.st_size)
                      + marshal.dumps(code))
    angriff = lauf()
    assert hashlib.sha256(quelle.read_bytes()).digest() == hashlib.sha256(roh).digest()
    assert angriff.returncode != 0 and "Bytecode" in angriff.stderr, angriff.stdout + angriff.stderr


@pytest.fixture(scope="module")
def plan(tmp_path_factory, bundle):
    ziel = tmp_path_factory.mktemp("regression") / "beleg"
    return _helfer("plan").baue_plan(ziel, [{
        "name": "vollbestand", "lauf": bundle, "config": CONFIG,
        "stichtage": ["2016-01-01", HORIZONT.isoformat()], "konvention": "monatsgenau",
    }])


def test_export_deckt_jede_stammpolice_an_jedem_auftragspunkt_ab(plan, bundle):
    helper = _helfer("export")
    a = helper.exportiere(plan, REPO_ROOT)
    n = helper.exportiere(plan, REPO_ROOT)
    daten = json.loads(plan.read_bytes())
    stamm = read_portfolio(bundle / "bestand_gesamt.parquet")
    assert len(a["werte"]) == len(stamm) * 2
    assert any(z["werte"] == {"bewertet": False} for z in a["werte"])
    ergebnis = vergleiche(a, n, inventar=daten["inventar"])
    assert ergebnis["vertraege_geprueft"] == len(stamm)
    assert ergebnis["abweichungen"] == []
    assert a["laufumgebung"] == n["laufumgebung"]


def test_export_verweigert_eine_verlorene_aktive_bewertungszeile(plan, monkeypatch):
    helper = _helfer("export")
    original = helper.einzelwerte_am

    def gekuerzt(*args, **kwargs):
        return original(*args, **kwargs)[1:]

    monkeypatch.setattr(helper, "einzelwerte_am", gekuerzt)
    with pytest.raises(ValueError, match="In-force-Bestand"):
        helper.exportiere(plan, REPO_ROOT)


def test_export_verweigert_geaenderte_configbytes_vor_der_bewertung(plan, tmp_path):
    daten = json.loads(plan.read_bytes())
    config_pfad = tmp_path / "bestand.toml"
    config_pfad.write_bytes(CONFIG.read_bytes() + b"\n# anderer Stand\n")
    alt = daten["bestaende"][0]["rollen"]["config"]
    daten["bestaende"][0]["rollen"]["config"] = str(config_pfad)
    daten["dateien"][str(config_pfad)] = daten["dateien"].pop(alt)
    geaendert = tmp_path / "plan.json"
    geaendert.write_text(json.dumps(daten))
    with pytest.raises(ValueError, match="stimmt nicht mit dem Plan"):
        _helfer("export").exportiere(geaendert, REPO_ROOT)


@pytest.mark.parametrize("feld", ["produkt", "tarif_generation", "status", "leistung",
                                   "deckungskapital", "rueckkaufswert", "korrekturschicht",
                                   "vs_bfr", "jahresbeitrag", "bzb_jahr", "bu_leistungsbezug"])
def test_export_verweigert_jede_verlorene_zugesagte_groesse(plan, monkeypatch, feld):
    helper = _helfer("export")
    original = helper.einzelwerte_am

    def ohne_groesse(*args, **kwargs):
        return [{k: v for k, v in z.items() if k != feld} for z in original(*args, **kwargs)]

    monkeypatch.setattr(helper, "einzelwerte_am", ohne_groesse)
    with pytest.raises(ValueError, match="Bewertungsumfang"):
        helper.exportiere(plan, REPO_ROOT)


@pytest.mark.parametrize("feld,wert", [("deckungskapital", True), ("jahresbeitrag", "10.0"),
                                        ("leistung", float("nan")), ("status", 1),
                                        ("bu_leistungsbezug", 1)])
def test_export_verweigert_falsche_typen_und_nichtendliche_groessen(plan, monkeypatch, feld, wert):
    helper = _helfer("export")
    original = helper.einzelwerte_am

    def falsch(*args, **kwargs):
        return [{**z, feld: wert} for z in original(*args, **kwargs)]

    monkeypatch.setattr(helper, "einzelwerte_am", falsch)
    with pytest.raises(ValueError, match="Bewertungsumfang"):
        helper.exportiere(plan, REPO_ROOT)


def test_plan_und_export_unterstuetzen_den_bestehenden_migrations_lauftyp(bundle, tmp_path):
    import datetime as dt
    import shutil

    from rechner_pipeline.bestand.manifest import (
        ERZEUGER_MIGRATIONSZUGANG, rollen_dateien, schreibe_manifest,
    )
    from rechner_pipeline.bestand.vorbedingungen import lies_und_pruefe_pb1

    migration = tmp_path / "migrationszugang"
    shutil.copytree(bundle, migration)
    (migration / "bestand_gesamt.parquet").rename(migration / "bestand.parquet")
    ausgaben = sorted(migration.glob("*.parquet"))
    schreibe_manifest(migration, horizont=HORIZONT, neuzugang_ab=None,
                       config_pfad=CONFIG, ausgaben=ausgaben,
                       erzeuger=ERZEUGER_MIGRATIONSZUGANG)
    rollen = {r: migration / name for r, name in rollen_dateien(ERZEUGER_MIGRATIONSZUGANG).items()
              if (migration / name).is_file()}
    rollen["config"] = CONFIG
    manifest = json.loads((migration / "laufmanifest.json").read_bytes())
    _tabellen, _mengen, fehler, usage = lies_und_pruefe_pb1(rollen, bis=HORIZONT, manifest=manifest)
    assert fehler == usage == [], (fehler, usage)
    plan_pfad = _helfer("plan").baue_plan(tmp_path / "migrationsplan", [{
        "name": "vollbestand", "lauf": migration, "config": CONFIG,
        "stichtage": [HORIZONT.isoformat()], "konvention": "monatsgenau",
    }])
    plan_daten = json.loads(plan_pfad.read_bytes())
    assert Path(plan_daten["bestaende"][0]["rollen"]["portfolio"]).name == "bestand.parquet"
    ergebnis = _helfer("export").exportiere(plan_pfad, REPO_ROOT)
    assert len(ergebnis["werte"]) == len(read_portfolio(migration / "bestand.parquet"))
