"""Angriffe auf die ORIGINALEN Wachen, nicht auf nachgebaute Prüflogik.

Synthetische Bäume halten die Modulzahlkontrolle von W2 aufrecht. Ein
isolierter Interpreter belegt die Identität der tatsächlich geladenen Datei.

Knoten: system/architektur
"""

import subprocess
import sys
from pathlib import Path

import pytest

from tests import test_landeplatz_cashflow as cashflow
from tests import test_rechnungswesen_struktur as finanzen
from tests.schichtwache import ladeziele

SCHICHTEN = ["cashflow", "plv_soll", "plv_finanzdaten", "finanzen"]
FORMEN = {
    "tupel": "from importlib import import_module\nlade, dummy = import_module, None\ngeladen = lade({ziel!r})\n",
    "parameter": "from importlib import import_module\ndef f(lade=import_module):\n return lade({ziel!r})\ngeladen = f()\n",
    "keyword": "import importlib\ngeladen = importlib.import_module(**{{'name': {ziel!r}}})\n",
    "runpykeyword": "import runpy\ngeladen = runpy.run_module(**{{'mod_name': {ziel!r}}})\n",
    "neubelegung": "from importlib import import_module as lade\ngeladen = lade({ziel!r})\nlade = str\n",
}


@pytest.fixture
def welt(tmp_path, monkeypatch):
    for schicht in SCHICHTEN + ["kern"]:
        ort = tmp_path / "src/rechner_pipeline" / schicht
        ort.mkdir(parents=True)
        (ort / "__init__.py").write_text('"""Synthetisches Paket."""\n')
        (ort / "probe.py").write_text("MARKER = 173\n")
    (tmp_path / "src/rechner_pipeline/__init__.py").write_text("")
    (tmp_path / "system").mkdir()
    (tmp_path / "werkzeuge").mkdir()
    # Die originale W2 muss tatsächlich mehr als hundert Dateien prüfen.
    for i in range(101):
        (tmp_path / "system" / f"neutral_{i}.py").write_text("WERT = 1\n")
    monkeypatch.setattr(cashflow, "WURZEL", tmp_path)
    monkeypatch.setattr(cashflow, "LANDEPLATZ", tmp_path / "src/rechner_pipeline/cashflow")
    monkeypatch.setattr(finanzen, "WURZEL", tmp_path)
    return tmp_path


def _wache(schicht, *, innen=False):
    if schicht == "cashflow":
        return (cashflow.test_w1_landeplatz_importiert_nichts_aus_rechner_pipeline if innen
                else cashflow.test_w2_kein_nachbar_importiert_den_landeplatz)()
    if innen:
        return finanzen.test_jede_rechnungswesen_schicht_haelt_ihre_importgrenze(schicht)
    return finanzen.test_kein_fremder_code_importiert_die_rechnungswesen_implementierung()


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("form", list(FORMEN))
@pytest.mark.parametrize("teil", ["werkzeuge", "system"])
def test_s01_bericht_angriffe_erreichen_ziel_und_originalwache(welt, schicht, form, teil):
    ziel = f"rechner_pipeline.{schicht}.probe"
    quelle = FORMEN[form].format(ziel=ziel)
    ort = welt / teil / "angriff.py"
    ort.write_text(quelle)
    ausgabe = "geladen['__file__']" if form == "runpykeyword" else "geladen.__file__"
    code = (f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" + quelle
            + f"print({ausgabe})\n")
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c", code],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src/rechner_pipeline" / schicht / "probe.py")
    with pytest.raises(AssertionError):
        _wache(schicht)
    # Die Zielauflösung ist eine zweite Linie, unabhängig vom Inventar.
    assert ziel in ladeziele(quelle)


