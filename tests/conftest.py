"""Testgruppen — abgeleitet, nicht abgetippt.

Die Suite ist auf rund 2400 Tests gewachsen und braucht am Stueck rund
zwanzig Minuten. Das ist als Vorbedingung JEDES Commits untragbar
geworden. Dieses Modul macht Teillaeufe moeglich, ohne die Regel
aufzuweichen: Die volle Suite bleibt die Commit-Vorbedingung, aber der
Weg dorthin hat jetzt Zwischenstufen.

Die Standard-Suite prüft die schnellen Paketbindungen. Historische Nachfahrt
und Kernregression sind auf Anforderung sichtbar zugeschaltet, sonst mit Grund
übersprungen: PLV_TEST_NACHFAHRWELT oder PLV_TEST_VOLLNACHFAHRT=1, alternativ
der manuelle CI-Lauf „Paketnachfahrt auf Anforderung“. A-K2 verlangt weiterhin
den Regressionsbeleg des Werkzeugs.

**Zwei Achsen, beide abgeleitet.**

1. *Knoten* (fachliche Linie) — aus der ``Knoten:``-Annotation im
   Modul-Docstring, die ``ontologie.code_index`` ohnehin drift-frei
   haelt. Ein Modul, das keine traegt, faellt dort auf, nicht hier.
   ``system/gates`` wird zu ``system_gates``, weil Marker keine
   Schraegstriche tragen. Das Vokabular ist damit das der KNOTEN
   (klv, bu, system_betrieb, ...) und nicht das der Schichten — wer
   ``-m kern`` versucht, bekommt eine leere Auswahl, keinen Fehler.
2. *Kosten* — ``langsam`` fuer die gemessenen Schwergewichte. Die Liste
   ist gemessen (``pytest --durations``), nicht geschaetzt, und ein Test
   in ``test_testgruppen.py`` haelt sie gegen die Wirklichkeit: ein
   Eintrag, den es nicht mehr gibt, ist ein Befund.

Warum abgeleitet und nicht annotiert: 128 Testmodule von Hand zu
markieren heisst, dass das 129. es vergisst — und ein Modul ohne Gruppe
faellt aus jedem Teillauf heraus, ohne dass es jemand merkt. Genau diese
Bauform ("Detektor ohne Treffer") hat in dieser Codebasis schon mehrfach
Fehler durchgelassen.

**Die Kommandos** (siehe auch ``AGENTS.md``)::

    pytest -m "not langsam"       # schnelle Rueckmeldung beim Bauen
    pytest -m system_betrieb      # eine Linie (klv, bu, system_betrieb,
                                  # system_bestand, system_assurance,
                                  # system_entscheid, system_architektur,
                                  # system_gates, system_fall,
                                  # system_skills, klv_tg2015, klv_tg2012)
    pytest -m "klv and not langsam"
    pytest $(git diff --name-only | python -m rechner_pipeline.ontologie.impact \\
             | python -c "import json,sys; print(' '.join(json.load(sys.stdin)['pytest_args']))")

Der letzte Weg ist der genaueste: ``ontologie.impact`` rechnet geaenderte
Dateien ueber die Import- und Knoten-Kanten auf die Testmodule um, die
sie ueberhaupt beruehren koennen.

Knoten: system/architektur
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent

#: Die gemessenen Schwergewichte (``pytest --durations``, 2026-09-20).
#: Zusammen tragen sie den weit groessten Teil der Laufzeit; ohne sie
#: laeuft der Rest in unter zwei Minuten. Wer hier etwas eintraegt,
#: nimmt es aus dem schnellen Lauf heraus — also nur mit Messung.
LANGSAM: frozenset = frozenset({
    "test_baldrian2_e2e.py",
    "test_baldrian_e2e.py",
    "test_betrieb_lange_geschichte.py",
    "test_betrieb_tageslauf.py",
    "test_betrieb_uebernahme.py",
    "test_betrieb_seite.py",
    "test_betrieb_neuaufsetzen.py",
    "test_betrieb_datenverlust_t24.py",
    "test_bestand_uebernommen_fortschreiben.py",
    "test_bestand_generator.py",
    "test_bestand_bewegung_klv.py",
    "test_code_karte_und_impact.py",
    "test_kern_algebraisch.py",
    "test_migrationssuite.py",
    "test_pk1_fixture_e2e.py",
    "test_at_pruefpunkte.py",
    # 2026-10-01 gemessen: zwei Fortschreibungen der PLV seit 1994 (je rund
    # 35 s) bzw. ein Tageslauf ueber 21 Monate mit zehnfachem Neugeschaeft.
    "test_plv_vorgaenge_im_configbestand.py",
    "test_betrieb_plv_vorgaenge.py",
})

#: Die Annotation steht irgendwo im Modul-Docstring — auch direkt hinter
#: den oeffnenden Anfuehrungszeichen (``"""Knoten: system/assurance``).
#: Ein Zeilenanker uebersah genau diese Schreibweise; gelesen wird
#: deshalb der DOCSTRING, nicht der Dateitext.
_KNOTEN = re.compile(r"^\s*Knoten:\s*(.+)$", re.M)


