"""Import-Erlaubnis und bekannte Mechanismen an den ORIGINALEN Wachen.

Die Fremdkopplungen aus der zweiten blinden Runde laufen in isolierten
synthetischen Bäumen. Sie verändern keine Produktionsdatei.

Knoten: system/architektur
"""

import marshal
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_schichtwache_nachtrag import SCHICHTEN, _wache, welt


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("innen", [True, False])
@pytest.mark.parametrize("familie", ["pickle", "subprocess", "bytecode"])
def test_s03_originalmatrix_laed_marker_und_scheitert_an_originalwache(welt, schicht, innen, familie):
    ziel = "rechner_pipeline.kern.probe" if innen else f"rechner_pipeline.{schicht}.probe"
    command = f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\nfrom {ziel} import MARKER\nprint(MARKER)"
    payload = ("c" + ziel + "\nMARKER\n.").encode()
    quellen = {
        "pickle": f"from pickle import loads as lade\nprint(lade({payload!r}))\n",
        "subprocess": ("from subprocess import check_output as lade\n"
                       f"print(lade([{sys.executable!r}, '-I', '-B', '-c', {command!r}], text=True).strip())\n"),
        "bytecode": ("import marshal\nfrom types import FunctionType\n"
                     f"FunctionType(marshal.loads({marshal.dumps(compile(command, '<synthetisch>', 'exec'))!r}), globals())()\n"),
    }
    quelle = quellen[familie]
    ort = welt / (f"src/rechner_pipeline/{schicht}" if innen else "werkzeuge") / "familie.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" + quelle],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == "173"
    with pytest.raises(AssertionError):
        _wache(schicht, innen=innen)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("teil", ["src/rechner_pipeline/ontologie", "werkzeuge", "system"])
def test_s03_originale_drei_orte_erreichen_marker_und_inventar(welt, schicht, teil):
    ziel = f"rechner_pipeline.{schicht}.probe"
    payload = ("c" + ziel + "\nMARKER\n.").encode()
    quelle = f"from pickle import loads\nassert loads({payload!r}) == 173\n"
    ort = welt / teil / "neuer_lader.py"
    ort.parent.mkdir(parents=True, exist_ok=True)
    ort.write_text(quelle)
    subprocess.run([sys.executable, "-I", "-B", "-c",
                    f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" + quelle],
                   capture_output=True, text=True, check=True)
    with pytest.raises(AssertionError):
        _wache(schicht)


def test_s03_originale_echtbaum_ergaenzung_laed_unveraenderten_kern(welt):
    src = Path(__file__).resolve().parents[1] / "src"
    ergaenzung = ("from pickle import loads as _lade\n"
                  "_fremd = _lade(b'crechner_pipeline.kern.konventionen\\nexcel_round\\n.')\n"
                  "assert _fremd(2.5, 0) == 3.0\n")
    probe = src / "rechner_pipeline/cashflow/probe.py"
    (welt / "src/rechner_pipeline/cashflow/probe.py").write_text(probe.read_text() + "\n" + ergaenzung)
    subprocess.run([sys.executable, "-I", "-B", "-c",
                    f"import sys\nsys.path.insert(0, {str(src)!r})\n" + ergaenzung],
                   capture_output=True, text=True, check=True)
    with pytest.raises(AssertionError):
        _wache("cashflow", innen=True)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("quelle", ["import json as bibliothek\n", "from json import loads as bibliothek\n",
                                    "import http.client\n", "from http import client\n",
                                    "from http.client import HTTPConnection as Verbindung\n"])
def test_erlaubnis_weist_auch_unbekannte_harmlose_importe_zurueck(welt, schicht, quelle):
    (welt / "src/rechner_pipeline" / schicht / "importprobe.py").write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht, innen=True)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("modul", ["fractions", "math", "pathlib", "typing", "pandas"])
def test_benannte_rechenabhaengigkeiten_bleiben_erlaubt(welt, schicht, modul):
    (welt / "src/rechner_pipeline" / schicht / "importprobe.py").write_text(f"import {modul} as erlaubt\n")
    _wache(schicht, innen=True)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("name", ["__import__", "exec", "eval", "compile", "breakpoint", "help"])
