"""Nichts rechnet auf einer Spez, deren Vokabular es nicht kennt.

Invariante (Nachzug zur T-Box 0.2.0): Jede Spez, die irgendein Teil des
Systems liest, spricht die geltende T-Box und das geltende Spez-Schema —
sonst wird sie verweigert, mit Ausweg. Bis hierher hielten das nur P-Q3
(A-Box) und P-K1 (``validate_spez``); die Bestandsstrecke
(Uebernahme, Verankerung, aktuarieller Test, Migrationscontrolling,
Fuehrungsprobe) las die Spez ohne jede Versionspruefung, und die
eingefrorenen Baldrian-Spez mit T-Box 0.1.0 liefen dort gruen durch — ein
Test, der seine Eingabe in der alten Gestalt mitbringt, auf einem Pfad, den
niemand prueft.

Bauform: EIN Lader (``spez.validierung.lade_spez_aus_bytes``; ``lade_spez``
delegiert) prueft beide Versionen; jeder Leser geht durch ihn.

* Ratsche (statisch, ``==``): je Modul unter ``src/rechner_pipeline`` und
  ``werkzeuge/`` die Aufrufe des Laders, die Zugriffe auf Spez-Dateien und
  jede Validierung einer ``TarifSpez`` am Lader vorbei — mit
  Positivkontrolle. Kein Modul oeffnet eine Spez, ohne den Lader zu rufen,
  ausser den benannten Ausnahmen.
* Verhalten je Leser: eine Spez mit fremder Version -> Verweigerung mit der
  Meldung des Laders, nicht gruen.
* Die eingefrorenen Fixtures: in ihrer ALTEN Gestalt (SHA-256 festgehalten)
  verweigert, ueber den benannten Weg gehoben.

Knoten: klv
"""

from __future__ import annotations

import ast
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from rechner_pipeline.ontologie import tbox
from rechner_pipeline.spez import validierung as sv

from tests.kernregression_testhelfer import pruefbaum

REPO = pruefbaum(Path(__file__).resolve().parents[1])
SRC = REPO / "src" / "rechner_pipeline"
WERKZEUGE = REPO / "werkzeuge"

LADER = {"lade_spez", "lade_spez_aus_bytes"}
PFAD = {"spez_pfad"}
DIREKT = {"model_validate", "model_validate_json"}


def _messen(quelle: str):
    """(Lader-Aufrufe, Zugriffe auf Spez-Dateien, Validierung am Lader vorbei)."""
    lader = pfad = direkt = 0
    for k in ast.walk(ast.parse(quelle)):
        if isinstance(k, ast.Call):
            name = (k.func.id if isinstance(k.func, ast.Name)
                    else k.func.attr if isinstance(k.func, ast.Attribute) else None)
            if name in LADER:
                lader += 1
            if name in PFAD:
                pfad += 1
            if (isinstance(k.func, ast.Attribute) and k.func.attr in DIREKT
                    and isinstance(k.func.value, ast.Name)
                    and k.func.value.id == "TarifSpez"):
                direkt += 1
            if isinstance(k.func, ast.Name) and k.func.id == "TarifSpez":
                direkt += 1
        if isinstance(k, ast.Constant) and isinstance(k.value, str) and (
                k.value.endswith("spez.json")):
            pfad += 1
        if (isinstance(k, ast.BinOp) and isinstance(k.op, ast.Div)
                and isinstance(k.right, ast.Constant) and k.right.value == "spez"):
            pfad += 1
    return lader, pfad, direkt


