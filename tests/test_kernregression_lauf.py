"""Fehlversuche sperren den vorherigen Regressionsledger.

Diese CLI-Proben rechnen keine Kernregression und zeichnen nichts.

Knoten: system/assurance
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from rechner_pipeline.gates._common import Eingangsbindung
from rechner_pipeline.gates.kernregression_lauf import eingangsinventar
from tests.test_kernregression_export import CONFIG, HORIZONT, REPO_ROOT, _helfer, bundle, config, lauf, _fortschreibung, plan


def test_inventar_wird_aus_dem_vollstaendigen_bundle_erneut_rekonstruiert(plan):
    daten = json.loads(plan.read_bytes())
    bindung = Eingangsbindung(plan.parent)
    assert eingangsinventar(daten, bindung) == daten["inventar"]
    assert len(bindung.als_beleg()) == len(daten["dateien"])
    daten["inventar"] = []
    # Der Leser folgt den Rohdaten, auch wenn ein Producer null behauptet.
    assert eingangsinventar(daten, Eingangsbindung(plan.parent))


@pytest.mark.parametrize("zielart", ["fall", "linie"])
@pytest.mark.parametrize("fehler", ["pflicht", "unbekannt", "gegenseitig", "request", "abgekuerzt", "frueher_typfehler", "gleich", "abgekuerzt_gleich"])
def test_jeder_fehlversuch_ersetzt_den_alten_gruenen_ledger(tmp_path, zielart, fehler):
    bereich = tmp_path / zielart
    diagnose = bereich / "abgeleitet/diagnostics"
    diagnose.mkdir(parents=True)
    (bereich / ("eingang.json" if zielart == "fall" else "linie.json")).write_text("{}")
    ledger = diagnose / "kernregression_lauf.gate.json"
    ledger.write_text(json.dumps({"status": "passed", "alte_marke": True}))
    args = ["--" + zielart, str(bereich)]
    if fehler == "unbekannt":
        args += ["--erfunden"]
    elif fehler == "abgekuerzt":
        args = ["--fa" if zielart == "fall" else "--lin", str(bereich), "--erfunden"]
    elif fehler == "frueher_typfehler":
        args = ["--repo-root", str(tmp_path / "fremd"),
                "--fa" if zielart == "fall" else "--lin", str(bereich)]
    elif fehler in {"gleich", "abgekuerzt_gleich"}:
        option = zielart if fehler == "gleich" else {"fall": "fa", "linie": "lin"}[zielart]
        args = ["--repo-root", str(tmp_path / "fremd"), f"--{option}={bereich}"]
    elif fehler == "gegenseitig":
        args += ["--" + ("linie" if zielart == "fall" else "fall"), str(bereich)]
    elif fehler == "request":
        request = tmp_path / "request.json"
        request.write_text(json.dumps({zielart: str(bereich)}))
        args = ["--request-json", str(request)]
    ergebnis = subprocess.run(
        [sys.executable, "-m", "rechner_pipeline.gates.kernregression_lauf", *args],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "src"),
                           "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, timeout=30)
    ausgabe = json.loads(ergebnis.stdout)
    assert ergebnis.returncode == ausgabe["exit_code"] == 2, ergebnis.stderr
    neu = json.loads(ledger.read_bytes())
    assert neu["status"] == "failed" and "alte_marke" not in neu


def test_fremdes_diagnoseverzeichnis_laesst_keinen_alten_erfolg_stehen(tmp_path):
    bereich = tmp_path / "fall"
    bereich.mkdir()
    (bereich / "eingang.json").write_text("{}")
    diagnose = bereich / "abgeleitet/diagnostics"
    diagnose.mkdir(parents=True)
    ledger = diagnose / "kernregression_lauf.gate.json"
    ledger.write_text('{"status":"passed"}')
    result = subprocess.run(
        [sys.executable, "-m", "rechner_pipeline.gates.kernregression_lauf",
         "--fall", str(bereich), "--repo-root", str(REPO_ROOT),
         "--plan", "x", "--alt", "y", "--neu", "z",
         "--diagnostics-dir", str(tmp_path / "anders")],
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 2, result.stderr
    assert json.loads(ledger.read_bytes())["status"] == "failed"
