"""Echte Autorisierungs-Fixtures trotz offenem Arbeitsbaum.

Die Positivprobe benutzt Producer und gemeinsame Belegleser. Der unveraenderte
Arbeitsbaum bleibt offen; saubere Belege entstehen nur in der Testkopie.

Knoten: system/assurance
"""
from __future__ import annotations

import shutil
from pathlib import Path
import subprocess

import pytest

from rechner_pipeline.gates import kernstand_belegen, stand_belegen
from rechner_pipeline.gates._provenienz import git_stand
from rechner_pipeline.gates.gate_entscheid import kernstand_belege_pruefen
from rechner_pipeline.models import kernabnahme as ka
from tests import kernregression_testhelfer as helfer

QUELLE = Path(__file__).resolve().parents[1]


def _git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def _kopie(tmp_path):
    # Quelle der Kopie ist der Stand der aktuellen Arbeitsbytes, nicht HEAD:
    # Die Producer rechnen mit dem ausgefuehrten Paket, und --repo-root muss
    # dasselbe Paket tragen (gates/_provenienz.lebendes_repo). Ein Klon von
    # HEAD scheiterte daran, sobald src/ offene Aenderungen hat.
    quelle = helfer.pruefbaum(QUELLE)
    ziel = tmp_path / 'arbeit'
    _git(tmp_path, 'clone', '--shared', '--no-hardlinks', str(quelle), str(ziel))
    return ziel


def test_testbasis_enthaelt_auch_offene_python_aenderungen(tmp_path, monkeypatch):
    quelle = _kopie(tmp_path)
    relativ = 'src/rechner_pipeline/gates/_common.py'
    datei = quelle / relativ
    erwartet = datei.read_bytes() + b'\n# Offene Python-Testzeile.\n'
    datei.write_bytes(erwartet)
    monkeypatch.setitem(globals(), 'QUELLE', quelle)
    ziel = tmp_path / 'weitere-kopie'
    ziel.mkdir()
    kopie = _kopie(ziel)
    assert (kopie / relativ).read_bytes() == erwartet
    assert git_stand(kopie)['dirty'] == 'nein'


def _pruefbaum(repo):
    # Rueckfall auf die bisherige Schnittstelle: Vor der Korrektur scheitert
    # der echte Producer am offenen Baum, nicht an einem fehlenden Import.
    return getattr(helfer, 'pruefbaum', lambda p: p)(repo)


def _vorlage(bereich, repo):
    assert stand_belegen.main(['linie', '--linie', str(bereich)]).exit_code == 0
    ergebnis = kernstand_belegen.main([
        '--linie', str(bereich), '--repo-root', str(repo), '--von', 'HEAD',
        '--begruendung', 'Probe der Autorisierungs-Fixture'])
    assert ergebnis.exit_code == 0, ergebnis.errors
    helfer.bereite_regression(bereich, repo)
    fehler, _, ausnahmen = kernstand_belege_pruefen(bereich, repo)
    assert fehler == [], fehler
    assert ausnahmen == {}


@pytest.mark.parametrize('art', ['verfolgt', 'unverfolgt'])
def test_offener_arbeitsbaum_bekommt_echte_saubere_regression(tmp_path, art):
    repo = _kopie(tmp_path)
    datei = repo / ('README.md' if art == 'verfolgt' else 'neue-probe.txt')
    vorher = datei.read_bytes() if datei.exists() else b''
    datei.write_bytes(vorher + b'\nOffene Testzeile.\n')
    status = _git(repo, 'status', '--porcelain')
    assert status
    pruef = _pruefbaum(repo)
    _vorlage(tmp_path / 'linie', pruef)
    assert git_stand(pruef)['dirty'] == 'nein'
    assert pruef != repo
    assert (pruef / datei.name).read_bytes() == datei.read_bytes()
    assert _git(repo, 'status', '--porcelain') == status
    assert datei.read_bytes() == vorher + b'\nOffene Testzeile.\n'


