"""Pruefkopien gehoeren nur ihrem Lauf, auch bei Fehlern und mehreren Workern.

Die Gegenprobe startet echte pytest-Prozesse mit der gemeinsamen conftest.
Sie kontrolliert ausserhalb des beendeten Laufs dessen eigene Verzeichnisse.

Knoten: system/assurance
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from tests.kernregression_testhelfer import pruefbaum

REPO = Path(__file__).resolve().parents[1]


def _git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def test_hilfscommit_hat_nur_die_sachliche_botschaft(tmp_path):
    repo = tmp_path / 'quelle'
    repo.mkdir()
    _git(repo, 'init', '-q')
    (repo / 'inhalt.txt').write_text('Basis\n', encoding='utf-8')
    _git(repo, 'add', '--', 'inhalt.txt')
    _git(repo, '-c', 'user.name=Pruefung', '-c', 'user.email=pruefung@example.invalid',
         '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Basis')
    (repo / 'inhalt.txt').write_text('Offene Arbeitsbytes\n', encoding='utf-8')
    kopie = pruefbaum(repo)
    assert kopie.parent.name.startswith('suite-pruefbaum-')
    try:
        assert _git(kopie, 'log', '-1', '--format=%B') == (
            'Aktuelle Arbeitsbytes der Autorisierungs-Fixtures')
    finally:
        # Auch eine rote Gegenprobe hinterlaesst ausschliesslich ihre eigene Kopie nicht.
        shutil.rmtree(kopie.parent)


@pytest.mark.parametrize('worker', [0, 12])
@pytest.mark.parametrize('fehler', [False, True])
def test_eigene_kopien_sind_nach_pytest_ende_entfernt(tmp_path, worker, fehler):
    projekt = tmp_path / 'projekt'
    projekt.mkdir()
    temp = tmp_path / 'temp'
    temp.mkdir()
    altbestand = [temp / (prefix + 'altbestand') for prefix in
                  ('suite-pruefbaum-', 'suite-kernregression-', 'betriebsschluessel-')]
    for alt in altbestand:
        alt.mkdir()
        (alt / 'behalten.txt').write_bytes(b'Vorbestehend\n')
    journal = tmp_path / 'journal'
    journal.mkdir()
    (projekt / 'conftest.py').write_text(f'''"""Knoten: system/assurance"""
import json
from pathlib import Path
import pytest
from tests.kernregression_testhelfer import _pruefbaum, _exporte

@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_sessionfinish(session, exitstatus):
    yield
    worker = getattr(session.config, 'workerinput', {{}}).get('workerid', 'main')
    pfade = getattr(session.config, '_eigene_aufraeumpfade', [])
    ergebnis = {{'pfade': pfade, 'reste': [p for p in pfade if Path(p).exists()],
                'cache': [_pruefbaum.cache_info().currsize, _exporte.cache_info().currsize]}}
    Path({str(journal)!r}, 'abschluss-' + worker + '.json').write_text(json.dumps(ergebnis))
''', encoding='utf-8')
    anzahl = worker or 1
    # Jeder Worker fuehrt denselben Test aus, unabhaengig von der Verteilung
    # kurzer Dateien durch den Scheduler.
    code = f'''"""Knoten: system/assurance"""
import json
from pathlib import Path
import subprocess
import pytest
from tests.kernregression_testhelfer import pruefbaum, _exporte
from tests.conftest import _testbetriebsschluessel

def test_kopien(tmp_path, monkeypatch, request):
    repo = tmp_path / 'quelle'
    repo.mkdir()
    def git(*args):
        subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True)
    git('init', '-q')
    datei = repo / 'inhalt.txt'
    datei.write_text('Basis', encoding='utf-8')
    git('add', '--', datei.name)
    git('-c', 'user.name=Pruefung', '-c', 'user.email=pruefung@example.invalid',
        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Basis')
    pfade = []
    for stand in range(6):
        datei.write_text(str(stand), encoding='utf-8')
        kopie = pruefbaum(repo)
        assert (kopie / datei.name).read_text(encoding='utf-8') == str(stand)
        pfade.append(str(kopie.parent))
    # Fehler vor Rueckgabe und vor yield muessen ebenfalls einen Besitzer haben.
    import tempfile
    worker_id = getattr(request.config, 'workerinput', {{}}).get('workerid', 'main')
    temp = Path(tempfile.gettempdir()) / worker_id
    temp.mkdir()
    tempfile.tempdir = str(temp)
    vorher = set(temp.iterdir())
    for stand in range(6):
        with pytest.raises(FileNotFoundError):
            _exporte(repo, str(stand))
    schreiben = Path.write_bytes
    def ausfall(pfad, daten):
        if pfad.name == 'betrieb.key':
            raise OSError('synthetischer Schreibausfall')
        return schreiben(pfad, daten)
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'write_bytes', ausfall)
        for _ in range(2):
            with pytest.raises(OSError, match='synthetischer Schreibausfall'):
                next(_testbetriebsschluessel.__wrapped__())
    neue = set(temp.iterdir()) - vorher
    assert sum(p.name.startswith('suite-kernregression-') for p in neue) == 6
    assert sum(p.name.startswith('betriebsschluessel-') for p in neue) == 2
    pfade.extend(str(p) for p in neue)
    request.config._eigene_aufraeumpfade = pfade
    Path({str(journal)!r}, worker_id + '.json').write_text(json.dumps(pfade), encoding='utf-8')
    assert all(Path(p).is_dir() for p in pfade)
    assert not {fehler!r}, 'Absichtlich roter innerer Test'
'''
    (projekt / 'test_kopien.py').write_text(code, encoding='utf-8')
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1',
           'PYTHONPATH': os.pathsep.join((str(REPO), str(REPO / 'src'))),
           'TMPDIR': str(temp)}
    env.pop('PYTEST_ADDOPTS', None)
    # Ein innerer Controller ist kein Worker des aeusseren Testlaufs.
    for name in list(env):
        if name.startswith('PYTEST_XDIST_'):
            env.pop(name)
    args = ['-q', '-p', 'xdist.plugin',
            '-p', 'tests.conftest', '--basetemp', str(tmp_path / 'pytest')]
    if worker:
        args += ['-n', str(worker), '--dist', 'each']
    nachlauf = tmp_path / 'nachlauf.json'
    abschluss = f'''
import json
from pathlib import Path
import pytest
import sys
from tests.kernregression_testhelfer import _pruefbaum, _exporte
status = pytest.main(sys.argv[1:])
pfade = [Path(p) for j in Path({str(journal)!r}).glob('*.json')
         if not j.name.startswith('abschluss-') for p in json.loads(j.read_text())]
assert _pruefbaum.cache_info().currsize == 0
assert _exporte.cache_info().currsize == 0
Path({str(nachlauf)!r}).write_text(json.dumps([str(p) for p in pfade if p.exists()]))
sys.exit(int(status))
'''
    ergebnis = subprocess.run([sys.executable, '-c', abschluss, *args],
                              cwd=projekt, env=env, capture_output=True,
                              text=True, timeout=120)
    assert ergebnis.returncode == int(fehler), ergebnis.stdout + ergebnis.stderr
    listen = sorted(p for p in journal.glob('*.json') if not p.name.startswith('abschluss-'))
    assert len(listen) == anzahl, ergebnis.stdout + ergebnis.stderr
    pfade = [Path(p) for liste in listen for p in json.loads(liste.read_text())]
    assert len(pfade) == 14 * anzahl
    abschluesse = [json.loads(p.read_text()) for p in journal.glob('abschluss-*.json')]
    aktive = [a for a in abschluesse if a['pfade']]
    assert len(aktive) == anzahl, 'Nicht alle angeforderten Worker wurden beobachtet'
    assert all(a['reste'] == [] and a['cache'] == [0, 0] for a in abschluesse), \
        'Sessionabschluss muss vor atexit auch im Worker aufraeumen'
    assert all(p.is_relative_to(temp) for p in pfade)
    assert json.loads(nachlauf.read_text()) == [], 'Kopien nach Rueckkehr aus pytest geblieben'
    assert not [p for p in pfade if p.exists()], 'Eigene Pruefkopien nach Prozessende geblieben'
    assert all((alt / 'behalten.txt').read_bytes() == b'Vorbestehend\n' for alt in altbestand)


@pytest.mark.parametrize('fehler', [False, True])
def test_echte_exporte_bleiben_bis_zum_laufende_und_werden_dann_entfernt(tmp_path, fehler):
    projekt = tmp_path / 'projekt'
    projekt.mkdir()
    temp = tmp_path / 'temp'
    temp.mkdir()
    alt = temp / 'suite-kernregression-altbestand'
    alt.mkdir()
    (alt / 'behalten.txt').write_bytes(b'Vorbestehend\n')
    journal = tmp_path / 'export.json'
    (projekt / 'test_export.py').write_text(f'''"""Knoten: system/assurance"""
import json
from pathlib import Path
from tests.kernregression_testhelfer import _git, _exporte, pruefbaum

def test_export():
    repo = pruefbaum(Path({str(REPO)!r}))
    commit = _git(repo, 'rev-parse', 'HEAD').decode().strip()
    pfade = _exporte(repo, commit)
    assert all(p.is_file() for p in pfade)
    assert _exporte(repo, commit) == pfade
    assert _exporte.cache_info().hits == 1
    Path({str(journal)!r}).write_text(json.dumps([str(p) for p in pfade]))
    assert not {fehler!r}, 'Absichtlich roter innerer Test'
''', encoding='utf-8')
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1',
           'PYTHONPATH': os.pathsep.join((str(REPO), str(REPO / 'src'))),
           'TMPDIR': str(temp)}
    env.pop('PYTEST_ADDOPTS', None)
    # Ein innerer Controller ist kein Worker des aeusseren Testlaufs.
    for name in list(env):
        if name.startswith('PYTEST_XDIST_'):
            env.pop(name)
    abschluss = """
import pytest
from tests.kernregression_testhelfer import _pruefbaum, _exporte
status = pytest.main(['-q', '-p', 'tests.conftest'])
assert _pruefbaum.cache_info().currsize == 0
assert _exporte.cache_info().currsize == 0
raise SystemExit(int(status))
"""
    ergebnis = subprocess.run([sys.executable, '-c', abschluss], cwd=projekt,
                              env=env, capture_output=True, text=True, timeout=120)
    assert ergebnis.returncode == int(fehler), ergebnis.stdout + ergebnis.stderr
    pfade = [Path(p) for p in json.loads(journal.read_text())]
    wurzel = pfade[1].parent
    assert wurzel.parent == temp and wurzel.name.startswith('suite-kernregression-')
    assert not wurzel.exists(), 'Echte Exporte nach Laufende geblieben'
    assert (alt / 'behalten.txt').read_bytes() == b'Vorbestehend\n'
