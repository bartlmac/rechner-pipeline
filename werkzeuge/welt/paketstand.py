"""Paketbindung lesen, bevor eine Welt oder ihr Fall angefasst wird.

Git bleibt in den Weltwerkzeugen, ausserhalb des deterministischen Pakets.
Der Gegenstand und sein Hashverfahren kommen aus dem bestehenden Vertrag.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

from rechner_pipeline.gates.kernstand_belegen import _sammelhash, kernstand_hash
from rechner_pipeline.gates._provenienz import bytecode_fehler
from rechner_pipeline.models.kernabnahme import gehoert_zum_kernstand, kernstand_pfade


def git(baum: Path, *args: str) -> bytes:
    lauf = subprocess.run(["git", "-C", str(baum), *args], capture_output=True)
    if lauf.returncode:
        raise ValueError(f"Git-Stand lokal nicht erreichbar ({' '.join(args)}); vollstaendige Geschichte bereitstellen")
    return lauf.stdout


def commit_hash(baum: Path, commit: str) -> str:
    eintraege = []
    for wurzel in kernstand_pfade():
        namen = git(baum, "ls-tree", "-rz", "--name-only", commit, "--", wurzel).decode().split("\0")
        zaehler = 0
        for name in filter(None, namen):
            if gehoert_zum_kernstand(name):
                eintraege.append((name, git(baum, "show", f"{commit}:{name}")))
                zaehler += 1
        if not zaehler:
            raise ValueError(f"Nachfahrstand {commit}: Gegenstand {wurzel} fehlt")
    return _sammelhash(eintraege)


def pruefe_paket(paket: Path) -> tuple[bytes, bytes]:
    if (paket / "SHA256SUMS").is_symlink():
        raise ValueError("SHA256SUMS ist ein Symlink")
    manifest = (paket / "SHA256SUMS").read_bytes()
    summen = {}
    stand = b""
    for zeile in manifest.decode("utf-8").splitlines():
        treffer = re.fullmatch(r"([0-9a-f]{64})  (.+)", zeile)
        if not treffer:
            raise ValueError("ungueltige Zeile in SHA256SUMS")
        sha, name = treffer.groups()
        pfad = PurePosixPath(name)
        if pfad.is_absolute() or ".." in pfad.parts or str(pfad) != name or name in summen or name == "SHA256SUMS":
            raise ValueError(f"ungueltiger oder doppelter Paketpfad: {name}")
        summen[name] = sha
    dateien = set()
    for datei in paket.rglob("*"):
        if datei.is_symlink():
            raise ValueError(f"Symlink im Paket: {datei.name}")
        if datei.is_file() and datei.relative_to(paket).as_posix() != "SHA256SUMS":
            name = datei.relative_to(paket).as_posix()
            dateien.add(name)
            inhalt = datei.read_bytes()
            if hashlib.sha256(inhalt).hexdigest() != summen.get(name):
                raise ValueError(f"Paketpruefsumme fehlt oder weicht ab: {name}")
            if name == "STAND":
                stand = inhalt
    if dateien != set(summen):
        raise ValueError("Dateimenge des Pakets weicht von SHA256SUMS ab")
    if not {"STAND", "ERWARTUNG", "fall.conf", "rezept.sh"} <= dateien:
        raise ValueError("Paket nennt den Stand nicht oder eine Pflichtdatei fehlt")
    return manifest, stand


def lies_stand(stand: bytes) -> dict[str, str]:
    daten = {}
    for zeile in stand.decode("utf-8").splitlines():
        feld, trenn, wert = zeile.partition("=")
        if not trenn or feld in daten or feld not in {"VOR", "NACH", "KERNSTAND_SHA256"}:
            raise ValueError("STAND: genau einmal VOR, NACH und KERNSTAND_SHA256 erforderlich")
        if not re.fullmatch(r"[0-9a-f]{40}" if feld != "KERNSTAND_SHA256" else r"[0-9a-f]{64}", wert):
            raise ValueError(f"STAND: ungueltiger Wert fuer {feld}")
        daten[feld] = wert
    if set(daten) != {"VOR", "NACH", "KERNSTAND_SHA256"}:
        raise ValueError("STAND nennt den Stand nicht vollstaendig: VOR, NACH und KERNSTAND_SHA256 erforderlich")
    return daten


def pruefe_baum(baum: Path, commit: str) -> None:
    """Git-Indexflags koennen status taeuschen, nie die gelesenen Bytes."""
    befunde = bytecode_fehler(baum)
    if befunde:
        raise ValueError("Bytecode passt nicht zum gebundenen Quelltext: " + "; ".join(befunde))
    verfolgt = set()
    for zeile in git(baum, "ls-tree", "-rz", commit).split(b"\0"):
        if not zeile:
            continue
        meta, name_roh = zeile.split(b"\t", 1)
        modus, art, blob = meta.decode().split()
        name = name_roh.decode()
        if name.split("/", 1)[0] in {"docs-local", "simulation", "regie"} or (Path(name).name.startswith(".env") and Path(name).name != ".env.example"):
            raise ValueError(f"geschuetzter Pfad wird nicht gelesen: {name}")
        verfolgt.add(name)
        pfad = baum / name
        if modus not in {"100644", "100755"} or art != "blob":
            raise ValueError(f"nicht unterstuetzter Eintrag im Laufbaum: {name}")
        if any(p.is_symlink() for p in (pfad, *pfad.parents) if p != baum.parent):
            raise ValueError(f"Symlink im Laufbaum: {name}")
        inhalt = pfad.read_bytes()
        ist = hashlib.sha1(f"blob {len(inhalt)}\0".encode() + inhalt).hexdigest()
        if ist != blob or bool(pfad.stat().st_mode & stat.S_IXUSR) != (modus == "100755"):
            raise ValueError(f"Dateibytes oder Modus weichen vom Nachfahrcommit ab: {name}")
    for wurzel in ("src", "werkzeuge"):
        for datei in (baum / wurzel).rglob("*"):
            if datei.suffix in {".py", ".xml", ".sh"} and datei.relative_to(baum).as_posix() not in verfolgt:
                raise ValueError(f"nicht versionierter ausfuehrbarer Eingang: {datei}")


def friere_ein(paket: Path, welt: Path, manifest: bytes) -> Path:
    """Die geprueften Bytes werden kopiert, nicht ueber Eingangslinks benutzt."""
    ziel = welt / "nachfahrpaket"
    if ziel.exists():
        if ziel.is_symlink():
            raise ValueError("die Paketkopie der Welt ist ein Symlink")
        ziel_manifest, _ = pruefe_paket(ziel)
        if ziel_manifest != manifest:
            raise ValueError("die Welt gehoert zu einem anderen Paket oder Fall")
        return ziel
    temp = Path(tempfile.mkdtemp(prefix="paket-im-bau-", dir=welt))
    shutil.copytree(paket, temp, dirs_exist_ok=True, symlinks=True)
    kopie_manifest, _ = pruefe_paket(temp)
    if kopie_manifest != manifest:
        raise ValueError("Paket wurde waehrend der Kopie getauscht")
    for datei in temp.rglob("*"):
        datei.chmod(0o500 if datei.is_dir() else 0o400)
    temp.rename(ziel)
    ziel.chmod(0o500)
    return ziel


def pruefe(baum: Path, daten: dict[str, str], laufbaum: Path | None = None) -> None:
    for feld in ("VOR", "NACH"):
        git(baum, "cat-file", "-e", daten[feld] + "^{commit}")
    git(baum, "merge-base", "--is-ancestor", daten["VOR"], daten["NACH"])
    git(baum, "merge-base", "--is-ancestor", daten["NACH"], "HEAD")
    if commit_hash(baum, daten["NACH"]) != daten["KERNSTAND_SHA256"]:
        raise ValueError("Nachfahrcommit traegt einen anderen Kernstand als das Paket")
    if laufbaum is not None:
        if git(laufbaum, "rev-parse", "HEAD").decode().strip() != daten["NACH"]:
            raise ValueError("Laufbaum steht nicht auf dem Nachfahrcommit des Pakets")
        if git(laufbaum, "status", "--porcelain").strip():
            raise ValueError("Laufbaum ist nicht sauber; Fortsetzung verweigert")
        if kernstand_hash(laufbaum) != daten["KERNSTAND_SHA256"]:
            raise ValueError("Laufbaum traegt einen anderen Kernstand als das Paket")
        pruefe_baum(laufbaum, daten["NACH"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paket", type=Path, nargs="?")
    parser.add_argument("--baum", required=True, type=Path)
    parser.add_argument("--laufbaum", type=Path)
    parser.add_argument("--vorbaum", type=Path)
    parser.add_argument("--vor")
    parser.add_argument("--nach")
    parser.add_argument("--einfrieren", type=Path)
    parser.add_argument("--paket-sha256")
    args = parser.parse_args()
    try:
        if args.paket is None:
            if not all(re.fullmatch(r"[0-9a-f]{40}", w or "") for w in (args.vor, args.nach)):
                raise ValueError("zum Binden --vor und --nach als vollstaendige Commits angeben")
            daten = {"VOR": args.vor, "NACH": args.nach,
                     "KERNSTAND_SHA256": commit_hash(args.baum, args.nach)}
            pruefe(args.baum, daten)
            if git(args.baum, "status", "--porcelain").strip():
                raise ValueError("der Paketbau braucht einen sauberen Codebaum")
            if kernstand_hash(args.baum) != daten["KERNSTAND_SHA256"]:
                raise ValueError("angenommener Nachfahrstand und exportierter Kernstand weichen ab")
            print("\n".join(f"{name}={wert}" for name, wert in daten.items()))
            return 0
        if args.vor or args.nach:
            raise ValueError("ein vorhandenes Paket wird nicht neu gebunden")
        manifest, stand = pruefe_paket(args.paket)
        paket_sha = hashlib.sha256(manifest).hexdigest()
        if args.paket_sha256 is not None and args.paket_sha256 != paket_sha:
            raise ValueError("Paket wurde nach der Pruefung getauscht")
        daten = lies_stand(stand)
        pruefe(args.baum, daten, args.laufbaum)
        if args.vorbaum:
            if git(args.vorbaum, "rev-parse", "HEAD").decode().strip() != daten["VOR"]:
                raise ValueError("Vorbaum steht nicht auf dem Vorcommit des Pakets")
            pruefe_baum(args.vorbaum, daten["VOR"])
        if args.einfrieren:
            print(friere_ein(args.paket, args.einfrieren, manifest))
            return 0
        print(daten["VOR"], daten["NACH"], daten["KERNSTAND_SHA256"], paket_sha)
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"HALT: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
