"""Echter kleiner Regressionslauf fuer die Autorisierungs-Fixtures der Suite.

Die Aufrufer waehlen mit pruefbaum einen sauberen Stand der aktuellen
Arbeitsbytes und vergleichen dessen HEAD mit sich selbst. Sie belegen
keine Aenderung und ersetzen weder die Fallregression noch einen vom Menschen
benannten Vollbestand. Bestand, beide Exporte, Produzent und Belegleser sind
echt; es gibt keine Ausnahme oder abgeschaltete Pruefung.

Knoten: system/assurance
"""
from __future__ import annotations

import atexit
from contextlib import ExitStack
from functools import lru_cache
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

from rechner_pipeline.gates._provenienz import git_stand
from rechner_pipeline.models import kernabnahme as ka


# Alle Staende bleiben bis zum Laufende verfuegbar, auch nach Verdraengung aus dem Cache.
_testverzeichnisse = ExitStack()


def tempverzeichnis(prefix: str) -> Path:
    """Sofort registrieren: auch Fehler vor Rueckgabe oder yield raeumen auf."""
    return Path(_testverzeichnisse.enter_context(tempfile.TemporaryDirectory(prefix=prefix)))


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(['git', '--no-optional-locks', *args], cwd=repo, check=True,
                          capture_output=True).stdout


def _offene_dateien(repo: Path) -> tuple:
    """Aktuelle Bytes statt nur Status: zwei offene Inhalte sind zwei Staende."""
    namen = set(_git(repo, 'diff-index', '--no-renames', '--name-only', '-z', 'HEAD', '--').split(b'\0'))
    namen.update(_git(repo, 'ls-files', '--others', '--exclude-standard', '-z').split(b'\0'))
    zeilen = []
    for name in sorted(n for n in namen if n):
        relativ = os.fsdecode(name)
        assert not any(t.startswith('.env') for t in Path(relativ).parts), \
            'Umgebungsdateien sind keine Eingabe der Autorisierungs-Fixtures'
        pfad = repo / relativ
        # Git verfolgt Blaetter, keine Dateien durch einen neuen Eltern-Link.
        verdeckt = any((repo / eltern).is_symlink() for eltern in Path(relativ).parents)
        if verdeckt:
            zeilen.append((relativ, 'geloescht', b'', 0))
        elif pfad.is_symlink():
            zeilen.append((relativ, 'link', os.readlink(pfad), 0))
        elif pfad.is_file():
            zeilen.append((relativ, 'datei', pfad.read_bytes(), stat.S_IMODE(pfad.stat().st_mode)))
        else:
            assert not pfad.exists() or pfad.is_dir(), f'kein einzelner Dateipfad: {pfad}'
            zeilen.append((relativ, 'geloescht', b'', 0))
    return tuple(zeilen)


def pruefbaum(repo: Path) -> Path:
    """Echter sauberer Fixture-Stand aus HEAD und saemtlichen Git-sichtbaren offenen Bytes.

    Nur Test-Aufrufer waehlen diesen Ort explizit fuer Producer UND Leser.
    Der normale Testlauf bleibt im Arbeitsbaum; dessen Index und Dateien
    werden nicht angefasst. Produktive Dirty- und Hash-Wachen bleiben aktiv.
    Ein anderer offener Inhalt bekommt einen anderen Pruefstand.
    """
    repo = repo.resolve()
    commit = _git(repo, 'rev-parse', 'HEAD').decode().strip()
    offen = _offene_dateien(repo)
    if not offen and not _git(repo, 'status', '--porcelain').strip():
        return repo
    return _pruefbaum(repo, commit, offen)


@lru_cache(maxsize=4)
def _pruefbaum(repo: Path, commit: str, offen: tuple) -> Path:
    ziel = tempverzeichnis('suite-pruefbaum-') / 'repo'
    _git(ziel.parent, 'clone', '--shared', '--no-hardlinks', str(repo), str(ziel))
    assert _git(ziel, 'rev-parse', 'HEAD').decode().strip() == commit
    # Zuerst alte Dateipfade entfernen: ein Elternpfad kann danach selbst
    # Datei werden, oder eine alte Datei Platz fuer neue Kinder machen.
    for name, _, _, _ in sorted(offen, key=lambda z: len(Path(z[0]).parts), reverse=True):
        datei = ziel / name
        assert datei.parent.resolve().is_relative_to(ziel), \
            f'Dateipfad verlaesst den Pruefbaum: {name}'
        if datei.is_symlink() or datei.is_file():
            datei.unlink()
            eltern = datei.parent
            while eltern != ziel and not any(eltern.iterdir()):
                eltern.rmdir()
                eltern = eltern.parent
    for name, art, wert, modus in offen:
        if art == 'geloescht':
            continue
        datei = ziel / name
        assert datei.parent.resolve().is_relative_to(ziel), \
            f'Dateipfad verlaesst den Pruefbaum: {name}'
        datei.parent.mkdir(parents=True, exist_ok=True)
        if art == 'link':
            datei.symlink_to(wert)
        else:
            datei.write_bytes(wert)
            datei.chmod(modus)
    if offen:
        blaetter = {Path(name) for name, art, _, _ in offen if art != 'geloescht'}
        pfade = [name for name, _, _, _ in offen
                 if not any(eltern in blaetter for eltern in Path(name).parents)]
        _git(ziel, '--literal-pathspecs', 'add', '--', *pfade)
    if _git(ziel, 'diff', '--cached', '--name-only', '-z'):
        # Ein Hilfscommit ausschliesslich in der Wegwerfkopie: keine Zeichnung.
        botschaft = 'Aktuelle Arbeitsbytes der Autorisierungs-Fixtures'
        _git(ziel, '-c', 'user.name=Pruefung', '-c', 'user.email=pruefung@example.invalid',
             '-c', 'commit.gpgsign=false', 'commit', '-m', botschaft)
    assert git_stand(ziel)['dirty'] == 'nein'
    assert _git(repo, 'rev-parse', 'HEAD').decode().strip() == commit
    assert _offene_dateien(repo) == offen, 'Arbeitsbaum waehrend des Fixture-Aufbaus veraendert'
    return ziel


def raeume_testverzeichnisse_auf() -> None:
    """Nur die von diesem Prozess angelegten Testverzeichnisse am Laufende entfernen."""
    _pruefbaum.cache_clear()
    _exporte.cache_clear()
    _testverzeichnisse.close()


# Rueckfall auch fuer direkte Helfer-Prozesse ohne pytest-Sessionabschluss.
atexit.register(raeume_testverzeichnisse_auf)


@lru_cache(maxsize=4)
def _exporte(repo: Path, commit: str) -> tuple[Path, Path, Path]:
    import datetime as dt
    from rechner_pipeline.bestand.config import load_config
    from rechner_pipeline.bestand.parquet_io import write_portfolio
    from tests.zugangsstrom import bestand_aus_zugangsstrom

    ort = tempverzeichnis("suite-kernregression-")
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