#: Gemessen auf dem Stand des Nachzugs. ``==``: ein neuer Leser, ein neuer
#: Zugriff auf eine Spez-Datei oder eine Validierung am Lader vorbei ist ein
#: Befund — der Leser muss den Lader rufen und hier eingetragen werden.
INVENTAR = {
    "werkzeuge/welt/kernregression_export.py": (1, 1, 0),
    # A-M4 bindet seit Pruefrunde G (G04) die Spez der Generation und haelt
    # jeden Beleg an ihre Regeln — ueber den Lader und die Tuer der Strecke.
    "gates/abnahmebericht.py": (1, 1, 0),
    "gates/aktuartest_lauf.py": (1, 1, 0),
    "gates/bestand_uebernehmen.py": (1, 1, 0),
    "gates/fuehrungsprobe.py": (1, 1, 0),
    "gates/gate_entscheid.py": (0, 1, 0),
    "gates/generation_golden.py": (1, 1, 0),
    # T28-04: A-M4 liest die bereits gebundene Spez auch fuer die wirksamen
    # ModelPoint-Grundlagen des Fuehrungswerts; beide Leser nutzen den Lader.
    "gates/migrationssuite_lauf.py": (2, 2, 0),
    "gates/verankerung_belegen.py": (1, 1, 0),
    "quellen/tafel_import.py": (1, 0, 0),
    "spez/erzeugen.py": (0, 0, 1),
    # 3: ``ergaenze_tarifregeln`` (ADR-024, Nachtrag) prueft ihr Ergebnis
    # mit dem Lader, wie die Hebung.
    "spez/validierung.py": (3, 4, 1),
}
#: Module, die eine Spez-Datei beruehren, OHNE auf ihr zu rechnen — je mit
#: Grund. Alle anderen mit Zugriff muessen den Lader rufen.
OHNE_LADER = {
    "gates/gate_entscheid.py": "hasht den Spez-Ordner fuer den Snapshot (Bytes, keine Rechnung)",
    "spez/erzeugen.py": "KONSTRUIERT die Spez aus der A-Box (Produzent, kein Leser)",
}


def _inventar():
    gemessen = {}
    for wurzel, praefix in ((SRC, ""), (WERKZEUGE, "werkzeuge/")):
        for p in sorted(wurzel.rglob("*.py")):
            wert = _messen(p.read_text(encoding="utf-8"))
            if any(wert):
                gemessen[praefix + str(p.relative_to(wurzel))] = wert
    return gemessen


def test_ratsche_positivkontrolle():
    probe = ('s = lade_spez(f, g)\np = spez_pfad(f, g)\nx = TarifSpez.model_validate(d)\n'
             'y = fall / "abgeleitet" / "spez"\nz = "klv-tg2015.spez.json"\n'
             'w = TarifSpez(**d)\n')
    assert _messen(probe) == (1, 3, 2)
    assert _messen("lade_abox(x)\nTarifSpezial.model_validate(d)\n") == (0, 0, 0)


def test_ratsche_kein_leser_am_lader_vorbei():
    gemessen = _inventar()
    assert gemessen == INVENTAR
    for modul, (lader, pfad, direkt) in gemessen.items():
        if modul == "spez/validierung.py" or modul in OHNE_LADER:
            continue
        assert lader >= 1, f"{modul} oeffnet eine Spez ohne den Lader"
        assert direkt == 0, f"{modul} validiert eine TarifSpez am Lader vorbei"


# --------------------------------------------------------------------------- #
# Der Lader selbst
# --------------------------------------------------------------------------- #

FIXTURES = {
    "baldrian_e2e": "cd68a9bb014441d702e952d7773cb3b02be3439eba853cabdcfb107c48d454ba",
    "baldrian2_e2e": "4763f7839c48816fd9508bcd0ad57e9674bc8319a5d5916d5e73255c3dceb1d2",
}


def _fixture(name: str) -> Path:
    return REPO / "tests" / "fixtures" / name / "klv-tg2015.spez.json"


def _alte_gestalt(roh: bytes) -> bytes:
    """Die Bytes vor der Hebung und vor den Tarifregeln: Die Hebung
    0.1.0 -> 0.2.0 aendert genau die Version, der Weg der Tarifregeln
    (``ergaenze_tarifregeln``, ADR-024, Nachtrag) fuegt genau die Bloecke
    ``tarifwerk`` und ``quellverfahren`` hinzu; beides zurueckgenommen
    ergibt die eingefrorene Datei."""
    daten = json.loads(roh)
    assert daten.pop("tarifwerk") and daten.pop("quellverfahren")
    assert daten["tbox_version"] == "0.2.0"
    return sv.spez_bytes({**daten, "tbox_version": "0.1.0"})


