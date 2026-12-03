"""Zusätzliche Grenzfälle aus der unabhängigen Nachprüfung der Korrekturen.

Die Paketidentität wird über tatsächlich geladenen synthetischen Code
belegt; die Summe nahe der Typgrenze über eine unabhängige rationale Rechnung.

Knoten: system/architektur
"""

import subprocess
import sys
from fractions import Fraction

import pandas as pd
import pytest

from tests.test_cashflow_review import _geladen, _schreibe
from tests.test_landeplatz_cashflow import _probe, _aus_dem_system, _auf_den_landeplatz, befunde_w1, befunde_w2
from tests.schichtwache import ladeziele


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
@pytest.mark.parametrize("quelle", [
    'geladen = __import__("rechner_pipeline", fromlist=["cashflow"]).cashflow\n',
    'from builtins import __import__ as lade\ngeladen = lade("rechner_pipeline", fromlist=("cashflow",)).cashflow\n',
    'geladen = __import__("rechner_pipeline", None, None, ("cashflow",)).cashflow\n',
    'namen = ("cashflow",)\ngeladen = __import__("rechner_pipeline", fromlist=namen).cashflow\n',
])
def test_builtin_fromlist_macht_den_geladenen_cashflow_zugriff_sichtbar(tmp_path, teil, quelle):
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "angriff.py", quelle)
    assert befunde_w2(tmp_path)


@pytest.mark.parametrize("quelle", [
    'geladen = __import__("kern", globals(), locals(), (), 2)\n',
    'geladen = __import__("kern", globals=globals(), fromlist=(), level=2)\n',
    'stufe = 2\ngeladen = __import__("kern", globals(), locals(), (), stufe)\n',
])
def test_builtin_level_wird_im_tatsaechlichen_callerpaket_aufgeloest(tmp_path, quelle):
    _geladen(tmp_path, 'from rechner_pipeline import cashflow as geladen\n')
    ort = tmp_path / "src/rechner_pipeline/cashflow"
    _schreibe(ort / "angriff.py", quelle)
    skript = (f"import sys\nsys.path.insert(0, {str(tmp_path / 'src')!r})\n"
              "from rechner_pipeline.cashflow import angriff\nprint(angriff.geladen.MARKER)\n")
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c", skript],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == "173"
    assert befunde_w1(ort)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
def test_unabhaengiges_cashflow_paket_ist_kein_zielbefund_aber_braucht_inventar(tmp_path, teil):
    ziel = tmp_path / "src/independent/cashflow/probe.py"
    _schreibe(ziel, "MARKER = 173\n")
    quelle = ("from importlib.util import spec_from_file_location, module_from_spec\n"
              f"s = spec_from_file_location('geladen', {str(ziel)!r})\n"
              "geladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n")
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "erlaubt.py", quelle)
    assert not any(_auf_den_landeplatz(z) for z in ladeziele(quelle))
    befunde = befunde_w2(tmp_path)
    assert befunde and all("Inventar" in b for b in befunde)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
def test_cashflow_dokumente_und_parameter_sind_keine_codeimporte(tmp_path, teil):
    _schreibe(tmp_path / teil / "leser.py",
              'from pathlib import Path\nDATA = Path("plv/cashflow/config.json")\n')
    assert befunde_w2(tmp_path) == []


@pytest.mark.parametrize("werte", [[1e308, 1e308, -1e308], [1e308, -1e308, 1e308],
                                    [1e16, 1.0, -1e16]])
def test_darstellbare_summe_haengt_nicht_vom_zwischenueberlauf_ab(tmp_path, werte):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2026] * len(werte), "beitrag": werte}).to_parquet(pfad)
    vorher = pfad.read_bytes()
    soll = float(sum((Fraction(w) for w in werte), Fraction()))
    assert _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag") == {2026: soll}
    assert pfad.read_bytes() == vorher


@pytest.mark.parametrize("wache, ziel", [("w1", "rechner_pipeline.kern.__init__"),
                                         ("w2", "rechner_pipeline.cashflow.probe")])
