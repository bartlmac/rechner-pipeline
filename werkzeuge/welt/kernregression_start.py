"""Kernregression mit ganzen Paketen und einem gemeinsamen Datenplan fahren.

Die Programme laufen getrennt, mit demselben Interpreter. Der historische
Fall liefert Rechenauftraege, keine neue Abnahme. Eine Abweichung haelt den
Lauf an; auch ein vollstaendiger Beleg entscheidet keine menschliche Grenze.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from paketstand import git, lies_stand, pruefe_baum, pruefe_paket


def parser(*, optionen=None):
    p = argparse.ArgumentParser(description=__doc__)
    aktionen = [p.add_argument("--alt-baum", required=True, type=Path),
                p.add_argument("--neu-baum", required=True, type=Path)]
    z = p.add_mutually_exclusive_group(required=True)
    aktionen.extend([z.add_argument("--linie", type=Path),
                     z.add_argument("--fall", type=Path)])
    e = p.add_mutually_exclusive_group(required=True)
    aktionen.extend([e.add_argument("--welt", type=Path),
                     e.add_argument("--bestand", type=Path),
                     p.add_argument("--config", type=Path),
                     p.add_argument("--fallquelle", type=Path),
                     p.add_argument("--stichtag", action="append", required=True),
                     p.add_argument("--konvention", required=True),
                     p.add_argument("--begruendung", required=True),
                     p.add_argument("--out", required=True, type=Path)])
    if optionen is not None:
        optionen.extend(["--help", *(name for a in aktionen for name in a.option_strings)])
    return p


def fahre(a):
    # Beide Prozesse haben verschiedene Arbeitsverzeichnisse. Eingaben und
    # Ausgaben beziehen sich deshalb vorab auf den Ort des aeusseren Aufrufs.
    for feld in ("alt_baum", "neu_baum", "linie", "fall", "out", "welt", "bestand", "config", "fallquelle"):
        pfad = getattr(a, feld)
        if pfad is not None:
            setattr(a, feld, pfad.absolute())
    alt, neu = a.alt_baum.resolve(), a.neu_baum.resolve()
    if Path(__file__).resolve().parent != neu / "werkzeuge/welt":
        raise ValueError("den festen Regressionshelfer des NEU-Baums starten")
    zielart, ziel = ("--linie", a.linie.resolve()) if a.linie else ("--fall", a.fall.resolve())
    def lauf(baum, argv, *, erfolg=0):
        r = subprocess.run([sys.executable, *map(str, argv)], cwd=baum,
            env={**os.environ, "PYTHONPATH": str(baum / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True)
        if r.stderr:
            sys.stderr.write(r.stderr)
        if r.returncode != erfolg:
            raise ValueError(f"Rechenweg abgebrochen (Exit {r.returncode}): {r.stdout}")
        return r.stdout

    if a.linie and not ziel.exists():
        lauf(neu, ["-m", "rechner_pipeline.gates.stand_belegen", "linie", "--linie", ziel])
    if not (ziel / ("linie.json" if a.linie else "eingang.json")).is_file():
        raise ValueError("kein vorbereiteter Fall- oder Linienbereich")
    # Auch ein spaeterer Fehler vor dem eigentlichen Producer darf keinen
    # vorherigen gruenen Regressionsledger als letzten Versuch stehenlassen.
    lauf(neu, ["-m", "rechner_pipeline.gates.kernregression_lauf", zielart, ziel,
               "--repo-root", neu], erfolg=2)
    if a.out.exists():
        raise ValueError("Ausgabeverzeichnis liegt schon; fuer einen neuen Lauf einen neuen Namen nennen")
    if a.welt and (a.config or not a.fallquelle):
        raise ValueError("Nachfahrwelt braucht --fallquelle und kein --config")
    if a.bestand and not a.config:
        raise ValueError("Bestandsabbild braucht --config")
    commits = {baum: git(baum, "rev-parse", "HEAD").decode().strip() for baum in (alt, neu)}
    for baum, commit in commits.items():
        if git(baum, "status", "--porcelain").strip():
            raise ValueError(f"Codebaum ist nicht sauber: {baum}")
        pruefe_baum(baum, commit)
    git(neu, "merge-base", "--is-ancestor", commits[alt], commits[neu])
    if a.welt:
        _manifest, stand_roh = pruefe_paket(a.welt / "nachfahrpaket")
        stand = lies_stand(stand_roh)
        if commits[alt] != stand["NACH"]:
            raise ValueError("ALT ist nicht der Nachfahrcommit des Pakets")
        if a.fallquelle.resolve().parent != a.welt.resolve() / "baum-nach/faelle":
            raise ValueError("Fallquelle liegt nicht im NACH-Baum der Nachfahrwelt")
    lauf(neu, ["-m", "rechner_pipeline.gates.kernstand_belegen", zielart, ziel,
               "--repo-root", neu, "--von", commits[alt], "--begruendung", a.begruendung])
    a.out.mkdir(mode=0o700, parents=True)
    hier = neu / "werkzeuge/welt"
    planargs = [hier / "kernregression_plan.py", "--out", a.out / "daten",
                "--konvention", a.konvention]
    for tag in a.stichtag:
        planargs += ["--stichtag", tag]
    if a.welt:
        planargs += ["--welt", a.welt]
    else:
        planargs += ["--bestand", a.bestand, "--config", a.config]
    if a.fallquelle:
        planargs += ["--fall", a.fallquelle]
    plan = Path(lauf(neu, planargs).strip())
    if a.fallquelle:
        auftraege = a.out / "fallauftraege.json"
        lauf(alt, [hier / "kernregression_export.py", "--plan", plan,
                   "--repo-root", alt, "--auftraege-out", auftraege])
        plan = Path(lauf(neu, [hier / "kernregression_plan.py", "--vorplan", plan,
                              "--auftraege", auftraege]).strip())
    for art, baum in (("alt", alt), ("neu", neu)):
        lauf(baum, [hier / "kernregression_export.py", "--plan", plan,
                    "--repo-root", baum, "--out", a.out / f"{art}.json"])
    for baum, commit in commits.items():
        pruefe_baum(baum, commit)
    stdout = lauf(neu, ["-m", "rechner_pipeline.gates.kernregression_lauf", zielart, ziel,
                        "--repo-root", neu, "--plan", plan,
                        "--alt", a.out / "alt.json", "--neu", a.out / "neu.json"])
    ergebnis = json.loads(stdout)
    print(stdout, end="")
    if ergebnis["summary"]["abweichungen"]:
        raise ValueError("Kernregression zeigt Abweichungen; menschliche Klaerung erforderlich")


def main():
    argv = sys.argv[1:]
    try:
        fahre(parser().parse_args(argv))
    except SystemExit as exc:
        if exc.code:
            sperre_fehlstart(argv)
        return exc.code
    except (OSError, ValueError, KeyError) as exc:
        sperre_fehlstart(argv)
        print(f"HALT: {exc}", file=sys.stderr)
        return 2
    return 0


def sperre_fehlstart(argv):
    """Auch vor fahre ein eindeutig benanntes gueltiges Ziel sperren.

    Die Hilfe startet keinen Lauf. Bei fehlendem oder mehrdeutigem Ziel
    gibt es keinen benennbaren Laufledger. Die oeffentlichen Actions des
    Argumentparsers liefern die Namen fuer eindeutige Abkuerzungen.
    """
    from rechner_pipeline.gates._common import _argv_option, normalisiere_langoptionen

    optionen = []
    parser(optionen=optionen)
    normalisiert = normalisiere_langoptionen(argv, optionen)
    ziele = [(art, _argv_option(normalisiert, art)) for art in ("fall", "linie")]
    ziele = [(art, Path(wert).absolute()) for art, wert in ziele if wert]
    if len(ziele) != 1:
        return
    art, ziel = ziele[0]
    if not (ziel / ("linie.json" if art == "linie" else "eingang.json")).is_file():
        return
    repo = Path(__file__).resolve().parents[2]
    try:
        r = subprocess.run([sys.executable, "-m", "rechner_pipeline.gates.kernregression_lauf",
                            "--" + art, str(ziel), "--repo-root", str(repo)],
            cwd=repo, env={**os.environ, "PYTHONPATH": str(repo / "src"),
                           "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True)
        if r.returncode != 2:
            print(f"Fehlstart konnte seinen Ledger nicht sperren: {r.stdout} {r.stderr}", file=sys.stderr)
    except OSError as exc:
        print(f"Fehlstart konnte seinen Ledger nicht sperren: {exc}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