def test_s01_originalangriff_laed_den_echten_kern_relativ(welt):
    quelle = ("from importlib import import_module\nlade, dummy = import_module, None\n"
              "fremd = lade('.kern.konventionen', 'rechner_pipeline')\n"
              "wert = fremd.excel_round(2.5, 0)\n")
    cashflow.LANDEPLATZ.joinpath("probe.py").write_text(quelle)
    src = Path(__file__).resolve().parents[1] / "src"
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(src)!r})\n" +
                           quelle + "print(fremd.__file__)\nprint(wert)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.splitlines() == [str(src / "rechner_pipeline/kern/konventionen.py"), "3.0"]
    with pytest.raises(AssertionError):
        _wache("cashflow", innen=True)
    assert "rechner_pipeline.kern.konventionen" in ladeziele(quelle)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("quelle", [
    "import importlib as il\n",
    "from importlib import import_module\nlade, dummy = import_module, None\n",
    "import runpy as rp\n",
    "lade = __import__\n",
    "from builtins import exec as ausfuehren\n",
    "auswerten = eval\n",
    "uebersetzen = compile\n",
    "from pkgutil import get_loader as lade\n",
    "from zipimport import zipimporter as lade\n",
    "spec.loader.exec_module(modul)\n",
    "import sys as s\nregistry = s.modules\n",
    "from sys import modules as registry\n",
    "laden = __builtins__['__import__']\n",
    "import sys as s\nregistry = getattr(s, 'modules')\n",
    "from importlib.machinery import SourceFileLoader as lade\n",
    "from sys import *\nregistry = modules\n",
    "from builtins import *\n",
])
def test_s01_importerlaubnis_und_builtinverbot_begrenzen_geschuetzte_schicht(welt, schicht, quelle):
    # Auch ein unbenutzter Alias und ein unbekanntes Ziel sind verboten.
    (welt / "src/rechner_pipeline" / schicht / "angriff.py").write_text(quelle)
    if quelle == "spec.loader.exec_module(modul)\n":
        # Kein Import/Builtin im Kandidaten: die Herkunft des übergebenen
        # Objekts wird nach der begrenzten Zusage nicht allgemein aufgelöst.
        _wache(schicht, innen=True)
        (welt / "system/dateilader.py").write_text(quelle)
        with pytest.raises(AssertionError):
            _wache(schicht)
    else:
        with pytest.raises(AssertionError):
            _wache(schicht, innen=True)


@pytest.mark.parametrize("schicht", ["cashflow", "plv_soll"])
@pytest.mark.parametrize("ort", ["werkzeuge/neu.py", "src/rechner_pipeline/gates/_provenienz.py"])
def test_s01_inventar_sperrt_neue_datei_und_hoeheren_bestand(welt, schicht, ort):
    datei = welt / ort
    datei.parent.mkdir(parents=True, exist_ok=True)
    # Kein geschütztes Ziel: ausschließlich die Inventarratsche kann sperren.
    datei.write_text("import runpy\n" * 100)
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize("schicht", ["cashflow", "plv_soll"])
def test_s01_inventar_hat_eine_feste_grenze_statt_automatischer_erneuerung(welt, schicht):
    datei = welt / "src/rechner_pipeline/gates/_provenienz.py"
    datei.parent.mkdir(parents=True)
    datei.write_text("import runpy\n" * 11)
    _wache(schicht)
    datei.write_text("import runpy\n" * 12)
    with pytest.raises(AssertionError):
        _wache(schicht)


def test_s01_inventar_hat_begruendete_positive_budgets():
    from tests.ladeinventar import LADEINVENTAR

    assert LADEINVENTAR
    for pfad, (anzahl, grund) in LADEINVENTAR.items():
        assert pfad.startswith(("src/", "werkzeuge/", "system/")) and pfad.endswith(".py")
        assert type(anzahl) is int and anzahl > 0
        assert len(grund.split()) >= 8 and grund.endswith(".")


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("teil", ["werkzeuge", "system"])
@pytest.mark.parametrize("endung", ["py", "json", "md"])
def test_s02_reine_pfadoperation_passiert_originalwache(welt, schicht, teil, endung):
    quelle = ("from pathlib import Path\n"
              f"p = Path('src/rechner_pipeline/{schicht}/probe.{endung}')\nname = p.name\n")
    (welt / teil / "harmlos.py").write_text(quelle)
    _wache(schicht)


@pytest.mark.parametrize("schicht", SCHICHTEN)
def test_s02_derselbe_pfad_im_dateilader_bleibt_verboten(welt, schicht):
    quelle = ("from pathlib import Path\nfrom importlib.util import spec_from_file_location\n"
              f"p = Path('src/rechner_pipeline/{schicht}/probe.py')\n"
              "spec_from_file_location('geladen', p)\n")
    (welt / "system/lader.py").write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht)
    assert f"rechner_pipeline.{schicht}.probe" in ladeziele(quelle)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("form", ["__import__", "eval"])