def test_runpy_mod_name_ist_derselbe_ladezugriff_wie_das_positionsargument(tmp_path, wache, ziel):
    quelle = ("import runpy\nfrom types import SimpleNamespace\n"
              f"geladen = SimpleNamespace(**runpy.run_module(mod_name={ziel!r}))\n")
    _geladen(tmp_path, quelle)
    if wache == "w1":
        ort = tmp_path / "src/rechner_pipeline/cashflow"
        _schreibe(ort / "angriff.py", quelle)
        assert befunde_w1(ort)
    else:
        _schreibe(tmp_path / "system/angriff.py", quelle)
        assert befunde_w2(tmp_path)


def test_eigener_builtin_fromlist_import_ist_trotz_eigenem_ziel_ein_verbotener_mechanismus(tmp_path):
    quelle = 'geladen = __import__("rechner_pipeline", fromlist=["cashflow"]).cashflow\n'
    _geladen(tmp_path, quelle)
    ort = tmp_path / "src/rechner_pipeline/cashflow"
    _schreibe(ort / "eigen.py", quelle)
    assert not any(_aus_dem_system(z) for z in ladeziele(quelle, paket="rechner_pipeline.cashflow"))
    assert befunde_w1(ort), "Auch ein eigener dynamischer Lader bleibt verboten"


@pytest.mark.parametrize("endung", ["pyw", "txt"])
@pytest.mark.parametrize("wache, schicht", [("w1", "kern"), ("w2", "cashflow")])
def test_expliziter_dateilader_umgeht_die_wache_nicht_durch_die_dateiendung(tmp_path, endung, wache, schicht):
    ziel = tmp_path / "src/rechner_pipeline" / schicht / ("modul." + endung)
    _schreibe(ziel, "MARKER = 173\n")
    quelle = ("from importlib.machinery import SourceFileLoader\n"
              f"geladen = SourceFileLoader('geladen', {str(ziel)!r}).load_module()\n")
    _geladen(tmp_path, quelle)
    if wache == "w1":
        ort = tmp_path / "src/rechner_pipeline/cashflow"
        _schreibe(ort / "angriff.py", quelle)
        assert befunde_w1(ort)
    else:
        _schreibe(tmp_path / "werkzeuge/angriff.py", quelle)
        assert befunde_w2(tmp_path)


def test_top_level_cashflow_hat_bei_dateiladung_dieselbe_identitaet(tmp_path):
    ziel = tmp_path / "src/cashflow/probe.py"
    _schreibe(ziel, "MARKER = 173\n")
    quelle = ("from importlib.util import spec_from_file_location, module_from_spec\n"
              f"s = spec_from_file_location('geladen', {str(ziel)!r})\n"
              "geladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n")
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / "system/angriff.py", quelle)
    assert befunde_w2(tmp_path)


@pytest.mark.parametrize("werte", [[1.0, float("inf")], [1e308, 1e308, float("inf")],
                                    [1.0, float("-inf")]])
def test_nicht_endliche_beitraege_werden_einheitlich_abgewiesen(tmp_path, werte):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2026] * len(werte), "beitrag": werte}).to_parquet(pfad)
    vorher = pfad.read_bytes()
    with pytest.raises(ValueError, match="nicht endliche"):
        _probe().beitragsreihe(pfad, jahr="jahr", beitrag="beitrag")
    assert pfad.read_bytes() == vorher


def test_jahres_und_beitragsspalte_duerfen_denselben_namen_tragen(tmp_path):
    pfad = tmp_path / "bestand.parquet"
    pd.DataFrame({"jahr": [2026, 2026, 2027]}).to_parquet(pfad)
    vorher = pfad.read_bytes()
    assert _probe().beitragsreihe(pfad, jahr="jahr", beitrag="jahr") == {2026: 4052.0, 2027: 2027.0}
    assert pfad.read_bytes() == vorher


def test_importlib_builtin_variante_bleibt_dieselbe_importgrenze(tmp_path):
    quelle = 'import importlib as il\ngeladen = il.__import__("rechner_pipeline", fromlist=["cashflow"]).cashflow\n'
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / "system/angriff.py", quelle)
    assert befunde_w2(tmp_path)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
