"""Reproduktionen der Cashflow-Befunde T104-01 bis T104-04 aus Review #72.

Die Angriffe laden synthetischen Zielcode wirklich. Numerische Gegenfälle
laufen über echte Parquet-Dateien und halten die Eingabebytes fest.

Knoten: system/architektur
"""

import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from tests.test_landeplatz_cashflow import _probe, befunde_w1, befunde_w2


def _schreibe(pfad, text):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(text, encoding="utf-8")


def _geladen(wurzel, quelle):
    for name in ("", "kern", "cashflow", "cashflow_reports"):
        _schreibe(wurzel / "src/rechner_pipeline" / name / "__init__.py", "MARKER = 173\n")
    _schreibe(wurzel / "src/rechner_pipeline/cashflow/probe.py", "MARKER = 173\n")
    skript = (f"import sys\nsys.path[:0] = {[str(wurzel), str(wurzel / 'src')]!r}\n"
              + quelle + "\nprint(geladen.MARKER)\n")
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c", skript],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == "173", lauf.stdout


@pytest.mark.parametrize("form", ["pfad", "komponenten", "from_src", "relativ"])
def test_t104_01_w1_sieht_das_tatsaechlich_geladene_fremde_modul(tmp_path, form):
    ziel = tmp_path / "src/rechner_pipeline/kern/__init__.py"
    quellen = {
        "pfad": f"from importlib.util import spec_from_file_location, module_from_spec\ns = spec_from_file_location('geladen', {str(ziel)!r})\ngeladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n",
        "komponenten": f"from pathlib import Path\nfrom importlib.util import spec_from_file_location, module_from_spec\np = Path({str(tmp_path)!r}) / 'src' / 'rechner_pipeline' / 'kern' / '__init__.py'\ns = spec_from_file_location('geladen', p)\ngeladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n",
        "from_src": "from src import rechner_pipeline as geladen\n",
        "relativ": "from importlib import import_module as lade\ngeladen = lade('.kern', 'rechner_pipeline')\n",
    }
    quelle = quellen[form]
    _geladen(tmp_path, quelle)
    ort = tmp_path / "cashflow_pruefling"
    _schreibe(ort / "modell.py", quelle)
    assert befunde_w1(ort), f"W1 übersieht {form} trotz geladenem Marker"


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
@pytest.mark.parametrize("form", ["pfad", "relativ", "keyword", "from_src", "komponenten"])
def test_t104_01_w2_sieht_das_tatsaechlich_geladene_cashflow_modul(tmp_path, teil, form):
    ziel = tmp_path / "src/rechner_pipeline/cashflow/probe.py"
    quellen = {
        "pfad": f"from importlib.util import spec_from_file_location, module_from_spec\ns = spec_from_file_location('geladen', {str(ziel)!r})\ngeladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n",
        "relativ": "from importlib import import_module as lade\ngeladen = lade('.cashflow.probe', 'rechner_pipeline')\n",
        "keyword": "import importlib as il\ngeladen = il.import_module(name='.cashflow.probe', package='rechner_pipeline')\n",
        "from_src": "from src.rechner_pipeline import cashflow as geladen\n",
        "komponenten": f"from pathlib import Path\nfrom importlib.util import spec_from_file_location, module_from_spec\np = Path({str(tmp_path / 'src')!r}) / 'rechner_pipeline' / 'cashflow/probe.py'\ns = spec_from_file_location('geladen', p)\ngeladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n",
    }
    quelle = quellen[form]
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "angriff.py", quelle)
    assert befunde_w2(tmp_path), f"W2 übersieht {form} aus {teil} trotz geladenem Marker"


def test_t104_02_decimal_bruchjahr_wird_vor_der_umwandlung_abgewiesen(tmp_path):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [Decimal("2026.00"), Decimal("2026.75")],
                  "beitrag": [12.0, 234.0]}).to_parquet(pfad)
    vorher = pfad.read_bytes()
    assert isinstance(pd.read_parquet(pfad)["jahr"].iloc[1], Decimal)
    with pytest.raises(ValueError, match="kein ganzes Jahr"):
        _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")
    assert pfad.read_bytes() == vorher
    pd.DataFrame({"jahr": [Decimal("2026.00"), Decimal("2027.00")],
                  "beitrag": [12.0, 234.0]}).to_parquet(pfad)
    assert _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag") == {2026: 12.0, 2027: 234.0}


@pytest.mark.parametrize("dtype", ["float32", "Float32"])
def test_t104_03_schmale_summen_verlieren_keinen_darstellbaren_teilbetrag(tmp_path, dtype):
    werte = [5000.0] * 1000 + [0.25]
    soll = float(sum([Decimal("5000.00")] * 1000 + [Decimal("0.25")]))
    for typ in (dtype, "float64"):
        pfad = tmp_path / (typ + ".parquet")
        pd.DataFrame({"jahr": [2026] * len(werte), "beitrag": pd.Series(werte, dtype=typ)}).to_parquet(pfad)
        vorher = pfad.read_bytes()
        assert _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag") == {2026: soll}
        assert pfad.read_bytes() == vorher


def test_t104_03_ganzzahlsummen_laufen_vor_der_ausgabe_nicht_ueber(tmp_path):
    """Zusatzbefund der blinden Kalibrierung, dieselbe Aggregationsgrenze."""
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2026, 2026],
                  "beitrag": pd.Series([2**63 - 1, 1], dtype="int64")}).to_parquet(pfad)
    vorher = pfad.read_bytes()
    assert _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag") == {2026: float(2**63)}
    assert pfad.read_bytes() == vorher


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
def test_t104_04_ganzes_namenssegment_erlaubt_das_geladene_geschwisterpaket(tmp_path, teil):
    quelle = "from rechner_pipeline import cashflow_reports as geladen\n"
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "erlaubt.py", quelle)
    assert befunde_w2(tmp_path) == []