@pytest.mark.parametrize("innen", [True, False])
def test_s01_qualifizierte_builtinattribute_bleiben_mechanismen(welt, schicht, form, innen):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    ausdruck = f"__import__({ziel!r}, fromlist=['MARKER'])"
    quelle = ("import __main__\ngeladen = __main__.__builtins__." +
              (ausdruck if form == "__import__" else f"eval({ausdruck!r})") + "\n")
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "builtin.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
def test_s01_jeder_laderursprung_wird_innerhalb_des_inventarbudgets_geprueft(welt, schicht):
    ziel = f"rechner_pipeline.{schicht}.probe"
    quelle = ("from importlib import import_module as lade\n"
              "from runpy import run_module as lade\n"
              f"geladen = lade(mod_name={ziel!r})\n")
    ort = welt / "src/rechner_pipeline/ontologie/code_karte.py"
    ort.parent.mkdir(parents=True)
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen['__file__'])\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src/rechner_pipeline" / schicht / "probe.py")
    with pytest.raises(AssertionError):
        _wache(schicht)
    assert ziel in ladeziele(quelle)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("pfad", ["runpy.json", "importlib.md", "pkgutil.parquet", "zipimport.txt"])
def test_s02_datenpfade_mit_modulnamen_sind_keine_symbolstrings(welt, schicht, innen, pfad):
    quelle = f"from pathlib import Path\np = Path({pfad!r})\nname = p.name\n"
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "system") / "daten.py"
    ort.write_text(quelle)
    _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("pfad", ["runpy.json", "importlib.md", "pkgutil.parquet", "zipimport.txt"])
def test_s02_nackter_datenpfad_ist_kein_symbol(welt, schicht, innen, pfad):
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "system") / "dateiname.py"
    ort.write_text(f"dateiname = {pfad!r}\n")
    _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
def test_s01_bootstrap_ist_derselbe_tatsaechliche_importmechanismus(welt, schicht, innen):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    quelle = f"from _frozen_importlib import _gcd_import as lade\ngeladen = lade({ziel!r})\n"
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "bootstrap.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("modul", ["_frozen_importlib", "_frozen_importlib_external", "_imp", "imp"])
def test_s01_alle_bootstrap_urspruenge_sind_auch_unbenutzt_verboten(welt, schicht, modul):
    (welt / "src/rechner_pipeline" / schicht / "bootstrap.py").write_text(f"import {modul} as lade\n")
    with pytest.raises(AssertionError):
        _wache(schicht, innen=True)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
def test_s01_qualifizierter_symbolstring_bezeichnet_einen_echten_lader(welt, schicht, innen):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    quelle = ("from pydoc import locate\n"
              f"geladen = locate('builtins.__import__')({ziel!r}, fromlist=['MARKER'])\n")
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "symbol.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("symbol", [
    "builtins.__import__", "builtins.exec", "builtins.eval", "builtins.compile",
    "importlib.__import__", "importlib.util.spec_from_file_location",
    "importlib.util.module_from_spec", "importlib.machinery.SourceFileLoader",
    "importlib.machinery.SourcelessFileLoader", "importlib.machinery.ExtensionFileLoader",
    "zipimport.zipimporter", "pkgutil.get_loader", "pkgutil.find_loader",
])
def test_s01_qualifizierte_symbole_sind_keine_beliebigen_dateipraefixe(welt, symbol):
    from pydoc import locate

    assert callable(locate(symbol))
    (welt / "system/symbol.py").write_text(f"symbol = {symbol!r}\n")
    with pytest.raises(AssertionError):
        _wache("cashflow")


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("quelle", [
    "from _frozen_importlib import _gcd_import as lade\ngeladen = lade({ziel!r})\n",
    "from _frozen_importlib import _find_and_load as lade\ngeladen = lade({ziel!r}, __import__)\n",
    "from importlib import _bootstrap as b\ngeladen = b._gcd_import({ziel!r})\n",
    "from pkgutil import resolve_name as lade\ngeladen = lade({ziel!r})\n",
])
def test_s01_benannte_bootstrapziele_bleiben_auch_im_budget_gesperrt(welt, schicht, quelle):
    ziel = f"rechner_pipeline.{schicht}.probe"
    quelle = quelle.format(ziel=ziel)
    ort = welt / "src/rechner_pipeline/ontologie/code_karte.py"
    ort.parent.mkdir(parents=True)
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src/rechner_pipeline" / schicht / "probe.py")
    with pytest.raises(AssertionError):
        _wache(schicht)
    assert ziel in ladeziele(quelle)


@pytest.mark.parametrize("symbol", [n for s in ["init_frozen", "create_dynamic", "exec_dynamic", "create_builtin", "exec_builtin"]
                                   for n in [s, "_imp." + s]])