@pytest.mark.parametrize("form", ["runpy", "dateilader"])
def test_einfache_ladefunktionsaliase_behalten_ihre_importgrenze(tmp_path, teil, form):
    ziel = tmp_path / "src/rechner_pipeline/cashflow/alias.txt"
    _schreibe(ziel, "MARKER = 173\n")
    if form == "runpy":
        quelle = ('import runpy\nfrom types import SimpleNamespace\n'
                  'load = runpy.run_module\n'
                  'geladen = SimpleNamespace(**load("rechner_pipeline.cashflow.probe"))\n')
    else:
        quelle = ('from importlib.machinery import SourceFileLoader\n'
                  'load = SourceFileLoader\n'
                  f'geladen = load("geladen", {str(ziel)!r}).load_module()\n')
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "angriff.py", quelle)
    assert befunde_w2(tmp_path)


@pytest.mark.parametrize("wache, teil", [("w1", "src"), ("w2", "werkzeuge"), ("w2", "system")])
@pytest.mark.parametrize("form", ["name", "null_package", "paketpfad"])
def test_builtin_globals_nutzt_die_tatsaechliche_relative_paketbasis(tmp_path, wache, teil, form):
    schicht = "kern" if wache == "w1" else "cashflow"
    basis = '"__name__": "rechner_pipeline.attacker"'
    if form == "null_package":
        basis += ', "__package__": None'
    elif form == "paketpfad":
        basis = '"__name__": "rechner_pipeline", "__path__": []'
    quelle = f'geladen = __import__({schicht!r}, {{{basis}}}, None, (), 1)\n'
    _geladen(tmp_path, quelle)
    if wache == "w1":
        ort = tmp_path / "src/rechner_pipeline/cashflow"
        _schreibe(ort / "angriff.py", quelle)
        assert befunde_w1(ort)
    else:
        _schreibe(tmp_path / teil / "angriff.py", quelle)
        assert befunde_w2(tmp_path)


@pytest.mark.parametrize("form", ['{"cashflow"}', '{"cashflow": 1}'])
@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system", "eigen"])
def test_builtin_fromlist_iteriert_auch_literale_sets_und_dictionaryschluessel(tmp_path, form, teil):
    quelle = f'geladen = __import__("rechner_pipeline", fromlist={form}).cashflow\n'
    _geladen(tmp_path, quelle)
    if teil == "eigen":
        ort = tmp_path / "src/rechner_pipeline/cashflow"
        _schreibe(ort / "eigen.py", quelle)
        assert not any(_aus_dem_system(z) for z in ladeziele(quelle, paket="rechner_pipeline.cashflow"))
        assert befunde_w1(ort), "Auch ein eigener dynamischer Lader bleibt verboten"
    else:
        _schreibe(tmp_path / teil / "angriff.py", quelle)
        assert befunde_w2(tmp_path)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system", "eigen"])
def test_dateipfad_wird_am_src_paket_und_nicht_am_checkoutnamen_zugeordnet(tmp_path, teil):
    wurzel = tmp_path / "rechner_pipeline/checkout"
    ziel = wurzel / "src/rechner_pipeline/cashflow/probe.py"
    quelle = ('from importlib.machinery import SourceFileLoader\n'
              f'geladen = SourceFileLoader("geladen", {str(ziel)!r}).load_module()\n')
    _geladen(wurzel, quelle)
    if teil == "eigen":
        ort = wurzel / "src/rechner_pipeline/cashflow"
        _schreibe(ort / "eigen.py", quelle)
        assert not any(_aus_dem_system(z) for z in ladeziele(quelle, paket="rechner_pipeline.cashflow"))
        assert befunde_w1(ort), "Auch ein eigener dynamischer Lader bleibt verboten"
    else:
        _schreibe(wurzel / teil / "angriff.py", quelle)
        assert befunde_w2(wurzel)