def test_sauberer_pruefbaum_wird_je_inhalt_wiederverwendet(tmp_path):
    repo = _kopie(tmp_path)
    (repo / 'README.md').write_bytes((repo / 'README.md').read_bytes() + b'\n')
    a = _pruefbaum(repo)
    b = _pruefbaum(repo)
    assert a == b
    assert git_stand(a)['dirty'] == 'nein'


@pytest.mark.parametrize('ziel', ['kern', 'grundsatz', 'referenz'])
def test_geaenderter_gegenstand_nach_fixture_aufbau_bleibt_ungueltig(tmp_path, ziel):
    repo = _kopie(tmp_path)
    (repo / 'README.md').write_bytes((repo / 'README.md').read_bytes() + b'\n')
    pruef = _pruefbaum(repo)
    bereich = tmp_path / 'linie'
    _vorlage(bereich, pruef)
    relativ = {
        'kern': 'src/rechner_pipeline/kern/__init__.py',
        'grundsatz': 'plv/mathematik/grundsatzdokumentation.md',
        'referenz': 'tests/fixtures/kern_referenzwerte/referenz_jung.json',
    }[ziel]
    datei = pruef / relativ
    vorher = datei.read_bytes()
    try:
        datei.write_bytes(vorher + b' ')
        fehler, _, _ = kernstand_belege_pruefen(bereich, pruef)
        assert fehler, 'Der gemeinsame Leser von A-K2 und A-M4 muss den Tausch erkennen'
    finally:
        datei.write_bytes(vorher)
    assert kernstand_belege_pruefen(bereich, pruef)[0] == []


@pytest.mark.parametrize('relativ', ['README.md', 'tests/fixtures/kern_referenzwerte/referenz_jung.json'])
def test_gestagtes_rename_uebernimmt_auch_den_entfernten_pfad(tmp_path, relativ):
    repo = _kopie(tmp_path)
    alt = repo / relativ
    neu = alt.with_name('umbenannt-' + alt.name)
    inhalt = alt.read_bytes()
    _git(repo, 'mv', '--', relativ, str(neu.relative_to(repo)))
    status = _git(repo, 'status', '--porcelain')
    pruef = _pruefbaum(repo)
    assert not (pruef / relativ).exists()
    assert (pruef / neu.relative_to(repo)).read_bytes() == inhalt
    assert _git(repo, 'status', '--porcelain') == status
    assert not alt.exists() and neu.read_bytes() == inhalt
    _vorlage(tmp_path / 'linie', pruef)


def test_offener_index_bei_head_gleichen_arbeitsbytes_bleibt_testbar(tmp_path):
    repo = _kopie(tmp_path)
    neu = repo / 'nur-im-index.txt'
    neu.write_text('noch nicht committet\n', encoding='utf-8')
    _git(repo, 'add', '--', neu.name)
    neu.unlink()
    status = _git(repo, 'status', '--porcelain')
    assert status.startswith('AD ')
    pruef = _pruefbaum(repo)
    _vorlage(tmp_path / 'linie', pruef)
    assert pruef != repo and git_stand(pruef)['dirty'] == 'nein'
    assert not (pruef / neu.name).exists()
    assert _git(repo, 'status', '--porcelain') == status


@pytest.mark.parametrize('richtung', ['datei-verzeichnis', 'verzeichnis-datei'])
def test_pfadtypwechsel(tmp_path, richtung):
    repo = _kopie(tmp_path)
    if richtung == 'datei-verzeichnis':
        ziel = repo / 'README.md'
        ziel.unlink()
        ziel.mkdir()
        (ziel / 'neu.txt').write_bytes(b'Neuer Inhalt\n')
    else:
        ziel = repo / 'tests/fixtures/kern_referenzwerte'
        for datei in ziel.iterdir():
            datei.unlink()
        ziel.rmdir()
        ziel.write_bytes(b'Eine Datei statt eines Verzeichnisses\n')
    status = _git(repo, 'status', '--porcelain')
    index = (repo / '.git/index').read_bytes()
    pruef = _pruefbaum(repo)
    kopie = pruef / ziel.relative_to(repo)
    if richtung == 'datei-verzeichnis':
        assert kopie.is_dir()
        assert (kopie / 'neu.txt').read_bytes() == b'Neuer Inhalt\n'
    else:
        assert kopie.is_file()
        assert kopie.read_bytes() == b'Eine Datei statt eines Verzeichnisses\n'
    assert git_stand(pruef)['dirty'] == 'nein'
    assert _git(repo, 'status', '--porcelain') == status
    assert (repo / '.git/index').read_bytes() == index



