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
    alt = temp / 'suite-pruefbaum-altbestand'
    alt.mkdir()
    (alt / 'behalten.txt').write_bytes(b'Vorbestehend\n')
    journal = tmp_path / 'journal'
    journal.mkdir()
    anzahl = worker or 1
    for nummer in range(anzahl):
        # Mehr Staende als der LRU-Cache fasst: erst das Laufende darf sie entfernen.
        code = f'''"""Knoten: system/assurance"""
import json
from pathlib import Path
import subprocess
from tests.kernregression_testhelfer import pruefbaum

def test_kopien(tmp_path):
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
    Path({str(journal / f'{nummer}.json')!r}).write_text(json.dumps(pfade), encoding='utf-8')
    assert all(Path(p).is_dir() for p in pfade)
    assert not {fehler and nummer == 0!r}, 'Absichtlich roter innerer Test'
'''
        (projekt / f'test_kopien_{nummer:02d}.py').write_text(code, encoding='utf-8')
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1',
           'PYTHONPATH': os.pathsep.join((str(REPO), str(REPO / 'src'))),
           'TMPDIR': str(temp)}
    env.pop('PYTEST_ADDOPTS', None)
    args = ['-q', '-p', 'xdist.plugin',
            '-p', 'tests.conftest', '--basetemp', str(tmp_path / 'pytest')]
    if worker:
        args += ['-n', str(worker), '--dist', 'loadfile']
    nachlauf = tmp_path / 'nachlauf.json'
    abschluss = f'''
import json
from pathlib import Path
import pytest
import sys
status = pytest.main(sys.argv[1:])
pfade = [Path(p) for j in Path({str(journal)!r}).glob('*.json')
         for p in json.loads(j.read_text())]
Path({str(nachlauf)!r}).write_text(json.dumps([str(p) for p in pfade if p.exists()]))
sys.exit(int(status))
'''
    ergebnis = subprocess.run([sys.executable, '-c', abschluss, *args],
                              cwd=projekt, env=env, capture_output=True,
                              text=True, timeout=120)
    assert ergebnis.returncode == int(fehler), ergebnis.stdout + ergebnis.stderr
    listen = sorted(journal.glob('*.json'))
    assert len(listen) == anzahl, ergebnis.stdout + ergebnis.stderr
    pfade = [Path(p) for liste in listen for p in json.loads(liste.read_text())]
    assert len(pfade) == 6 * anzahl
    assert all(p.parent == temp for p in pfade)
    assert json.loads(nachlauf.read_text()) == [], 'Kopien nach Rueckkehr aus pytest geblieben'
    assert not [p for p in pfade if p.exists()], 'Eigene Pruefkopien nach Prozessende geblieben'
    assert (alt / 'behalten.txt').read_bytes() == b'Vorbestehend\n'
