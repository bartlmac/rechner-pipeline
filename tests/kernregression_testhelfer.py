"""Echter kleiner Regressionslauf fuer die Autorisierungs-Fixtures der Suite.

Diese Fixtures vergleichen den sauberen HEAD mit sich selbst. Sie belegen
keine Aenderung und ersetzen weder die Fallregression noch einen vom Menschen
benannten Vollbestand. Bestand, beide Exporte, Produzent und Belegleser sind
echt; es gibt keine Ausnahme oder abgeschaltete Pruefung.

Knoten: system/assurance
"""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from rechner_pipeline.gates._provenienz import git_stand
from rechner_pipeline.models import kernabnahme as ka


@lru_cache(maxsize=4)
def _exporte(repo: Path, commit: str) -> tuple[Path, Path, Path]:
    import datetime as dt
    from rechner_pipeline.bestand.config import load_config
    from rechner_pipeline.bestand.parquet_io import write_portfolio
    from tests.zugangsstrom import bestand_aus_zugangsstrom

    ort = Path(tempfile.mkdtemp(prefix="suite-kernregression-"))
    config = ort / "bestand.toml"
    text = (repo / "plv/configs/bestand_klv.toml").read_text(encoding="utf-8")
    config.write_text(re.sub(r"^neuzugang_pro_jahr = \d+$", "neuzugang_pro_jahr = 1", text,
                             flags=re.M), encoding="utf-8")
    basis = bestand_aus_zugangsstrom(load_config(config), bis=dt.date(2020, 1, 1))
    assert len(basis) > 0
    write_portfolio(basis, ort / "basis.parquet")
    umgebung = {**os.environ, "PYTHONPATH": str(repo / "src"), "PYTHONDONTWRITEBYTECODE": "1"}

    def lauf(*args):
        ergebnis = subprocess.run([sys.executable, *map(str, args)], cwd=ort,
                                  env=umgebung, capture_output=True, text=True, timeout=120)
        assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr

    lauf("-m", "rechner_pipeline.bestand.cli_fortschreibung", "--config", config,
         "--portfolio", ort / "basis.parquet", "--bis", "2020-01-01", "--out-dir", ort / "bestand")
    lauf(repo / "werkzeuge/welt/kernregression_plan.py", "--bestand", ort / "bestand", "--config", config,
         "--stichtag", "2020-01-01", "--konvention", "monatsgenau", "--out", ort / "daten")
    plan = ort / "daten/plan.json"
    for seite in ("alt", "neu"):
        lauf(repo / "werkzeuge/welt/kernregression_export.py", "--plan", plan,
             "--repo-root", repo, "--out", ort / f"{seite}.json")
    assert git_stand(repo)["commit"] == commit
    return plan, ort / "alt.json", ort / "neu.json"


def bereite_regression(bereich: Path, repo: Path) -> None:
    """Den erzeugten Aenderungsbeleg durch den echten Regressionsproducer ergaenzen."""
    import json
    from rechner_pipeline.gates import kernregression_lauf
    from rechner_pipeline.models.standabnahme import bereich_art

    aenderung = json.loads((bereich / ka.AENDERUNG_RELATIV).read_bytes())
    git = aenderung["git"]
    assert git["dirty"] == "nein", "Abnahme-Fixtures brauchen einen sauberen, inhaltsgleichen Pruefbaum"
    assert git["aktuell"] == git["referenz_commit"], "Diese Fixture prueft HEAD gegen HEAD"
    plan, alt, neu = _exporte(repo.resolve(), git["aktuell"])
    resultat = kernregression_lauf.main([
        "--" + bereich_art(bereich), str(bereich), "--repo-root", str(repo),
        "--plan", str(plan), "--alt", str(alt), "--neu", str(neu)])
    assert resultat.exit_code == 0, resultat.errors