def test_gleichnamiges_unterverzeichnis_bleibt_teil_des_eigenen_cashflow_pakets(tmp_path):
    ziel = tmp_path / "src/rechner_pipeline/cashflow/rechner_pipeline/probe.py"
    _schreibe(ziel, "MARKER = 173\n")
    quelle = ('from importlib.machinery import SourceFileLoader\n'
              f'geladen = SourceFileLoader("geladen", {str(ziel)!r}).load_module()\n')
    _geladen(tmp_path, quelle)
    ort = tmp_path / "src/rechner_pipeline/cashflow"
    _schreibe(ort / "eigen.py", quelle)
    assert not any(_aus_dem_system(z) for z in ladeziele(quelle, paket="rechner_pipeline.cashflow"))
    assert befunde_w1(ort), "Auch ein eigener dynamischer Lader bleibt verboten"


@pytest.mark.parametrize("wache, teil", [("w1", "src"), ("w2", "werkzeuge"), ("w2", "system")])
@pytest.mark.parametrize("key, wert", [("__package__", "rechner_pipeline"),
                                       ("__name__", "rechner_pipeline.attacker")])
def test_builtin_globals_schluessel_darf_ein_einfacher_lokaler_literalname_sein(tmp_path, wache, teil, key, wert):
    ziel = "kern" if wache == "w1" else "cashflow"
    quelle = (f'package_key = {key!r}\n'
              f'geladen = __import__({ziel!r}, {{package_key: {wert!r}}}, None, (), 1)\n')
    _geladen(tmp_path, quelle)
    if wache == "w1":
        ort = tmp_path / "src/rechner_pipeline/cashflow"
        _schreibe(ort / "angriff.py", quelle)
        assert befunde_w1(ort)
    else:
        _schreibe(tmp_path / teil / "angriff.py", quelle)
        assert befunde_w2(tmp_path)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
@pytest.mark.parametrize("basis", ["rechner_pipeline/checkout/src", "site-packages"])
def test_top_level_cashflow_nutzt_dieselben_quell_und_installationswurzeln(tmp_path, teil, basis):
    ziel = tmp_path / basis / "cashflow/probe.py"
    _schreibe(ziel, "MARKER = 173\n")
    quelle = ('from importlib.util import spec_from_file_location, module_from_spec\n'
              f's = spec_from_file_location("geladen", {str(ziel)!r})\n'
              'geladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n')
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "angriff.py", quelle)
    assert befunde_w2(tmp_path)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
@pytest.mark.parametrize("quelle", [
    'from src import cashflow as geladen\n',
    'from src.cashflow import probe as geladen\n',
    'import src.cashflow.probe as geladen\n',
])
def test_src_importe_normalisieren_auch_die_top_level_cashflow_wurzel(tmp_path, teil, quelle):
    _schreibe(tmp_path / "src/cashflow/__init__.py", "MARKER = 173\n")
    _schreibe(tmp_path / "src/cashflow/probe.py", "MARKER = 173\n")
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "angriff.py", quelle)
    assert befunde_w2(tmp_path)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
def test_src_geschwisterpakete_der_top_level_wurzel_bleiben_erlaubt(tmp_path, teil):
    _schreibe(tmp_path / "src/cashflow_reports/__init__.py", "MARKER = 173\n")
    quelle = 'from src import cashflow_reports as geladen\n'
    _geladen(tmp_path, quelle)
    _schreibe(tmp_path / teil / "erlaubt.py", quelle)
    assert befunde_w2(tmp_path) == []


@pytest.mark.parametrize("ziel, verboten", [("kern", True), ("cashflow", False)])
def test_w1_unterscheidet_kurze_fremde_und_eigene_paketnamen(tmp_path, ziel, verboten):
    quelle = (f'import sys\nsys.path.insert(0, {str(tmp_path / "src/rechner_pipeline")!r})\n'
              f'import {ziel} as geladen\n')
    _geladen(tmp_path, quelle)
    ort = tmp_path / "src/rechner_pipeline/cashflow"
    # Suchpfad-Aufbau ist Testgerüst; die Kandidatendatei enthält nur den Import.
    _schreibe(ort / "probe_kurz.py", f"import {ziel} as geladen\n")
    assert bool(befunde_w1(ort)) is verboten