def _marker_namen(pfad: Path) -> list:
    """Die Marker eines Testmoduls: seine Knoten plus ggf. ``langsam``."""
    namen = []
    docstring = ast.get_docstring(ast.parse(pfad.read_text("utf-8"))) or ""
    treffer = _KNOTEN.search(docstring)
    if treffer:
        for knoten in treffer.group(1).split(","):
            knoten = knoten.strip()
            if knoten:
                namen.append(knoten.replace("/", "_").replace("-", "_"))
    if pfad.name in LANGSAM:
        namen.append("langsam")
    return namen


def pytest_configure(config) -> None:
    """Die Marker anmelden, die in dieser Suite vorkommen.

    ``filterwarnings = error`` macht einen unbekannten Marker zum
    Fehler — das ist gewollt, aber es heisst, dass die Liste vollstaendig
    sein muss. Sie wird deshalb aus den Dateien selbst gebildet.
    """
    namen = {"langsam"}
    for pfad in sorted(TESTS.glob("test_*.py")):
        namen.update(_marker_namen(pfad))
    for name in sorted(namen):
        config.addinivalue_line(
            "markers", f"{name}: abgeleitete Testgruppe (tests/conftest.py)")


def pytest_sessionstart(session) -> None:
    """Den Baumwaechter starten — im Steuerprozess, nicht je xdist-Worker."""
    if hasattr(session.config, "workerinput"):
        return
    from tests.baumwaechter import Baumwaechter

    waechter = Baumwaechter(TESTS.parent)
    waechter.start()
    session.config._baumwaechter = waechter


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus) -> None:
    """Hat sich der Baum waehrend des Laufs veraendert, ist der Lauf rot."""
    from tests.kernregression_testhelfer import raeume_testverzeichnisse_auf

    # Auch jeder Worker besitzt Kopien; der Waechter gehoert nur dem Controller.
    raeume_testverzeichnisse_auf()
    waechter = getattr(session.config, "_baumwaechter", None)
    if waechter is None:
        return
    from tests.baumwaechter import urteil

    waechter.stop()
    session.exitstatus = urteil(waechter, int(session.exitstatus))


def pytest_terminal_summary(terminalreporter, exitstatus, config) -> None:
    """Der Waechter sagt in JEDEM Lauf, ob er geprueft hat und was er sah."""
    waechter = getattr(config, "_baumwaechter", None)
    if waechter is None:
        return
    for zeile in waechter.bericht():
        terminalreporter.write_line(zeile, red=bool(waechter.funde))
    from tests.rueckbau import bericht

    for zeile in bericht():
        terminalreporter.write_line(zeile, yellow=True)


def pytest_collection_modifyitems(config, items) -> None:
    """Jedem Test die Marker seines Moduls geben."""
    je_datei: dict = {}
    for item in items:
        pfad = Path(str(item.fspath))
        if pfad.name not in je_datei:
            je_datei[pfad.name] = _marker_namen(pfad)
        for name in je_datei[pfad.name]:
            item.add_marker(getattr(pytest.mark, name))
    _rueckbau_aussetzen(config, items)