def test_verzeichnis_durch_symlink_ersetzt_ohne_dem_link_zu_folgen(tmp_path):
    repo = _kopie(tmp_path)
    relativ = Path('tests/fixtures/kern_referenzwerte')
    alt = repo / relativ
    shutil.copytree(alt, repo / 'zielkopie')
    shutil.rmtree(alt)
    alt.symlink_to('../../zielkopie', target_is_directory=True)
    status = _git(repo, 'status', '--porcelain')
    index = (repo / '.git/index').read_bytes()
    pruef = _pruefbaum(repo)
    assert (pruef / relativ).is_symlink()
    assert (pruef / relativ).readlink() == Path('../../zielkopie')
    assert (pruef / relativ / 'referenz_jung.json').read_bytes() == (
        repo / 'zielkopie/referenz_jung.json').read_bytes()
    assert git_stand(pruef)['dirty'] == 'nein'
    assert _git(repo, 'status', '--porcelain') == status
    assert (repo / '.git/index').read_bytes() == index


def test_indexabgang_mit_head_gleichen_arbeitsbytes_braucht_keinen_hilfscommit(tmp_path):
    repo = _kopie(tmp_path)
    datei = repo / 'README.md'
    vorher = datei.read_bytes()
    _git(repo, 'rm', '--cached', '--', datei.name)
    status = _git(repo, 'status', '--porcelain')
    index = (repo / '.git/index').read_bytes()
    pruef = _pruefbaum(repo)
    assert (pruef / datei.name).read_bytes() == vorher
    assert _git(pruef, 'rev-parse', 'HEAD') == _git(repo, 'rev-parse', 'HEAD')
    assert git_stand(pruef)['dirty'] == 'nein'
    assert _git(repo, 'status', '--porcelain') == status
    assert (repo / '.git/index').read_bytes() == index
    _vorlage(tmp_path / 'linie', pruef)


@pytest.mark.parametrize('name', [':(literal)probe.txt', ':(glob)*', '[abc].txt'])
def test_git_dateinamen_werden_wortwoertlich_gestagt(tmp_path, name):
    repo = _kopie(tmp_path)
    (repo / name).write_bytes(b'Arbeitsbytes\n')
    status = _git(repo, 'status', '--porcelain')
    index = (repo / '.git/index').read_bytes()
    pruef = _pruefbaum(repo)
    assert (pruef / name).read_bytes() == b'Arbeitsbytes\n'
    assert git_stand(pruef)['dirty'] == 'nein'
    assert _git(repo, 'status', '--porcelain') == status
    assert (repo / '.git/index').read_bytes() == index
    _vorlage(tmp_path / 'linie', pruef)


@pytest.mark.parametrize('offen', [False, True])
def test_lesende_fixture_gitaufrufe_lassen_index_statdaten_unveraendert(tmp_path, offen):
    import os

    repo = _kopie(tmp_path)
    if offen:
        (repo / 'neu.txt').write_bytes(b'Offene Arbeitsbytes\n')
    status = _git(repo, 'status', '--porcelain')
    datei = repo / 'README.md'
    s = datei.stat()
    os.utime(datei, ns=(s.st_atime_ns, s.st_mtime_ns + 1_000_000_000))
    index = (repo / '.git/index').read_bytes()
    pruef = _pruefbaum(repo)
    assert (repo / '.git/index').read_bytes() == index
    assert _git(repo, '--no-optional-locks', 'status', '--porcelain') == status
    assert git_stand(pruef)['dirty'] == 'nein'