def test_weitere_ausfuehrungsbuiltins_sind_per_name_verboten(welt, schicht, name):
    (welt / "src/rechner_pipeline" / schicht / "builtinprobe.py").write_text(f"ausfuehren = {name}\n")
    with pytest.raises(AssertionError):
        _wache(schicht, innen=True)


@pytest.mark.parametrize("schicht", SCHICHTEN)
@pytest.mark.parametrize("form", ["tupel", "liste"])
def test_literale_sternpfadsegmente_bleiben_daten(welt, schicht, form):
    (welt / "eval").write_text("synthetische Daten")
    argument = "*('eval',)" if form == "tupel" else "*['eval']"
    quelle = f"from pathlib import Path\nassert Path({argument}).read_text() == 'synthetische Daten'\n"
    (welt / "src/rechner_pipeline" / schicht / "pfad.py").write_text(quelle)
    subprocess.run([sys.executable, "-I", "-B", "-c", quelle], cwd=welt,
                   capture_output=True, text=True, check=True)
    _wache(schicht, innen=True)


@pytest.mark.parametrize("schicht", SCHICHTEN)
def test_literale_sterntupelbindung_behaelt_lesbares_ladeziel(welt, schicht):
    ziel = f"rechner_pipeline.{schicht}.probe"
    quelle = ("import importlib\nlade, *rest = (importlib.import_module,)\n"
              f"geladen = lade({ziel!r})\nprint(geladen.MARKER)\n")
    # Zwei Nennungen passen ins bestehende Budget; hier muss die zweite Linie greifen.
    ort = welt / "src/rechner_pipeline/kern/tafeln.py"
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c",
                           f"import sys\nsys.path.insert(0, {str(welt / 'src')!r})\n" + quelle],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == "173"
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize("quelle", [
    "import _pickle as lade\n", "from shelve import open as lade\n",
    "import cloudpickle as lade\n", "import dill as lade\n", "import joblib as lade\n",
    "import _posixsubprocess as prozess\n", "import multiprocessing as prozess\n",
    "from concurrent.futures import ProcessPoolExecutor\n", "import pty\n",
    "import ctypes\n", "import _ctypes\n", "import code\n", "import codeop\n",
    "from os import system as prozess\n", "from posix import execv as prozess\n",
    "from os import spawnv as prozess\n", "from asyncio import create_subprocess_exec\n",
    "from types import FunctionType\n", "from types import LambdaType\n", "from types import CodeType\n",
])
def test_verwandte_mechanismen_erhoehen_fremdes_inventar(welt, quelle):
    (welt / "system/neue_familie.py").write_text(quelle)
    with pytest.raises(AssertionError):
        _wache("cashflow")


def test_erlaubnisliste_und_builtinliste_werden_nicht_unbemerkt_erweitert():
    from tests.schichtregeln import AUSFUEHRUNGS_BUILTINS, EXTERNE_IMPORTE, SYMBOL_IMPORTE

    # Bewusste statische Ratsche: eine Policyerweiterung braucht einen sichtbaren Testdiff.
    assert set(EXTERNE_IMPORTE) == {"fractions", "math", "pathlib", "typing", "pandas"}
    assert set(SYMBOL_IMPORTE) == {"__future__.annotations"}
    assert set(AUSFUEHRUNGS_BUILTINS) == {"__import__", "exec", "eval", "compile", "breakpoint", "help"}
    for grund in [*EXTERNE_IMPORTE.values(), *SYMBOL_IMPORTE.values(), *AUSFUEHRUNGS_BUILTINS.values()]:
        assert len(grund.split()) >= 7 and grund.endswith(".")


def test_codeschluessel_in_daten_ist_keine_modulnennung(welt):
    (welt / "system/daten.py").write_text("BEFUND = {'code': 'synthetischer Fehlercode'}\n")
    _wache("cashflow")
