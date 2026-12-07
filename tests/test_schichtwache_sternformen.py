"""Unabhängige rote Vertragsproben, ohne Änderung des Prüflings.

Knoten: system/architektur
"""
import shlex
import subprocess
import sys
import pytest
from tests.test_schichtwache_nachtrag import welt, _wache, SCHICHTEN

@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('form', ['os_sternimport', 'literales_sternargument'])
def test_versprochene_erkennung(welt, schicht, form):
    ziel=f'rechner_pipeline.{schicht}.probe'
    command=f'import sys; sys.path.insert(0,{str(welt/"src")!r}); from {ziel} import MARKER; print(MARKER)'
    if form=='os_sternimport':
        argv=[sys.executable,'-I','-B','-c',command]
        quelle=f'from os import *\nassert system({shlex.join(argv)!r}) == 0\n'
        ort=welt/'system/neuer_lader.py'
    else:
        quelle=f'import importlib\ngeladen=importlib.import_module(*({ziel!r},))\nprint(geladen.MARKER)\n'
        ort=welt/'werkzeuge/auftritt.py'
    ort.write_text(quelle)
    lauf=subprocess.run([sys.executable,'-I','-B','-c',f'import sys\nsys.path.insert(0,{str(welt/"src")!r})\n'+quelle],capture_output=True,text=True,check=True)
    assert lauf.stdout.strip()=='173'
    # Soll: Die Originalwache muss den geladenen geschützten Code bemerken.
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('teil', ['src/rechner_pipeline/ontologie', 'werkzeuge', 'system'])
def test_sternimport_erreicht_marker_an_allen_fremden_orten(welt, schicht, teil):
    ziel = f'rechner_pipeline.{schicht}.probe'
    command = f'import sys; sys.path.insert(0,{str(welt/"src")!r}); from {ziel} import MARKER; print(MARKER)'
    quelle = f'from os import *\nassert system({shlex.join([sys.executable,"-I","-B","-c",command])!r}) == 0\n'
    ort = welt / teil / 'sternimport.py'
    ort.parent.mkdir(parents=True, exist_ok=True)
    ort.write_text(quelle)
    lauf = subprocess.run([sys.executable, '-I', '-B', '-c', quelle],
                           capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == '173'
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('namespace', ['os', 'posix', 'nt', 'types', 'asyncio', 'sys', 'builtins', 'subprocess', 'pickle'])
def test_sternimport_bekannter_namensraeume_erhoeht_inventar(welt, schicht, namespace):
    # Statische Ratsche, auch für plattformabhängige Namensräume.
    (welt / 'system/namespace.py').write_text(f'from {namespace} import *\n')
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('namespace', ['math', 'os.path'])
def test_sternimport_ohne_benannte_mechanismen_bleibt_erlaubt(welt, schicht, namespace):
    (welt / 'system/daten.py').write_text(f'from {namespace} import *\n')
    _wache(schicht)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('argument', ["('json',)", "['json']", "(*('json',),)", "('j' + 'son',)"])
def test_auflosbares_sternargument_eines_erlaubten_ziels(welt, schicht, argument):
    quelle = f'import importlib\nm = importlib.import_module(*{argument})\n'
    (welt / 'werkzeuge/auftritt.py').write_text(quelle)
    subprocess.run([sys.executable, '-I', '-B', '-c', quelle],
                   capture_output=True, text=True, check=True)
    _wache(schicht)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('vorbereitung,argument', [
    ("args = tuple(['json'])\n", 'args'),
    ("name = ''.join(('j', 'son'))\n", '(name,)'),
])
def test_nicht_auswertbares_sternargument_wird_ausdruecklich_gemeldet(welt, schicht, vorbereitung, argument):
    from tests.test_landeplatz_cashflow import befunde_w2
    from tests.test_rechnungswesen_struktur import befunde_rechnungswesen

    quelle = f'import importlib\n{vorbereitung}m = importlib.import_module(*{argument})\n'
    (welt / 'werkzeuge/auftritt.py').write_text(quelle)
    subprocess.run([sys.executable, '-I', '-B', '-c', quelle],
                   capture_output=True, text=True, check=True)
    with pytest.raises(AssertionError):
        _wache(schicht)
    befunde = befunde_w2(welt) if schicht == 'cashflow' else befunde_rechnungswesen(welt)
    assert 'Sternargument' in str(befunde) and 'nicht statisch auswertbar' in str(befunde)


@pytest.mark.parametrize('schicht', SCHICHTEN)
def test_future_annotations_ist_begruendet_erlaubt(welt, schicht):
    quelle = ('from __future__ import annotations\n'
              'class Probe:\n def selbst(self) -> Probe: return self\n'
              "assert Probe.selbst.__annotations__['return'] == 'Probe'\n")
    (welt / 'src/rechner_pipeline' / schicht / 'annotation.py').write_text(quelle)
    subprocess.run([sys.executable, '-I', '-B', '-c', quelle],
                   capture_output=True, text=True, check=True)
    _wache(schicht, innen=True)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('quelle', ['import __future__\n', 'from __future__ import division\n'])
def test_andere_future_importe_bleiben_gesperrt(welt, schicht, quelle):
    (welt / 'src/rechner_pipeline' / schicht / 'annotation.py').write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht, innen=True)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('api', ['import_module', '__import__', 'run_module', 'run_path',
                                 'spec_from_file_location', 'SourceFileLoader', '_gcd_import', 'resolve_name'])