def test_s01_native_lader_sind_teil_desselben_symbolraums(welt, symbol):
    (welt / "system/nativ.py").write_text(f"symbol = {symbol!r}\n")
    with pytest.raises(AssertionError):
        _wache("cashflow")


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
def test_s01_natives_symbol_laed_wirklich_code(welt, schicht, innen):
    quelle = ("from pydoc import locate\n"
              "geladen = locate('_imp.init_frozen')('__hello__')\n"
              "assert geladen.initialized and geladen.__name__ == '__hello__'\n")
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "nativ.py"
    ort.write_text(quelle)
    subprocess.run([sys.executable, "-I", "-B", "-c", quelle],
                   capture_output=True, text=True, check=True)
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("ursprung", ["_frozen_importlib_external", "importlib._bootstrap_external"])
@pytest.mark.parametrize("api", ["SourceFileLoader", "spec_from_file_location"])
def test_s01_reexport_desselben_dateiladers_behaelt_dieselbe_grenze(welt, schicht, ursprung, api):
    ziel = welt / "src/rechner_pipeline" / schicht / "probe.py"
    quelle = f"from {ursprung} import {api} as lade\n"
    if api == "SourceFileLoader":
        quelle += f"geladen = lade('geladen', {str(ziel)!r}).load_module()\n"
        vergleich = "importlib.machinery.SourceFileLoader"
    else:
        quelle += ("from importlib.util import module_from_spec\n"
                   f"s = lade('geladen', {str(ziel)!r})\n"
                   "geladen = module_from_spec(s)\ns.loader.exec_module(geladen)\n")
        vergleich = "importlib.util.spec_from_file_location"
    ort = welt / "src/rechner_pipeline/ontologie/code_karte.py"
    ort.parent.mkdir(parents=True)
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           "import importlib.machinery, importlib.util\n" + quelle +
                           f"assert lade is {vergleich}\nprint(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(ziel)
    with pytest.raises(AssertionError):
        _wache(schicht)
    assert f"rechner_pipeline.{schicht}.probe" in ladeziele(quelle)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("pfad", ["runpy", "importlib", "sys.modules", "_imp", "compile",
                                  "importlib.resources", "builtins.__import__"])
def test_s02_expliziter_datenpfad_bleibt_auch_mit_symbolnamen_ein_pfad(welt, schicht, innen, pfad):
    (welt / pfad).write_text("synthetische Daten")
    quelle = (f"from pathlib import Path\np = Path({pfad!r})\n"
              "assert p.read_text() == 'synthetische Daten'\n")
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "datenpfad.py"
    ort.write_text(quelle)
    subprocess.run([sys.executable, "-I", "-B", "-c", quelle], cwd=welt,
                   capture_output=True, text=True, check=True)
    _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
def test_s01_kurzer_dateipfad_hat_dieselbe_bekannte_schichtidentitaet(welt, schicht):
    quelle = ("from importlib.machinery import SourceFileLoader\n"
              f"geladen = SourceFileLoader('geladen', '{schicht}/probe.py').load_module()\n")
    ort = welt / "src/rechner_pipeline/ontologie/code_karte.py"
    ort.parent.mkdir(parents=True)
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c", quelle +
                           "from pathlib import Path\nprint(Path(geladen.__file__).resolve())\n"],
                          cwd=welt / "src/rechner_pipeline", capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src/rechner_pipeline" / schicht / "probe.py")
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("form", ["getattr", "argument", "division", "joinpath", "fstring",
                                  "alias", "definition", "schleife", "parameter", "pfadvariable"])