def _rueckbau_aussetzen(config, items) -> None:
    """Die Tests der zurueckgebauten Faehigkeiten abwaehlen (tests/rueckbau.py).

    Eine Kennung der Liste, die es beim Sammeln der GANZEN Suite nicht gibt,
    ist ein Fehler: Ein umbenannter Test stuende sonst in der Liste und liefe
    trotzdem — oder umgekehrt nirgends. Geprueft wird das nur, wenn jede
    Testdatei gesammelt ist (ein Lauf ueber einzelne Dateien kennt die
    uebrigen Kennungen nicht)."""
    from tests.rueckbau import LISTE, ausgesetzt, teile

    liste = ausgesetzt()
    if not liste:
        return
    stellen, ohne_test = teile([item.nodeid for item in items], liste)
    gesammelt = {Path(str(item.fspath)).name for item in items}
    alle = {p.name for p in TESTS.glob("test_*.py")}
    auswahl = bool(config.option.keyword or config.option.markexpr)
    # Im xdist-Worker wird nicht abgebrochen: Der Abbruch erschiene dort als
    # interner Fehler ohne diese Meldung. Dort faengt es der Test der Liste
    # (tests/test_rueckbau_fall2.py), der die Suite eigens sammelt.
    im_worker = hasattr(config, "workerinput")
    if ohne_test and gesammelt >= alle and not auswahl and not im_worker:
        raise pytest.UsageError(
            f"{LISTE.name} nennt {len(ohne_test)} Kennung(en), die es in der Suite nicht "
            f"gibt, z. B. {ohne_test[0]} — umbenannt oder geloescht? Die Liste nachziehen.")
    weg = set(stellen)
    config.hook.pytest_deselected(items=[items[i] for i in stellen])
    items[:] = [item for i, item in enumerate(items) if i not in weg]


def pytest_collection_finish(session) -> None:
    """Ein ``-m``-Ausdruck, der NICHTS auswaehlt, ist ein Fehler.

    pytest meldet eine leere Auswahl als Erfolg — "0 selected, 2381
    deselected", Exit 0. Wer sich im Markernamen vertippt oder eine
    SCHICHT statt eines KNOTENS nennt (``-m kern`` gibt es nicht),
    bekommt einen gruenen Lauf, der nichts geprueft hat. Das ist der
    Detektor ohne Treffer in Reinform, und mir ist er beim Schreiben
    dieser Datei selbst passiert.
    """
    ausdruck = session.config.option.markexpr
    if ausdruck and not session.items:
        raise pytest.UsageError(
            f"-m {ausdruck!r} waehlt keinen einzigen Test aus. Ein leerer "
            "Lauf ist kein gruener Lauf. Bekannte Gruppen: "
            + ", ".join(sorted(
                {n for p in TESTS.glob("test_*.py") for n in _marker_namen(p)}))
        )


@pytest.fixture(autouse=True, scope="session")
def _testschluesselring():
    """Jede Registrierung im Testlauf prueft die Freigabesignatur mit dem
    Testring (tests/freigabe_testschluessel.py) — die Naht
    ``betrieb.uebernahme._STANDARD_SCHLUESSELRING``. Produktiv ist sie
    None; dort kommt der Ring aus ``--freigabe-schluessel``.

    SESSION-weit, nicht je Funktion: Modul-weite Fixtures (etwa
    ``gefuehrt_mit_schicht`` in test_betrieb_drift_n01) registrieren ihren
    Eingang, BEVOR eine funktionsweite Naht greift — der Eingang stuende
    dann als "nicht verifiziert" da, und der Tageslauf verweigerte ihn,
    genau wie entschieden. Tests, die den unverifizierten Zustand pruefen,
    setzen die Naht per monkeypatch selbst auf None (funktionsweit,
    darunter bleibt der Testring)."""
    from rechner_pipeline.betrieb import uebernahme as _ueb
    from tests.freigabe_testschluessel import TESTRING

    vorher = _ueb._STANDARD_SCHLUESSELRING
    _ueb._STANDARD_SCHLUESSELRING = TESTRING
    yield
    _ueb._STANDARD_SCHLUESSELRING = vorher