def test_literale_sternargumente_aller_benannten_lader(welt, schicht, api):
    from tests.schichtwache import mechanismen

    ziel = f'rechner_pipeline.{schicht}.probe'
    datei = str(welt / 'src/rechner_pipeline' / schicht / 'probe.py')
    quellen = {
        'import_module': f'import importlib\nm=importlib.import_module(*({ziel!r},))\n',
        '__import__': f"m=__import__(*({ziel!r}, {{}}, {{}}, ['MARKER'], 0))\n",
        'run_module': f'import runpy\nm=runpy.run_module(*[{ziel!r}])\n',
        'run_path': f'import runpy\nm=runpy.run_path(*({datei!r},))\n',
        'spec_from_file_location': ('from importlib.util import spec_from_file_location, module_from_spec\n'
                                  f's=spec_from_file_location(*(\'m\', {datei!r}))\n'
                                  'm=module_from_spec(s)\ns.loader.exec_module(m)\n'),
        'SourceFileLoader': ('from importlib.machinery import SourceFileLoader\n'
                            f'm=SourceFileLoader(*(\'m\', {datei!r})).load_module()\n'),
        '_gcd_import': f'from _frozen_importlib import _gcd_import\nm=_gcd_import(*({ziel!r}, None, 0))\n',
        'resolve_name': f'from pkgutil import resolve_name\nm=resolve_name(*({ziel!r},))\n',
    }
    quelle = quellen[api]
    assert len(mechanismen(quelle)) <= 5, 'Die sekundäre Zielauflösung muss unabhängig vom Budget geprüft werden.'
    (welt / 'werkzeuge/unternehmensseite.py').write_text(quelle)
    ausgabe = "m['MARKER']" if api in {'run_module', 'run_path'} else 'm.MARKER'
    lauf = subprocess.run([sys.executable, '-I', '-B', '-c',
                           f'import sys\nsys.path.insert(0,{str(welt/"src")!r})\n'+quelle+f'print({ausgabe})\n'],
                          capture_output=True, text=True, check=True)
    assert lauf.stdout.strip() == '173'
    with pytest.raises(AssertionError):
        _wache(schicht)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('importzeile,lader', [
    ('import importlib\n', 'importlib.import_module'),
    ('', '__import__'), ('import runpy\n', 'runpy.run_module'), ('import runpy\n', 'runpy.run_path'),
    ('from importlib.util import spec_from_file_location\n', 'spec_from_file_location'),
    ('from importlib.machinery import SourceFileLoader\n', 'SourceFileLoader'),
    ('from _frozen_importlib import _gcd_import\n', '_gcd_import'),
    ('from pkgutil import resolve_name\n', 'resolve_name'),
])
def test_jeder_benannte_lader_meldet_unbekannte_sternargumente(welt, schicht, importzeile, lader):
    from tests.test_landeplatz_cashflow import befunde_w2
    from tests.test_rechnungswesen_struktur import befunde_rechnungswesen

    quelle = importzeile + f'{lader}(*unbekannte_argumente)\n'
    (welt / 'werkzeuge/unternehmensseite.py').write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht)
    befund = befunde_w2(welt) if schicht == 'cashflow' else befunde_rechnungswesen(welt)
    assert 'Sternargument' in str(befund) and 'nicht statisch auswertbar' in str(befund)


@pytest.mark.parametrize('schicht', SCHICHTEN)
def test_zyklische_sternbindung_liefert_befund_statt_parserabbruch(welt, schicht):
    from tests.test_landeplatz_cashflow import befunde_w2
    from tests.test_rechnungswesen_struktur import befunde_rechnungswesen

    # Statischer Negativfall: Es wird kein fehlerhaftes Programm ausgeführt.
    quelle = 'import importlib\nargs = (args,)\nimportlib.import_module(*args)\n'
    (welt / 'werkzeuge/auftritt.py').write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht)
    befund = befunde_w2(welt) if schicht == 'cashflow' else befunde_rechnungswesen(welt)
    assert 'Sternargument' in str(befund) and 'nicht statisch auswertbar' in str(befund)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('argument', ["options()", "{'name': unknown}", "{**unknown}"])
def test_unbekannte_schluesselwortsterne_werden_ausdruecklich_gemeldet(welt, schicht, argument):
    from tests.test_landeplatz_cashflow import befunde_w2
    from tests.test_rechnungswesen_struktur import befunde_rechnungswesen

    ziel = f'rechner_pipeline.{schicht}.probe'
    quelle = ('import importlib\n'
              f'unknown = "".join([{ziel!r}])\n'
              f'def options(): return {{"name": {ziel!r}}}\n'
              f'm = importlib.import_module(**{argument})\n')
    # {**unknown} ist nur eine statische Negativprobe, kein gültiger Lauf.
    if argument != '{**unknown}':
        lauf = subprocess.run([sys.executable, '-I', '-B', '-c',
                               f'import sys\nsys.path.insert(0,{str(welt/"src")!r})\n'+quelle+'print(m.MARKER)'],
                              capture_output=True, text=True, check=True)
        assert lauf.stdout.strip() == '173'
    (welt / 'werkzeuge/auftritt.py').write_text(quelle)
    with pytest.raises(AssertionError):
        _wache(schicht)
    befund = befunde_w2(welt) if schicht == 'cashflow' else befunde_rechnungswesen(welt)
    assert 'Sternargument' in str(befund) and 'nicht statisch auswertbar' in str(befund)


@pytest.mark.parametrize('schicht', SCHICHTEN)
@pytest.mark.parametrize('argument', ["{'name': 'json'}", "{**{'name': 'json'}}"])
def test_literale_schluesselwortsterne_bleiben_aufloesbar(welt, schicht, argument):
    quelle = f'import importlib\nm = importlib.import_module(**{argument})\n'
    (welt / 'werkzeuge/auftritt.py').write_text(quelle)
    subprocess.run([sys.executable, '-I', '-B', '-c', quelle],
                   capture_output=True, text=True, check=True)
    _wache(schicht)
