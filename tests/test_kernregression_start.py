"""Auch vor der Rechnung abgebrochene neue Starts sperren den alten Erfolg.

Knoten: system/assurance
"""
import ast
import json
import os
import subprocess
import sys

import pytest

from tests.test_kernregression_export import REPO_ROOT
from tests.test_kernregression_export import _helfer


@pytest.mark.parametrize("relativ", [
    "src/rechner_pipeline/gates/kernregression_lauf.py",
    "werkzeuge/welt/kernregression_start.py",
])
def test_fehlstart_nutzt_keine_private_argparse_schnittstelle(relativ):
    # Statische Ratsche: die Tupelform ist kein versionsstabiler Vertrag.
    baum = ast.parse((REPO_ROOT / relativ).read_text())
    assert not [k for k in ast.walk(baum)
                if isinstance(k, ast.Attribute) and k.attr == "_get_option_tuples"]


@pytest.mark.parametrize("fehler", ["ausgabe_liegt", "config_fehlt", "pflicht", "unbekannt", "falscher_neubaum", "gleich", "abgekuerzt_gleich"])
def test_aeusserer_fehlstart_sperrt_den_letzten_gruenen_ledger(tmp_path, fehler):
    linie = tmp_path / "vorlage"
    diag = linie / "abgeleitet/diagnostics"
    diag.mkdir(parents=True)
    (linie / "linie.json").write_text("{}")
    ledger = diag / "kernregression_lauf.gate.json"
    ledger.write_text('{"status":"passed","alte_marke":true}')
    out = tmp_path / "ausgabe"
    if fehler == "ausgabe_liegt":
        out.mkdir()
    args = ["--alt-baum", str(REPO_ROOT), "--neu-baum", str(REPO_ROOT),
            "--linie", str(linie), "--out", str(out), "--bestand", str(tmp_path / "bestand"),
            "--stichtag", "2026-01-01", "--konvention", "monatsgenau", "--begruendung", "Probe"]
    if fehler != "config_fehlt":
        args += ["--config", str(tmp_path / "bestand.toml")]
    if fehler == "pflicht":
        i = args.index("--begruendung")
        del args[i:i+2]
    elif fehler == "unbekannt":
        args[args.index("--linie")] = "--lin"
        args += ["--erfunden"]
    elif fehler == "falscher_neubaum":
        args[args.index("--neu-baum") + 1] = str(tmp_path / "fremd")
    elif fehler in {"gleich", "abgekuerzt_gleich"}:
        i = args.index("--linie")
        option = "--linie" if fehler == "gleich" else "--lin"
        args[i:i+2] = [f"{option}={linie}"]
        args += ["--erfunden"]
    r = subprocess.run([sys.executable, str(REPO_ROOT / "werkzeuge/welt/kernregression_start.py"), *args],
                       env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "src"),
                            "PYTHONDONTWRITEBYTECODE": "1"},
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 2, r.stdout + r.stderr
    aktuell = json.loads(ledger.read_bytes())
    assert aktuell["status"] == "failed" and "alte_marke" not in aktuell


def test_atomare_standfassung_bleibt_nach_zeigerwechsel_dieselbe_eingabe(tmp_path):
    daten = tmp_path / "daten"
    daten.mkdir()
    for name in ("stand-alt", "stand-neu"):
        (daten / name).mkdir()
        (daten / name / "probe").write_text(name)
    zeiger = daten / "stand"
    zeiger.symlink_to("stand-alt")
    gefroren = _helfer("plan").weltbestand(tmp_path)
    zeiger.unlink()
    zeiger.symlink_to("stand-neu")
    assert (gefroren / "probe").read_text() == "stand-alt"
    assert (zeiger / "probe").read_text() == "stand-neu"


@pytest.mark.parametrize("ziel", ["../fremd", "/tmp", "weiterer-link"])
def test_standzeiger_darf_keinen_fremden_eingang_oeffnen(tmp_path, ziel):
    daten = tmp_path / "daten"
    daten.mkdir()
    (daten / "weiterer-link").symlink_to("stand-fehlt")
    (daten / "stand").symlink_to(ziel)
    with pytest.raises(ValueError, match="unmittelbare Standfassung"):
        _helfer("plan").weltbestand(tmp_path)


def test_hilfe_startet_keinen_regressionslauf(tmp_path):
    linie = tmp_path / "vorlage"
    diagnose = linie / "abgeleitet/diagnostics"
    diagnose.mkdir(parents=True)
    (linie / "linie.json").write_text("{}")
    ledger = diagnose / "kernregression_lauf.gate.json"
    vorher = b'{"status":"passed","alte_marke":true}'
    ledger.write_bytes(vorher)
    r = subprocess.run([sys.executable, str(REPO_ROOT / "werkzeuge/welt/kernregression_start.py"),
                        "--linie", str(linie), "--help"], capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        timeout=30)
    assert r.returncode == 0 and "--stichtag" in r.stdout
    assert ledger.read_bytes() == vorher
