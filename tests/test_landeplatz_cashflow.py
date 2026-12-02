"""Cashflow als eigene, beidseitig bewachte Schicht der PLV (ADR-033).

W1 verbietet fremde Schichten, W2 verbietet fremden Codezugriff aus src,
werkzeuge und system. Eigene interne Importe sind erlaubt.

Knoten: system/architektur
"""

import ast
import hashlib
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

WURZEL = Path(__file__).resolve().parents[1]
LANDEPLATZ = WURZEL / "src" / "rechner_pipeline" / "cashflow"
NACHBARN = ("src", "werkzeuge", "system")


def _namen(quelle: str) -> list:
    """Absolut importierte Modulnamen und alle Zeichenketten einer Datei.

    Bei ``from a import b`` zaehlen ``a`` und ``a.b``, weil ``b`` ein
    Untermodul sein kann (``from rechner_pipeline import cashflow``). Zeichenketten
    zaehlen mit, damit ein Laden ueber importlib oder ueber einen Pfad nicht
    an der Wache vorbeigeht. Relative Importe bleiben im eigenen Paket und
    zaehlen nicht.
    """
    namen = []
    for knoten in ast.walk(ast.parse(quelle)):
        if isinstance(knoten, ast.Import):
            namen += [a.name for a in knoten.names]
        elif isinstance(knoten, ast.ImportFrom) and knoten.level == 0 and knoten.module:
            namen.append(knoten.module)
            namen += [f"{knoten.module}.{a.name}" for a in knoten.names]
        elif (isinstance(knoten, ast.Constant) and isinstance(knoten.value, str)
              and any(t in knoten.value for t in (".", "/", "\\"))):
            namen.append(knoten.value)
    return namen


def _aus_dem_system(name: str) -> bool:
    return (name == "rechner_pipeline" or name.startswith("rechner_pipeline.")) and not (
        name == "rechner_pipeline.cashflow" or name.startswith("rechner_pipeline.cashflow."))


def _auf_den_landeplatz(name: str) -> bool:
    n = name.replace("\\", "/")
    return n == "cashflow" or n.startswith(("cashflow.", "rechner_pipeline.cashflow")) or "rechner_pipeline/cashflow" in n


def befunde_w1(ordner: Path) -> list:
    """W1: Importe aus rechner_pipeline im Landeplatz."""
    return [f"{datei.relative_to(ordner)}: {name}"
            for datei in sorted(ordner.rglob("*.py"))
            for name in _namen(datei.read_text(encoding="utf-8"))
            if _aus_dem_system(name)]


def befunde_w2(wurzel: Path) -> list:
    """W2: Importe des Landeplatzes aus src/, werkzeuge/ und system/."""
    return [f"{datei.relative_to(wurzel)}: {name}"
            for teil in NACHBARN
            for datei in sorted((wurzel / teil).rglob("*.py"))
            if not datei.is_relative_to(wurzel / "src" / "rechner_pipeline" / "cashflow")
            for name in _namen(datei.read_text(encoding="utf-8"))
            if _auf_den_landeplatz(name)]


