"""pakete/: jeder festgehaltene Fall ist ein Paket, das seinen Pruefsummen entspricht.

Ein Paket ist die Eingabe des deterministischen Nachfahrens
(werkzeuge/welt/fall_nachfahren.sh). Das Skript faehrt nur ein Paket, das
seinen Pruefsummen entspricht und keine Datei darueber hinaus traegt. Liegt
ein Paket im Repository, gilt dieselbe Bedingung schon fuer den Baum —
sonst faellt eine verletzte Datei erst auf, wenn jemand den Fall nachfaehrt,
und das dauert vierzig Minuten.

Geprueft wird Mechanik: Pflichtdateien, Pruefsummen, keine fremde Datei.
Die Bindungspruefung kontrolliert beide Commitstaende und ihre Geschichte.
Die CI laedt dafuer die vollstaendige lokale Geschichte.

Die Paketbindung ordnet die historischen Gegenstaende dem NACH-Commit des Pakets zu.
Der heutige Kern darf davon abweichen; seinen Nichtberuehrungsnachweis
liefert die echte Einzelvertragsregression auf der nachgefahrenen Welt.
Die lokale Geschichte muss deshalb vollstaendig vorliegen.

Knoten: klv
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[1]
PAKETE = REPO / "pakete"
PFLICHT = ("fall.conf", "rezept.sh", "ERWARTUNG", "STAND", "SHA256SUMS")

def _pakethelfer():
    pfad = REPO / "werkzeuge/welt/paketstand.py"
    spez = importlib.util.spec_from_file_location("paketstand_pruefung", pfad)
    modul = importlib.util.module_from_spec(spez)
    spez.loader.exec_module(modul)
    return modul


def _befunde(paket: Path) -> list[str]:
    befunde = [f"{name} fehlt" for name in PFLICHT if not (paket / name).is_file()]
    if befunde:
        return befunde
    eingetragen = set()
    for zeile in (paket / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        summe, _, pfad = zeile.partition("  ")
        eingetragen.add(pfad)
        datei = paket / pfad
        if not datei.is_file():
            befunde.append(f"{pfad} steht in SHA256SUMS, fehlt im Paket")
        elif hashlib.sha256(datei.read_bytes()).hexdigest() != summe:
            befunde.append(f"{pfad} weicht von seiner Pruefsumme ab")
    vorhanden = {p.relative_to(paket).as_posix() for p in paket.rglob("*") if p.is_file()}
    for pfad in sorted(vorhanden - eingetragen - {"SHA256SUMS"}):
        befunde.append(f"{pfad} liegt im Paket, steht nicht in SHA256SUMS")
    if not (paket / "STAND").read_text(encoding="utf-8").startswith("VOR="):
        befunde.append("STAND nennt keinen Stand VOR=<commit>")
    return befunde


def test_der_festgehaltene_fall_3_liegt_als_paket_im_repository():
    assert (PAKETE / "baldrian-klv-tg2015-fall3").is_dir()


def test_jedes_paket_entspricht_seinen_pruefsummen():
    pakete = sorted(p for p in PAKETE.iterdir() if p.is_dir())
    assert pakete
    for paket in pakete:
        assert _befunde(paket) == [], paket.name


def test_die_pruefung_sieht_eine_veraenderte_und_eine_fremde_datei(tmp_path):
    kopie = tmp_path / "paket"
    shutil.copytree(PAKETE / "baldrian-klv-tg2015-fall3", kopie)
    assert _befunde(kopie) == []

    rezept = kopie / "rezept.sh"
    rezept.write_bytes(rezept.read_bytes() + b"\n")
    assert _befunde(kopie) == ["rezept.sh weicht von seiner Pruefsumme ab"]

    shutil.rmtree(kopie)
    shutil.copytree(PAKETE / "baldrian-klv-tg2015-fall3", kopie)
    (kopie / "nachlieferung" / "dazugelegt.md").write_text("x", encoding="utf-8")
    assert _befunde(kopie) == [
        "nachlieferung/dazugelegt.md liegt im Paket, steht nicht in SHA256SUMS"
    ]


def test_jedes_paket_ist_auf_seinem_gebundenen_stand_nachfahrbar():
    h = _pakethelfer()
    pakete = sorted(p for p in PAKETE.iterdir() if p.is_dir())
    assert pakete
    for paket in pakete:
        _manifest, stand = h.pruefe_paket(paket)
        daten = h.lies_stand(stand)
        h.pruefe(REPO, daten)
        assert h.commit_hash(REPO, daten["NACH"]) == daten["KERNSTAND_SHA256"]


def test_die_bindung_sieht_falschen_nachfahrstand_und_kernhash():
    h = _pakethelfer()
    _manifest, stand = h.pruefe_paket(PAKETE / "baldrian-klv-tg2015-fall3")
    daten = h.lies_stand(stand)
    h.pruefe(REPO, daten)
    with pytest.raises(ValueError, match="erreichbar"):
        h.pruefe(REPO, {**daten, "NACH": "0" * 40})
    with pytest.raises(ValueError, match="Kernstand"):
        h.pruefe(REPO, {**daten, "KERNSTAND_SHA256": "0" * 64})


def _pruefe_nachfahrwelt(welt, paket):
    """Eine wiederverwendete reale Welt wird gegen alle Originalbytes geprueft."""
    h = _pakethelfer()
    manifest, stand = h.pruefe_paket(paket)
    daten = h.lies_stand(stand)
    assert h.pruefe_paket(welt / "nachfahrpaket")[0] == manifest
    h.pruefe(REPO, daten, welt / "baum-nach")
    h.pruefe_baum(welt / "baum-vor", daten["VOR"])
    bindung = " ".join((hashlib.sha256(manifest).hexdigest(), daten["VOR"],
                        daten["NACH"], daten["KERNSTAND_SHA256"]))
    assert (welt / "nachfahrbindung").read_text().strip() == bindung
    assert any(z.startswith(f"NACHGEFAHREN: {paket.name},")
               for z in (welt / "nachfahren.log").read_text().splitlines())
    fall = welt / "baum-nach/faelle" / paket.name
    for zeile in (paket / "ERWARTUNG").read_text().splitlines():
        if not zeile.strip() or zeile.startswith("#"):
            continue
        sha, name = zeile.split("  ", 1)
        assert hashlib.sha256((fall / name).read_bytes()).hexdigest() == sha, name
    return fall


@pytest.mark.langsam
def test_vollnachfahrt_und_einzelvertragliche_kernregression(tmp_path):
    """Historie auf ihrem Stand, heutige Werte aus zwei ganzen Paketprozessen.

    PLV_TEST_NACHFAHRWELT darf eine zuvor vollstaendig gefahrene Wegwerf-Welt
    unter /tmp nennen. Alle Paket-/Baum-/Ergebnisbytes werden erneut geprueft;
    die numerische Regression wird fuer jeden heutigen Kern neu ausgefuehrt.
    PLV_TEST_VOLLNACHFAHRT=1 fordert stattdessen den vollständigen Aufbau an.
    Ohne beide Anforderungen bleibt dieser Test sichtbar übersprungen.
    """
    vorgeschlagen = os.environ.get("PLV_TEST_NACHFAHRWELT")
    if not vorgeschlagen and os.environ.get("PLV_TEST_VOLLNACHFAHRT") != "1":
        pytest.skip("Nachfahrt und Kernregression auf Anforderung: PLV_TEST_NACHFAHRWELT "
                    "oder PLV_TEST_VOLLNACHFAHRT=1 setzen; CI-Lauf: Paketnachfahrt auf Anforderung")
    paket = PAKETE / "baldrian-klv-tg2015-fall3"
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHON": sys.executable,
           "BAUM": str(REPO), "PYTHONPATH": str(REPO / "src")}
    if vorgeschlagen:
        welt = Path(vorgeschlagen).resolve()
        assert welt.is_relative_to(Path(tempfile.gettempdir()).resolve()), "nur Wegwerf-Welten"
    else:
        aussen = tmp_path / "wegwerfwelt"
        welt = aussen / "lauf"
        env.update(SCHLUESSEL=str(aussen / "schluessel"),
                   MANDATGEBER="Simuliertes Entwicklungsmandat",
                   ENTSCHEIDER="Simulierte historische Rolle")
        with (tmp_path / "nachfahrt.log").open("w") as log:
            r = subprocess.run(["bash", str(REPO / "werkzeuge/welt/laufzeit_aufstellen.sh"),
                                str(welt), str(paket)], env=env, stdout=log, stderr=subprocess.STDOUT,
                               timeout=7200)
        assert r.returncode == 0, (tmp_path / "nachfahrt.log").read_text()[-5000:]
    fall = _pruefe_nachfahrwelt(welt, paket)
    with (tmp_path / "regression.log").open("w") as log:
        r = subprocess.run(["bash", str(REPO / "werkzeuge/welt/kernregression.sh"),
            "--alt-baum", str(welt / "baum-nach"), "--neu-baum", str(REPO),
            "--welt", str(welt), "--fallquelle", str(fall),
            "--linie", str(tmp_path / "vorlage"), "--out", str(tmp_path / "regression"),
            "--stichtag", "2026-01-01", "--stichtag", "2026-06-30",
            "--konvention", "monatsgenau", "--begruendung", "Paketregression nach ADR-027"],
            env=env, stdout=log, stderr=subprocess.STDOUT, timeout=3600)
    assert r.returncode == 0, (tmp_path / "regression.log").read_text()[-5000:]
    import json
    beleg = json.loads((tmp_path / "vorlage/abgeleitet/kern/regression.json").read_bytes())
    assert beleg["vertraege_geprueft"] > 0 and beleg["punkte_geprueft"] > beleg["vertraege_geprueft"]
    assert beleg["abweichungen"] == [] and beleg["groesste_abweichung"] == 0
    assert _pruefe_nachfahrwelt(welt, paket) == fall