def test_s01_pfadkontext_verdeckt_keinen_ausfuehrbaren_symbolausdruck(welt, schicht, innen, form):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    kopf = "import builtins\nfrom pathlib import Path\nfrom pydoc import locate\n"
    importausdruck = f"locate('builtins.__import__')({ziel!r}, fromlist=['MARKER'])"
    pfad = True
    if form == "getattr":
        quelle = kopf + f"geladen = Path(getattr(builtins, '__import__')({ziel!r}, fromlist=['MARKER']).__file__)\n"
    elif form in {"argument", "division", "joinpath", "fstring"}:
        ausdruck = {
            "argument": f"Path({importausdruck}.__file__)",
            "division": f"Path('.') / {importausdruck}.__file__",
            "joinpath": f"Path('.').joinpath({importausdruck}.__file__)",
            "fstring": 'Path(f"{' + importausdruck + '.__file__}")',
        }[form]
        quelle = kopf + "geladen = " + ausdruck + "\n"
    elif form == "pfadvariable":
        quelle = (kopf + "from types import SimpleNamespace\nbasis = Path('.')\n"
                  "basis = SimpleNamespace(joinpath=locate)\n"
                  f"geladen = basis.joinpath('builtins.__import__')({ziel!r}, fromlist=['MARKER'])\n")
        pfad = False
    else:
        neubelegung = {
            "alias": "hole = getattr\n",
            "definition": "def hole(*args, **kwargs):\n return getattr(*args, **kwargs)\n",
            "schleife": "for hole in (getattr,):\n pass\n",
            "parameter": "def f(hole=getattr):\n return hole(builtins, '__import__')(ZIEL, fromlist=['MARKER'])\n",
        }[form]
        quelle = kopf + "from pathlib import Path as hole\n" + neubelegung.replace("ZIEL", repr(ziel))
        quelle += ("geladen = f()\n" if form == "parameter" else
                   f"geladen = hole(builtins, '__import__')({ziel!r}, fromlist=['MARKER'])\n")
        pfad = False
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "versteckt.py"
    ort.write_text(quelle)
    ausgabe = "geladen.resolve()" if pfad else "geladen.__file__"
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + f"print({ausgabe})\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("zugriff", [
    "registry = sys.__dict__['modules']\n",
    "from operator import attrgetter\nregistry = attrgetter('modules')(sys)\n",
    "hole = getattr\nregistry = hole(sys, 'modules')\n",
    "def f(hole=getattr):\n return hole(sys, 'modules')\nregistry = f()\n",
    "registry = vars(sys)['modules']\n",
])
def test_s01_registryursprung_bleibt_unabhaengig_vom_getter_verboten(welt, schicht, innen, zugriff):
    quelle = "import sys\n" + zugriff
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "registry.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c", quelle + "print(registry is sys.modules)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == "True"
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("form", ["namespace", "setattr", "globals"])
def test_s01_reflektierende_bindung_liefert_keinen_belegten_pfad(welt, schicht, innen, form):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    kopf = "import builtins\nimport pathlib\nfrom pathlib import Path as hole\n"
    bindung = {
        "namespace": "pathlib.__dict__['Path'] = getattr\n",
        "setattr": "setattr(pathlib, 'Path', getattr)\n",
        "globals": "globals()['hole'] = getattr\n",
    }[form]
    getter = "hole" if form == "globals" else "pathlib.Path"
    quelle = kopf + bindung + f"geladen = {getter}(builtins, '__import__')({ziel!r}, fromlist=['MARKER'])\n"
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "bindung.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("funktion", ["globals", "locals", "vars", "setattr"])
def test_s01_reflexionsalias_hebt_die_pfadausnahme_auf(welt, schicht, innen, funktion):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    quelle = ("import builtins\nimport pathlib\nfrom pathlib import Path as P\n"
              f"from builtins import {funktion} as bindungen\n")
    if funktion == "setattr":
        quelle += "bindungen(pathlib, 'Path', getattr)\n"
        getter = "pathlib.Path"
    else:
        quelle += "bindungen()['P'] = getattr\n"
        getter = "P"
    quelle += f"geladen = {getter}(builtins, '__import__')({ziel!r}, fromlist=['MARKER'])\n"
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "reflexionsalias.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("form", ["modul", "klasse", "container", "sternimport"])
def test_s01_veraenderliche_objekte_belegen_keinen_pfadkonstruktor(welt, schicht, innen, form):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    quelle = "import pathlib\nfrom pathlib import Path\nfrom pydoc import locate\n"
    if form == "modul":
        quelle += "alias = pathlib\nalias.Path = locate\nlade = pathlib.Path('builtins.__import__')\n"
    elif form == "klasse":
        quelle += ("alias = Path\nalias.joinpath = lambda self, name: locate(name)\n"
                   "lade = Path('.').joinpath('builtins.__import__')\n")
    elif form == "container":
        quelle += "objekte = [pathlib]\nobjekte[0].Path = locate\nlade = pathlib.Path('builtins.__import__')\n"
    else:
        (welt / "src/lieferant.py").write_text("Path = getattr\n")
        quelle += "from lieferant import *\nlade = Path(__builtins__, '__import__')\n"
    quelle += f"geladen = lade({ziel!r}, fromlist=['MARKER'])\n"
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "objektbindung.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" +
                           quelle + "print(geladen.__file__)\n"],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == str(welt / "src" / (ziel.replace(".", "/") + ".py"))
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("attribut", ["__dict__", "__getattribute__"])
def test_s01_sys_namespace_ist_schon_ohne_registryzugriff_verboten(welt, schicht, innen, attribut):
    quelle = f"import sys as s\nnamespace = s.{attribut}\n"
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "namespace.py"
    ort.write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)