@pytest.fixture(autouse=True, scope="session")
def _testbetriebsschluessel():
    """Jeder Tageslauf im Testlauf zeichnet und prueft mit dem
    Test-Betriebsschluessel (tests/freigabe_testschluessel.py) — die Naht
    ``betrieb.tageslauf._STANDARD_BETRIEBSZEICHNUNG``. Produktiv ist sie
    None; dort kommen Schluessel und Ordnung aus ``--schluessel`` und
    ``--zeichnungsordnung``, und ohne sie laeuft kein Tag.

    Schluessel und Ordnung liegen in einem eigenen Temp-Verzeichnis
    AUSSERHALB des pytest-Basisverzeichnisses: Die Naht wird bei jedem
    Aufruf mit denselben Regeln geladen wie ein ausdruecklicher Schluessel
    (nicht in der Ablage, 0600, ein Hardlink), und die Ablagen der Tests
    liegen unter dem Basisverzeichnis. SESSION-weit aus demselben Grund wie
    der Freigabe-Testring: Modul-Fixtures fuehren Tage, bevor eine
    funktionsweite Naht griffe. Tests, die den Zustand ohne Schluessel
    pruefen, setzen die Naht per monkeypatch auf None."""
    import json
    from tests.kernregression_testhelfer import tempverzeichnis

    from rechner_pipeline.betrieb import tageslauf as _tl
    from tests.freigabe_testschluessel import BETRIEBSKEY, betriebsordnung

    verzeichnis = tempverzeichnis("betriebsschluessel-")
    schluessel = verzeichnis / "betrieb.key"
    schluessel.write_bytes(BETRIEBSKEY)
    schluessel.chmod(0o600)
    ordnung = verzeichnis / "zeichnungsordnung.json"
    ordnung.write_text(json.dumps(betriebsordnung(), sort_keys=True), encoding="utf-8")
    # Die Linie ist Pflicht (ADR-025, Nachtrag 2026-10-01): Der Betrieb liest
    # jede Abnahme gegen den Stand der Ordnung, unter dem sie gezeichnet
    # wurde. Die Test-Linie traegt die Ordnung des Betriebs als erstes Glied
    # (deterministisch, tests/freigabe_testschluessel.suitelinie_glied); die
    # Naht ``tageslauf._STANDARD_LINIE`` reicht sie jedem Zeichner des Betriebs.
    from tests.freigabe_testschluessel import suitelinie_anlegen

    linie = suitelinie_anlegen(verzeichnis / "linie")
    vorher = _tl._STANDARD_BETRIEBSZEICHNUNG
    vorher_linie = _tl._STANDARD_LINIE
    _tl._STANDARD_BETRIEBSZEICHNUNG = (schluessel, ordnung)
    _tl._STANDARD_LINIE = linie
    try:
        yield schluessel, ordnung
    finally:
        _tl._STANDARD_BETRIEBSZEICHNUNG = vorher
        _tl._STANDARD_LINIE = vorher_linie


@pytest.fixture(autouse=True, scope="session")
def _testzugangsabnahme():
    """Jede Registrierung ohne ausdrueckliche Zugangsabnahme bekommt im
    Testlauf eine: die Naht ``betrieb.uebernahme._STANDARD_ZUGANGSABNAHME``
    (tests/zugangsabnahme_testhelfer.py) legt Beleg und A-B2-Snapshot im Fall
    an, gebunden an den Eingang und den Stand, die die Registrierung ihr
    reicht (ADR-022). Produktiv ist sie None; dort wird ohne A-B2 nichts
    registriert. Geprueft wird der Snapshot danach wie jeder andere.

    SESSION-weit aus demselben Grund wie Freigabe-Testring und
    Betriebsschluessel: Modul-Fixtures registrieren, bevor eine
    funktionsweite Naht griffe. Tests, deren Gegenstand die Verweigerung
    ohne A-B2 ist, setzen die Naht per monkeypatch auf None."""
    from rechner_pipeline.betrieb import uebernahme as _ueb
    from tests.zugangsabnahme_testhelfer import schreibe_zugangsabnahme

    vorher = _ueb._STANDARD_ZUGANGSABNAHME
    _ueb._STANDARD_ZUGANGSABNAHME = schreibe_zugangsabnahme
    yield
    _ueb._STANDARD_ZUGANGSABNAHME = vorher


@pytest.fixture(autouse=True, scope="session")
def _testanfangsbestand():
    """Jeder Tageslauf nach dem Aufbaulauf verlangt die Abnahme des
    Anfangsbestands A-B3 (ADR-025). Im Testlauf legt die Naht
    ``betrieb.anfangsbestand._STANDARD_ANFANGSBESTAND``
    (tests/anfangsbestand_testhelfer.py) Beleg (echter Produzent), A-B3-Snapshot
    im Linienbereich neben der Ablage und Bindung (echtes ``binden``) an,
    sobald ein Lauf sie verlangt. Produktiv ist sie None; dort laeuft nach dem
    Aufbaulauf kein Tag ohne A-B3. Tests, deren Gegenstand die Verweigerung
    ist, setzen die Naht per monkeypatch auf None. SESSION-weit aus demselben
    Grund wie die anderen Nahte."""
    from rechner_pipeline.betrieb import anfangsbestand as _anf
    from tests.anfangsbestand_testhelfer import schreibe_anfangsbestand

    vorher = _anf._STANDARD_ANFANGSBESTAND
    _anf._STANDARD_ANFANGSBESTAND = schreibe_anfangsbestand
    yield
    _anf._STANDARD_ANFANGSBESTAND = vorher