def _probe():
    spec = importlib.util.spec_from_file_location(
        "landeplatz_cashflow_probe", LANDEPLATZ / "probe.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


# --- die zwei Wachen am echten Baum -------------------------------------------

def test_w1_landeplatz_importiert_nichts_aus_rechner_pipeline():
    assert sorted(p.name for p in LANDEPLATZ.rglob("*.py")), "Landeplatz ohne Python-Datei"
    assert befunde_w1(LANDEPLATZ) == []


def test_w2_kein_nachbar_importiert_den_landeplatz():
    gelesen = sum(1 for teil in NACHBARN for _ in (WURZEL / teil).rglob("*.py"))
    assert gelesen > 100, f"nur {gelesen} Dateien gelesen"
    assert befunde_w2(WURZEL) == []


# --- Gegenproben: jede Wache meldet, was sie verbietet -------------------------

@pytest.mark.parametrize("quelle, gemeldet", [
    ("import rechner_pipeline.kern\n", ["rechner_pipeline.kern"]),
    ("from rechner_pipeline.bestand import parquet_io\n",
     ["rechner_pipeline.bestand", "rechner_pipeline.bestand.parquet_io"]),
    ("from rechner_pipeline import kern\n", ["rechner_pipeline", "rechner_pipeline.kern"]),
    ("import rechner_pipeline\n", ["rechner_pipeline"]),
    ("import importlib\nimportlib.import_module('rechner_pipeline.kern')\n",
     ["rechner_pipeline.kern"]),
])
def test_w1_meldet_einen_import_aus_dem_system(tmp_path, quelle, gemeldet):
    (tmp_path / "rechenwerk.py").write_text("import pandas as pd\n" + quelle, encoding="utf-8")
    assert befunde_w1(tmp_path) == [f"rechenwerk.py: {n}" for n in gemeldet]


def test_w1_laesst_fremde_bibliotheken_zu(tmp_path):
    (tmp_path / "rechenwerk.py").write_text(
        "import numpy as np\nimport pandas as pd\nfrom pathlib import Path\n", encoding="utf-8")
    assert befunde_w1(tmp_path) == []


@pytest.mark.parametrize("teil, quelle, gemeldet", [
    ("src", "from rechner_pipeline.cashflow import probe\n", ["rechner_pipeline.cashflow", "rechner_pipeline.cashflow.probe"]),
    ("src", "from rechner_pipeline import cashflow\n", ["rechner_pipeline.cashflow"]),
    ("werkzeuge", "from rechner_pipeline import cashflow as cf\n", ["rechner_pipeline.cashflow"]),
    ("werkzeuge", "import importlib.util\n"
                  "importlib.util.spec_from_file_location('p', 'src/rechner_pipeline/cashflow/probe.py')\n",
     ["src/rechner_pipeline/cashflow/probe.py"]),
    ("system", "import cashflow.probe\n", ["cashflow.probe"]),
])
def test_w2_meldet_einen_import_des_landeplatzes(tmp_path, teil, quelle, gemeldet):
    for t in NACHBARN:
        (tmp_path / t).mkdir()
    (tmp_path / teil / "modul.py").write_text(quelle, encoding="utf-8")
    assert befunde_w2(tmp_path) == [f"{teil}/modul.py: {n}" for n in gemeldet]


@pytest.mark.parametrize("quelle", ["from .cashflow import x\n", "from . import cashflow\n"])
def test_w2_laesst_relative_importe_im_eigenen_paket_zu(tmp_path, quelle):
    for t in NACHBARN:
        (tmp_path / t).mkdir()
    (tmp_path / "src" / "modul.py").write_text(quelle, encoding="utf-8")
    assert befunde_w2(tmp_path) == []


# --- die Probe ------------------------------------------------------------------

def test_probe_liefert_die_beitragsreihe_und_liest_nur(tmp_path):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2027, 2026, 2026], "beitrag": [50.0, 100.0, 200.0],
                  "vertrag": ["c", "a", "b"]}).to_parquet(pfad)
    vorher = hashlib.sha256(pfad.read_bytes()).hexdigest()
    assert _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag") == {2026: 300.0, 2027: 50.0}
    assert hashlib.sha256(pfad.read_bytes()).hexdigest() == vorher


def test_probe_verweigert_einen_leeren_beitrag(tmp_path):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2026, 2026], "beitrag": [100.0, None]}).to_parquet(pfad)
    with pytest.raises(ValueError, match="leere Werte"):
        _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")


@pytest.mark.parametrize("jahre", [[2026, None], [None, None]])
def test_probe_verweigert_ein_leeres_jahr(tmp_path, jahre):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": jahre, "beitrag": [100.0, 200.0]}).to_parquet(pfad)
    with pytest.raises(ValueError, match="'jahr' hat leere Werte"):
        _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")


@pytest.mark.parametrize("jahre", [[2026.0, 2026.5], [True, False]])
def test_probe_verweigert_ein_jahr_das_keine_ganze_zahl_ist(tmp_path, jahre):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": jahre, "beitrag": [100.0, 200.0]}).to_parquet(pfad)
    with pytest.raises(ValueError, match="'jahr' hat einen Wert, der kein ganzes Jahr ist"):
        _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")


@pytest.mark.parametrize("beitraege", [["100", "200"], [True, False]])
def test_probe_verweigert_eine_nicht_numerische_beitragsspalte(tmp_path, beitraege):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2026, 2026], "beitrag": beitraege}).to_parquet(pfad)
    with pytest.raises(ValueError, match="'beitrag' ist nicht numerisch"):
        _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")


def test_probe_nennt_nur_beobachtete_jahre_als_int_aufsteigend(tmp_path):
    pfad = tmp_path / "bestand.parquet"
    jahre = pd.Categorical(["2027", "2026"], categories=["2027", "2026", "2025"])
    pd.DataFrame({"jahr": jahre, "beitrag": [50.0, 100.0]}).to_parquet(pfad)
    assert pd.read_parquet(pfad)["jahr"].dtype == "category"
    reihe = _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")
    assert list(reihe.items()) == [(2026, 100.0), (2027, 50.0)]
    assert [type(j) for j in reihe] == [int, int]


def test_w1_erlaubt_eigene_interne_importe(tmp_path):
    (tmp_path / "modell.py").write_text(
        "from . import probe\nimport rechner_pipeline.cashflow.probe\n", encoding="utf-8")
    assert befunde_w1(tmp_path) == []


def test_w2_nimmt_eigene_module_aus(tmp_path):
    ort = tmp_path / "src/rechner_pipeline/cashflow"
    ort.mkdir(parents=True)
    (ort / "modell.py").write_text("import rechner_pipeline.cashflow.probe\n", encoding="utf-8")
    assert befunde_w2(tmp_path) == []