def _regeln(name: str) -> dict:
    return json.loads((_fixture(name).parent / "tarifregeln.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_die_eingefrorenen_spez_sind_in_alter_gestalt_verweigert_und_gehoben(name):
    """Der Beleg fuer den blinden Fleck: genau diese Bytes (SHA-256 vor dem
    Nachzug) liefen durch die Bestandsstrecke. Jetzt verweigert der Lader
    sie; die benannten Wege — Hebung, dann die im Lauf festgestellten
    Tarifregeln (``tarifregeln.json`` der Fixture) — ergeben byte-genau die
    heutige Fixture. Kein Byte der Fixture ist von Hand gesetzt."""
    heute = _fixture(name).read_bytes()
    alt = _alte_gestalt(heute)
    assert hashlib.sha256(alt).hexdigest() == FIXTURES[name]
    with pytest.raises(sv.SpezVersionFehler, match="0.1.0"):
        sv.lade_spez_aus_bytes(alt)
    gehoben = sv.hebe_spez_auf_geltende_version(alt)
    assert sv.ergaenze_tarifregeln(gehoben, _regeln(name)) == heute
    assert sv.lade_spez_aus_bytes(heute).tbox_version == tbox.TBOX_VERSION


def test_der_weg_der_tarifregeln_ueberschreibt_nicht_und_verlangt_den_beleg():
    """Der Weg fuer eingefrorene Spez traegt Regeln EIN, er aendert keine: Eine
    Spez mit Regeln wird verweigert (eine andere Regel ist eine neue
    Feststellung, A-Box), ein Merkmal ohne Fundstelle ebenso, und ein
    unvollstaendiger Satz besteht die Pflicht der Bestandsmigration nicht."""
    from rechner_pipeline.spez.tarifregeln import TarifregelnFehler

    heute = _fixture("baldrian2_e2e").read_bytes()
    regeln = _regeln("baldrian2_e2e")
    with pytest.raises(ValueError, match="bereits Tarifregeln"):
        sv.ergaenze_tarifregeln(heute, regeln)
    gehoben = sv.hebe_spez_auf_geltende_version(_alte_gestalt(heute))
    ohne_fundstelle = json.loads(json.dumps(regeln))
    ohne_fundstelle["tarifwerk"]["stoab_je_baustein"]["fundstelle"] = " "
    with pytest.raises(ValueError, match="Fundstelle"):
        sv.ergaenze_tarifregeln(gehoben, ohne_fundstelle)
    unvollstaendig = json.loads(json.dumps(regeln))
    del unvollstaendig["quellverfahren"]["dk_stichtag"]
    with pytest.raises(TarifregelnFehler, match="quellverfahren.dk_stichtag"):
        sv.ergaenze_tarifregeln(gehoben, unvollstaendig)


@pytest.mark.parametrize("feld, wert", [
    ("tbox_version", "0.1.0"), ("tbox_version", "999.0.0"), ("spez_version", "0.0.9")])
def test_der_lader_verweigert_jede_fremde_version(feld, wert):
    """Mutationsprobe: die Versionspruefung im Lader entfernen -> rot."""
    daten = json.loads(_fixture("baldrian2_e2e").read_bytes())
    daten[feld] = wert
    with pytest.raises(sv.SpezVersionFehler, match="Ausweg"):
        sv.lade_spez_aus_bytes(sv.spez_bytes(daten))


def test_jeder_schritt_der_linie_hat_eine_spez_hebung():
    linie = tbox.TBOX_VERSIONEN
    assert set(sv.SPEZ_HEBUNGEN) == set(zip(linie, linie[1:]))


def test_heben_kennt_nur_deklarierte_uebergaenge():
    daten = json.loads(_fixture("baldrian2_e2e").read_bytes())
    with pytest.raises(ValueError, match="bereits"):
        sv.hebe_spez_auf_geltende_version(sv.spez_bytes(daten))
    with pytest.raises(ValueError, match="Uebergang"):
        sv.hebe_spez_auf_geltende_version(sv.spez_bytes({**daten, "tbox_version": "0.0.9"}))
    with pytest.raises(ValueError, match="Spez-Schema"):
        sv.hebe_spez_auf_geltende_version(sv.spez_bytes(
            {**daten, "tbox_version": "0.1.0", "spez_version": "0.0.9"}))


# --------------------------------------------------------------------------- #
# Verhalten je Leser: fremde Version -> Verweigerung
# --------------------------------------------------------------------------- #

#: Der Exit, mit dem JEDER Leser einen Fehler des Laders beendet (Pruefrunde
#: I, I16): ein Kommando ohne Ledger-Contract mit 2 (Eingabe nicht
#: verwendbar); ein Gate mit Ledger-Contract mit dem Code, den SEIN Vertrag
#: fuer eine nicht verwendbare Eingabe vorsieht, benannt im Ledger. Gemessen,
#: nicht gesetzt, beide schon auf 9fa1538: P-K1 fuehrt jeden blockierenden
#: Befund seiner Eingaben (A-Box, Vorverdichtung, Spez) unter 30 (Code
#: ``spez``); A-M4 fuehrt einen Bruch der Belege und ihrer Bindung unter 20
#: (Code ``suite_scope_contract``).
EXIT_BEI_LADERFEHLER = {
    "werkzeuge/welt/kernregression_export.py": 2,
    "quellen/tafel_import.py": 2,
    "gates/generation_golden.py": 30,
    "gates/abnahmebericht.py": 20,
    "gates/bestand_uebernehmen.py": 2,
    "gates/verankerung_belegen.py": 2,
    "gates/aktuartest_lauf.py": 2,
    "gates/migrationssuite_lauf.py": 2,
    "gates/fuehrungsprobe.py": 2,
}


def _verweigert_benannt(aufruf, capsys, *, exit_code: int = 2) -> str:
    """JEDER Leser verweigert einen Fehler des Laders BENANNT: der Exit seines
    Vertrags (:data:`EXIT_BEI_LADERFEHLER`) mit der Meldung des Laders (auf
    stderr bzw. im Ergebnis eines Gates), keine Ausnahme (Pruefrunde H und I:
    ein Traceback ist ein Fehler ohne Ausweg).

    Mutationsprobe: das Laden wieder vor den Fang ziehen -> rot."""
    ergebnis = aufruf()   # eine Ausnahme hier ist der Befund
    code = ergebnis[0] if isinstance(ergebnis, tuple) else getattr(ergebnis, "exit_code", ergebnis)
    assert code == exit_code, f"erwartet Exit {exit_code}, erhalten {code!r}"
    text = json.dumps(getattr(ergebnis, "errors", []), ensure_ascii=False)
    return text + capsys.readouterr().err


def _alte_spez_in(fall: Path, generation: str) -> None:
    _stoere_spez(fall, generation, "version")


#: Drei Fehlerklassen des Laders, je an jeder Spez herstellbar: fremde
#: Version (SpezVersionFehler), ein Regelblock, der kein Objekt ist
#: (SpezRegelwertFehler), ein Feld ausserhalb des Schemas (Pydantic).
LADERFEHLER = {
    "version": lambda d: d.__setitem__("tbox_version", "0.1.0"),
    "regelwert": lambda d: d.__setitem__("tarifwerk", 5),
    "schema": lambda d: d.__setitem__("feld_ausserhalb_des_schemas", 1),
}


def _stoere_spez(fall: Path, generation: str, art: str) -> str:
    """Die Spez des Falls stoeren und die Meldung zurueckgeben, die der Lader
    SELBST zu diesen Bytes gibt (erste Zeile) — gegen sie wird jeder Leser
    gehalten."""
    pfad = sv.spez_pfad(fall, generation)
    daten = json.loads(pfad.read_bytes())
    LADERFEHLER[art](daten)
    roh = sv.spez_bytes(daten)
    pfad.write_bytes(roh)
    with pytest.raises(ValueError) as exc:
        sv.lade_spez_aus_bytes(roh)
    return str(exc.value).splitlines()[0]


@pytest.fixture(scope="module")
def pk1_basis(tmp_path_factory):
    from tests.e2e_fixture import bereite_pk1_fall

    return bereite_pk1_fall(tmp_path_factory.mktemp("pk1_basis"), ("klv/tg2012",))


def _pk1_kopie(pk1_basis: Path, tmp_path: Path) -> Path:
    fall = tmp_path / "fall"
    shutil.copytree(pk1_basis, fall)
    return fall


@pytest.mark.parametrize("art", sorted(LADERFEHLER))
def test_p_k1_verweigert_eine_spez_fremder_version(art, pk1_basis, tmp_path, capsys):
    """P-K1 (Ledger-Contract): Code ``spez``, Exit 30, die Meldung des Laders."""
    from rechner_pipeline.gates.generation_golden import main as pk1

    fall = _pk1_kopie(pk1_basis, tmp_path)
    lader = _stoere_spez(fall, "klv/tg2012", art)
    meldung = _verweigert_benannt(lambda: pk1([
        "--fall", str(fall), "--generation", "klv/tg2012",
        "--repo-root", str(REPO)]), capsys,
        exit_code=EXIT_BEI_LADERFEHLER["gates/generation_golden.py"])
    assert lader in meldung and '"code": "spez"' in meldung, meldung


@pytest.mark.parametrize("art", sorted(LADERFEHLER))
def test_der_tafelimport_verweigert_eine_spez_fremder_version(art, pk1_basis, tmp_path, capsys):
    """Pruefrunde I (I16): Der Tafelimport liess jeden Fehler des Laders als
    Traceback mit Exit 1 durch (er fing nur ``TafelImportFehler``)."""
    from rechner_pipeline.quellen.tafel_import import main as tafel_import

    fall = _pk1_kopie(pk1_basis, tmp_path)
    lader = _stoere_spez(fall, "klv/tg2012", art)
    meldung = _verweigert_benannt(lambda: tafel_import([
        "--fall", str(fall), "--generation", "klv/tg2012",
        "--tafeln-xml", str(tmp_path / "tafeln.xml"), "--dry-run"]), capsys,
        exit_code=EXIT_BEI_LADERFEHLER["quellen/tafel_import.py"])
    assert lader in meldung, meldung


def test_der_tafelimport_endet_als_prozess_ohne_traceback(pk1_basis, tmp_path):
    """Dasselbe als echtes Prozessende (``python -m``): Exit 2, die Meldung
    des Laders auf stderr, kein Traceback."""
    import os
    import subprocess
    import sys

    fall = _pk1_kopie(pk1_basis, tmp_path)
    lader = _stoere_spez(fall, "klv/tg2012", "regelwert")
    umgebung = {**os.environ, "PYTHONPATH": str(REPO / "src"),
                "PYTHONDONTWRITEBYTECODE": "1"}
    lauf = subprocess.run(
        [sys.executable, "-m", "rechner_pipeline.quellen.tafel_import",
         "--fall", str(fall), "--generation", "klv/tg2012",
         "--tafeln-xml", str(tmp_path / "tafeln.xml"), "--dry-run"],
        capture_output=True, text=True, cwd=tmp_path, env=umgebung, timeout=300)
    assert lauf.returncode == 2, (lauf.returncode, lauf.stderr)
    assert "Traceback" not in lauf.stderr, lauf.stderr
    assert lader in lauf.stderr, lauf.stderr


@pytest.fixture(scope="module")
def kopie_mit_alter_spez(tmp_path_factory, gefahrener_fall):
    """Der gefahrene Baldrian-Fall (Lauf 2), kopiert, mit der Spez in ihrer
    eingefrorenen Gestalt (T-Box 0.1.0). Alles andere ist der gruene Lauf —
    eine Verweigerung kommt also aus der Spez, nicht aus einer fehlenden
    Eingabe; das zeigt die Meldung."""
    from tests.test_baldrian2_e2e import GENERATION

    basis = tmp_path_factory.mktemp("spez_alt")
    fall = basis / "fall"
    shutil.copytree(gefahrener_fall, fall)
    pfad = sv.spez_pfad(fall, GENERATION)
    pfad.write_bytes(_alte_gestalt(pfad.read_bytes()))
    return fall


from tests.test_baldrian2_e2e import gefahrener_fall  # noqa: E402,F401  (Modul-Fixture)


def _e2e():
    import tests.test_baldrian2_e2e as e2e

    return e2e


def test_die_uebernahme_verweigert_eine_spez_fremder_version(kopie_mit_alter_spez, capsys):
    from rechner_pipeline.gates import bestand_uebernehmen

    e2e, fall = _e2e(), kopie_mit_alter_spez
    meldung = _verweigert_benannt(lambda: bestand_uebernehmen.main([
        "--fall", str(fall),
        "--zeilen", str(fall / "abgeleitet" / "transformation" / "zeilen.json"),
        "--tarif-generation", e2e.TARIF_GENERATION, "--stichtag", e2e.STICHTAG_1,
        "--vorgeschichte", e2e.METADATEN, "--generation-spez", e2e.GENERATION,
        "--anfangszustand", "materialisieren", "--anker-erwartungswerte", e2e.ANKER,
        "--out-dir", str(fall / "abgeleitet" / "bestand-probe"),
    ] + e2e._lieferungs_flags()), capsys)
    assert "geltend sind" in meldung, meldung


def test_die_verankerung_verweigert_eine_spez_fremder_version(kopie_mit_alter_spez, capsys):
    from rechner_pipeline.gates import verankerung_belegen

    e2e, fall = _e2e(), kopie_mit_alter_spez
    meldung = _verweigert_benannt(lambda: verankerung_belegen.main([
        "--fall", str(fall), "--repo-root", str(REPO), "--generation", e2e.GENERATION,
        "--zeilen", str(fall / "abgeleitet" / "transformation" / "zeilen.json"),
        "--vorgeschichte", e2e.METADATEN, "--anker-erwartungswerte", e2e.ANKER,
        "--config", str(fall / "abgeleitet" / "bestand-config.toml"),
        "--stichtag", e2e.STICHTAG_1,
    ] + e2e._lieferungs_flags()), capsys)
    assert "geltend sind" in meldung, meldung


def test_der_aktuarielle_test_verweigert_eine_spez_fremder_version(kopie_mit_alter_spez, capsys):
    from rechner_pipeline.gates import aktuartest_lauf

    e2e, fall = _e2e(), kopie_mit_alter_spez
    bestand = fall / "abgeleitet" / "bestand"
    abnahme, erwartung = e2e.ABNAHMEN[0]
    meldung = _verweigert_benannt(lambda: aktuartest_lauf.main([
        "--fall", str(fall), "--abnahme", abnahme, "--generation", e2e.GENERATION,
        "--erwartungswerte", erwartung, "--stichprobe", e2e.STICHPROBE,
        "--bestand", str(bestand / "bestand.parquet"),
        "--zeilen", str(fall / "abgeleitet" / "transformation" / "zeilen.json"),
        "--vorgeschichte", e2e.METADATEN, "--anker-erwartungswerte", e2e.ANKER,
        "--schicht", str(fall / "abgeleitet" / "schichten" / "verankerung_schichten.json"),
        "--repo-root", str(REPO),
    ] + e2e._lieferungs_flags()), capsys)
    assert "geltend sind" in meldung, meldung


def test_das_migrationscontrolling_verweigert_eine_spez_fremder_version(kopie_mit_alter_spez, capsys):
    from rechner_pipeline.gates import migrationssuite_lauf

    e2e, fall = _e2e(), kopie_mit_alter_spez
    meldung = _verweigert_benannt(lambda: migrationssuite_lauf.main([
        "--fall", str(fall), "--generation", e2e.GENERATION,
        "--abzug-1", e2e.ABZUG_1, "--abzug-2", e2e.ABZUG_2,
        "--gevo-protokoll", e2e.PROTOKOLL,
        "--bestand", str(fall / "abgeleitet" / "bestand" / "bestand.parquet"),
        "--config", str(fall / "abgeleitet" / "bestand-config.toml"),
        "--stichtag-1", e2e.STICHTAG_1, "--stichtag-2", e2e.STICHTAG_2,
        "--zeilen", str(fall / "abgeleitet" / "transformation" / "zeilen.json"),
        "--vorgeschichte", e2e.METADATEN, "--anker-erwartungswerte", e2e.ANKER,
        "--schicht", str(fall / "abgeleitet" / "schichten" / "verankerung_schichten.json"),
        "--repo-root", str(REPO),
    ] + e2e._lieferungs_flags()), capsys)
    assert "geltend sind" in meldung, meldung


def test_die_fuehrungsprobe_verweigert_eine_spez_fremder_version(kopie_mit_alter_spez, capsys):
    from rechner_pipeline.gates import fuehrungsprobe

    e2e, fall = _e2e(), kopie_mit_alter_spez
    meldung = _verweigert_benannt(lambda: fuehrungsprobe.main([
        "--fall", str(fall), "--repo-root", str(REPO), "--generation", e2e.GENERATION,
        "--uebernahme", str(fall / "abgeleitet" / "bestand"),
        "--fortschreibung", str(fall / "abgeleitet" / "bestand-nach"),
        "--config", str(fall / "abgeleitet" / "bestand-config.toml"),
        "--zeilen", str(fall / "abgeleitet" / "transformation" / "zeilen.json"),
        "--vorgeschichte", e2e.METADATEN, "--stichtag", e2e.STICHTAG_1,
        "--anker-erwartungswerte", e2e.ANKER,
        "--schicht", str(fall / "abgeleitet" / "schichten" / "verankerung_schichten.json"),
    ] + e2e._lieferungs_flags()), capsys)
    assert "geltend sind" in meldung, meldung


def test_a_m4_verweigert_eine_spez_fremder_version(kopie_mit_alter_spez):
    """A-M4 bindet die Spez der Generation, die die Suite nennt (Pruefrunde
    G, G04) — ueber den Lader: eine Spez fremder Version ist kein Soll."""
    from rechner_pipeline.gates import abnahmebericht

    fall = kopie_mit_alter_spez
    suite = json.loads((fall / "abgeleitet" / "berichte" / "migrationssuite.json")
                       .read_text(encoding="utf-8"))
    regeln, bindung, fehler = abnahmebericht._tarifregeln_soll(fall, suite)
    assert regeln is None and bindung is None
    assert any("geltend sind" in f for f in fehler), fehler


def test_a_m4_verweigert_eine_spez_fremder_version_benannt(kopie_mit_alter_spez, tmp_path,
                                                          capsys):
    """Dasselbe am Kommando (Pruefrunde I, I16): A-M4 endet ohne Ausnahme mit
    dem Exit seines Vertrags fuer einen Bruch der Belege (20) und der Meldung
    des Laders im Ergebnis."""
    from rechner_pipeline.gates import abnahmebericht

    e2e = _e2e()
    # Eine eigene Kopie mit der Platzhalter-A-Box des Schnitts (er fuehrt
    # keine; die Scope-Bindung braucht nur die Datei, wie in
    # test_am4_fuehrungswert_und_tarifregeln) — sonst endet A-M4 schon an
    # der Bindung, bevor es die Spez liest.
    fall = tmp_path / "fall"
    shutil.copytree(kopie_mit_alter_spez, fall)
    (fall / "abgeleitet" / "abox").mkdir()
    (fall / "abgeleitet" / "abox" / "abox.json").write_text("{}", encoding="utf-8")
    berichte = fall / "abgeleitet" / "berichte"
    transformation = fall / "abgeleitet" / "transformation"
    meldung = _verweigert_benannt(lambda: abnahmebericht.main([
        "--fall", str(fall), "--suite", str(berichte / "migrationssuite.json"),
        "--titel", "Migrationsabnahme Testschnitt",
        "--stichtag-1", e2e.STICHTAG_1, "--stichtag-2", e2e.STICHTAG_2,
        "--spec", str(transformation / "abzug.spec.json"),
        "--transformation-ergebnis", str(transformation / "ergebnis.json"),
        "--bestandsbericht-vor", str(berichte / "bestandsbericht-vor.html"),
        "--bestandsbericht-nach", str(berichte / "bestandsbericht-nach.html"),
        "--repo-root", str(REPO),
        "--diagnostics-dir", str(tmp_path / "diagnostics"),
    ]), capsys, exit_code=EXIT_BEI_LADERFEHLER["gates/abnahmebericht.py"])
    assert "geltend sind" in meldung, meldung


@pytest.mark.parametrize("art", sorted(LADERFEHLER))
def test_kernregression_verweigert_eine_fremde_spez_benannt(art, pk1_basis, tmp_path, capsys, monkeypatch):
    """Die neuen Fuehrungswert-Eingaben laufen durch denselben Spez-Lader.

    Die uebrige Bestandsbewertung ist fuer diesen einzelnen Fehlerpfad
    ersetzt; Rechenweg, Lader, Bytes und oeffentlicher Fehlerfang sind echt.
    """
    from tests.test_kernregression_export import _helfer

    fall = _pk1_kopie(pk1_basis, tmp_path)
    lader = _stoere_spez(fall, "klv/tg2012", art)
    helper = _helfer("export")
    aufruf = {"argv": ["--fall", str(fall), "--generation", "klv/tg2012",
        "--abzug-1", "a.csv", "--abzug-2", "b.csv", "--gevo-protokoll", "g.csv",
        "--bestand", "bestand.parquet", "--config", "bestand.toml",
        "--stichtag-1", "2026-01-01", "--stichtag-2", "2027-01-01",
        "--repo-root", str(REPO)]}

    def fuehrungswertpfad(plan, repo):
        return helper._fuehrungswertargumente(aufruf, repo, lambda p: Path(p).read_bytes())

    monkeypatch.setattr(helper, "exportiere", fuehrungswertpfad)
    meldung = _verweigert_benannt(lambda: helper.main([
        "--plan", str(tmp_path / "plan.json"), "--repo-root", str(REPO),
        "--out", str(tmp_path / "export.json")]), capsys)
    assert lader in meldung
    assert not (tmp_path / "export.json").exists()


def test_jeder_leser_hat_seinen_verhaltenstest():
    """Die Menge der Leser (Ratsche) und die Menge der Verhaltenstests sind
    dieselbe: ein neuer Leser ohne Verhaltenstest ist rot. Und jeder
    Verhaltenstest haelt seinen Leser an ``_verweigert_benannt`` mit dem Exit
    seines Vertrags — keine Ausnahme, benannter Exit, Meldung des Laders
    (Pruefrunde I, I16; statisch, ueber den Quelltext der Tests)."""
    import inspect

    leser = {m for m, (lader, _, _) in INVENTAR.items()
             if lader and m != "spez/validierung.py"}
    assert leser == set(VERHALTENSTESTS) == set(EXIT_BEI_LADERFEHLER)
    for modul, name in VERHALTENSTESTS.items():
        assert name in globals(), name
        quelle = inspect.getsource(globals()[name])
        assert "_verweigert_benannt(" in quelle, name
        if EXIT_BEI_LADERFEHLER[modul] != 2:
            assert f'EXIT_BEI_LADERFEHLER["{modul}"]' in quelle, name
    # Positivkontrolle: der fruehere Weg, der eine Ausnahme durchliess, ist weg.
    assert "_verweigert" not in globals()


VERHALTENSTESTS = {
    "werkzeuge/welt/kernregression_export.py": "test_kernregression_verweigert_eine_fremde_spez_benannt",
    "gates/abnahmebericht.py": "test_a_m4_verweigert_eine_spez_fremder_version_benannt",
    "gates/generation_golden.py": "test_p_k1_verweigert_eine_spez_fremder_version",
    "quellen/tafel_import.py": "test_der_tafelimport_verweigert_eine_spez_fremder_version",
    "gates/bestand_uebernehmen.py": "test_die_uebernahme_verweigert_eine_spez_fremder_version",
    "gates/verankerung_belegen.py": "test_die_verankerung_verweigert_eine_spez_fremder_version",
    "gates/aktuartest_lauf.py": "test_der_aktuarielle_test_verweigert_eine_spez_fremder_version",
    "gates/migrationssuite_lauf.py":
        "test_das_migrationscontrolling_verweigert_eine_spez_fremder_version",
    "gates/fuehrungsprobe.py": "test_die_fuehrungsprobe_verweigert_eine_spez_fremder_version",
}
