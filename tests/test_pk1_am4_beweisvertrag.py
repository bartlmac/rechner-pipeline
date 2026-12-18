"""P-K1-zu-G-2-Beweisvertrag mit echtem Golden-Master-Lauf.

Die Positivstrecke nutzt die eingecheckte synthetische XLSM, ihre echte
openpyxl-Vorverdichtung, den produktiven Rechenkern und beide echten Gates.
Die Negativstrecken beweisen, dass weder ein Teilbeleg bei mehreren
Generationen noch ein Beleg eines anderen A-Box- oder Systemstands fuer A-M4
genuegt.

Knoten: klv
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Optional

import pytest

import rechner_pipeline.gates.generation_golden as generation_golden
from rechner_pipeline.bestand import cli_fortschreibung
from rechner_pipeline.bestand.parquet_io import read_portfolio, write_portfolio
from rechner_pipeline.fall import registrieren
from rechner_pipeline.gates import (
    bestand_uebernehmen,
    fuehrungsprobe,
    abnahmebericht,
    aktuartest,
    aktuartest_lauf,
    bestand_validate,
    gate_entscheid,
    migrationssuite_lauf,
)
from rechner_pipeline.gates._provenienz import (
    pruefe_pk1_beleg,
    schreibe_pk1_beleg,
)
from rechner_pipeline.gates.abox_validate import main as pq3
from rechner_pipeline.gates.generation_golden import main as pk1
from rechner_pipeline.kern import Rechenkern
from rechner_pipeline.kern.model_point import KLV_DEFAULT
from rechner_pipeline.ontologie.abox import lade, speichere
from rechner_pipeline.ontologie.transformation import (
    FeldMapping,
    TransformationsSpec,
    ZIEL_PFLICHT,
)
from rechner_pipeline.quellen.vorverdichtung import verzeichnis_der_generation
from rechner_pipeline.qa.aktuarieller_test import (
    ANLASS_UEBERNAHME,
    Pruefpunkt,
    Vertragspruefung,
    pruefe_stichprobe,
)
from rechner_pipeline.qa.migrationssuite import VertragsPruefung
from rechner_pipeline.qa.stichprobe import ziehe
from tests.e2e_fixture import (
    O3_GENERATION,
    bereite_pk1_fall,
    lade_pk1_fixture,
    zellen_config,
)
from tests.zeichnung_fixture import (
    VA,
    annahme_args,
    zeichne_kernstand,
    zeichne_stand,
    zeichne_tarifwerk,
    zeichne_tboxstand,
)

from tests.kernregression_testhelfer import pruefbaum

REPO_ROOT = pruefbaum(Path(__file__).resolve().parents[1])
#: Name der uebernommenen Generation in der Config (Stammspalte tarif_generation).
TARIF_GENERATION = "TG2012"
#: Horizont des Ein-Policen-Bestandsfalls: Uebernahme 2026-01-01, ein volles
#: Bewegungsjahr bis zum Jahreswechsel (Entscheid 2026-09-07 zu T23-05).
HORIZONT_BESTANDSFALL = "2027-01-01"
def _p9_annahme(fall: Path, gate: str, begruendung: str):
    return gate_entscheid.main([
        "--fall", str(fall),
        "--gate", gate,
        "--entscheid", "angenommen",
        "--entscheider", "fachrolle",
        "--begruendung", begruendung,
        "--repo-root", str(REPO_ROOT),
        *annahme_args(fall),
    ])


def _bereite_fall(
    tmp_path: Path,
    generationen: tuple[str, ...],
    *,
    scope: str = "tarif",
    mit_kernstand: bool = True,
    mit_tboxstand: bool = True,
    mit_tarifwerk: bool = True,
) -> Path:
    """Echten TG2012-Input vorbereiten; weitere Generationen teilen die Werte.

    ``mit_kernstand=False`` laesst die A-K2-Annahme weg, ``mit_tboxstand=False``
    die A-O1-Annahme des T-Box-Uebergangs, ``mit_tarifwerk=False`` die
    A-T1-Annahme des Tarifwerks — fuer die Tests, deren Gegenstand genau sie
    ist."""
    fall = bereite_pk1_fall(tmp_path, generationen, scope=scope)
    if scope == "bestand":
        bestandsquelle = tmp_path / "synthetischer-bestand.csv"
        bestandsquelle.write_text(
            ";".join(ZIEL_PFLICHT) + "\n"
            + ";".join([
                "7000001", "2015-01-01", "35", "M", "20", "15",
                "100000", "12", "POL", "Einzel",
            ]) + "\n",
            encoding="utf-8",
        )
        registrieren(fall, bestandsquelle)
        _registriere_pruefstrecke(fall, tmp_path)
    assert pq3([
        "--fall", str(fall), "--repo-root", str(REPO_ROOT),
    ]).exit_code == 0
    assert _p9_annahme(fall, "A-Q1", "A-Box fachlich geprueft").exit_code == 0
    # Der Kernstand, auf dem der Fall rechnet (Entscheid 2026-10-01): A-M4
    # verlangt die A-K2-Annahme in jedem Scope; gezeichnet von
    # mensch/rechenkern mit eigenem Schluessel.
    # Der T-Box-Stand (A-O1, mensch/architektur) und das Tarifwerk (A-T1,
    # mensch/aktuariat, ADR-025): jeder Fall traegt sein A-O1 und A-T1 — oder
    # einen Verweis auf die Erstabnahme der Linie.
    if mit_tboxstand:
        zeichne_tboxstand(fall, REPO_ROOT)
    if mit_tarifwerk:
        zeichne_tarifwerk(fall, REPO_ROOT)
    if mit_kernstand:
        zeichne_kernstand(fall, REPO_ROOT)
    if scope == "tarif":
        # A-M1 geht A-M4 voraus (ADR-010); im Tarif-Scope ohne eigene
        # Belegrollen. Im Bestands-Scope stellt _bereite_bestandsfall
        # zuerst die aktuartest-Belege her.
        assert _p9_annahme(
            fall, "A-M1", "aktuarielle Methode geprueft"
        ).exit_code == 0
    return fall


def _o3_tg2012(fall: Path):
    return pk1([
        "--fall", str(fall),
        "--generation", "klv/tg2012",
        "--repo-root", str(REPO_ROOT),
    ])


def _b1_fehler_direkt(fall: Path, suite: dict) -> list:
    """Die P-B1-Bindung von A-M4 (``abnahmebericht._b1_fehler``) auf dem
    Beleg des Falls, ohne die Stufen davor — fuer Tests, deren Faelschung
    seit Pruefrunde G schon an der Nachrechnung des Fuehrungswerts faellt."""
    ledger = fall / "abgeleitet" / "diagnostics" / "bestand_validate.gate.json"
    return abnahmebericht._b1_fehler(
        ledger_pfad=ledger, ledger_text=ledger.read_text(encoding="utf-8"),
        fall=fall, repo_root=REPO_ROOT, suite=suite,
        erwartetes_system=gate_entscheid.systemstand(REPO_ROOT))


def _abnahmebericht(fall: Path):
    nachweise = fall / "abgeleitet" / "abnahmenachweise"
    return abnahmebericht.main([
        "--fall", str(fall),
        "--suite", str(fall / "abgeleitet" / "suite.json"),
        "--spec", str(nachweise / "transformationsspec.json"),
        "--transformation-ergebnis", str(nachweise / "transformation.json"),
        "--bestandsbericht-vor", str(nachweise / "bestand-vor.html"),
        "--bestandsbericht-nach", str(nachweise / "bestand-nach.html"),
        "--titel", "Bestands-Scope E2E",
        "--stichtag-1", "2026-01-01",
        "--stichtag-2", "2027-01-01",
        "--repo-root", str(REPO_ROOT),
    ])


#: Das eine Verkaufsjahr des Ein-Policen-Bestandsfalls: Jahresziel 1 ueber
#: ein volles Kalenderjahr ergibt genau einen Vertrag (draw-then-filter
#: verwirft nichts, weil das Fenster das ganze Jahr deckt).
EINPOLICE_VERKAUFSJAHR = 1995


def einpolicen_config(tmp_path: Path, *, uebernahme: Optional[Path] = None) -> Path:
    """Die Config des Ein-Policen-Bestandsfalls.

    Seit der Freischaltung (Schritt 6) ist der Bestandsfall ein echter
    UEBERNOMMENER Bestand: Die eine Police kommt aus der Uebernahme, die
    Config entsteht aus dem Abschnitt, den die Uebernahme aus der
    abgenommenen Spez schreibt (``generation-zellen.toml``) — Grundlagen
    und Tarifwerk, kein eigenes Neugeschaeft. Einmal geschrieben
    (``_bereite_bestandsfall``), lesen alle Aufrufer dieselbe Datei. Ohne
    Uebernahme-Verzeichnis bleibt die alte Form: die KLV-Config auf ihre
    erste Generation gekuerzt, deren Zugangsstrom genau EINEN Vertrag
    liefert (Jahresziel 1, Verkaufsfenster ein volles Kalenderjahr —
    seit ADR-020 gibt es keinen gezogenen Bestand mehr, die eine Police
    kommt als Zugang).
    """
    pfad = tmp_path / "einpolice.toml"
    if pfad.is_file():
        return pfad
    text = (REPO_ROOT / "plv" / "configs" / "bestand_klv.toml").read_text(encoding="utf-8")
    if uebernahme is not None:
        abschnitt = (uebernahme / "generation-zellen.toml").read_text(encoding="utf-8")
        config_text = zellen_config(abschnitt, name=TARIF_GENERATION, knoten=O3_GENERATION)
        # Entscheid 2026-09-07 (Review T23-05): A-M4 verlangt Plausibilitaets-
        # baender — die Uebernahme-Config traegt die Baender der KLV-Config.
        assert "[plausibilitaet]" not in config_text
        baender = text[text.index("[plausibilitaet]"):]
        pfad.write_text(config_text.rstrip("\n") + "\n\n" + baender, encoding="utf-8")
        return pfad
    erste = text.index("[[generation]]")
    zweite = text.index("[[generation]]", erste + 1)
    kopf = (text[:zweite]
            .replace("neuzugang_pro_jahr = 100", "neuzugang_pro_jahr = 1", 1)
            .replace("gueltig_von = 1994-07-01", f"gueltig_von = {EINPOLICE_VERKAUFSJAHR}-01-01", 1)
            .replace("gueltig_bis = 2000-06-30", f"gueltig_bis = {EINPOLICE_VERKAUFSJAHR}-12-31", 1))
    assert "neuzugang_pro_jahr = 1\n" in kopf and f"gueltig_von = {EINPOLICE_VERKAUFSJAHR}-01-01" in kopf
    schwanz = text[text.index("[plausibilitaet]"):]
    pfad = tmp_path / "einpolice.toml"
    pfad.write_text(kopf + schwanz, encoding="utf-8")
    return pfad


def pb1_vollprofil_argv(lauf: Path, config: Path, bis: str = "2020-01-01") -> list:
    """Das P-B1-Vollprofil eines Fortschreibungslaufs (T22-01).

    ``reduktionen.parquet`` ist eine BEDINGTE Ausgabe des Laufs (nur wenn er
    Herabsetzungen oder Teilkuendigungen gebucht hat) und gehoert dann zum
    Profil; seit die Configs der PLV beide Vorgaenge erzeugen (2026-10-01),
    traegt jeder Lauf auf ihnen sie."""
    argv = [
        "--portfolio", str(lauf / "bestand_gesamt.parquet"),
        "--historie", str(lauf / "historie.parquet"),
        "--ledger", str(lauf / "ledger.parquet"),
        "--scheiben", str(lauf / "scheiben.parquet"),
        "--config", str(config),
        "--bis", bis,
        "--manifest", str(lauf / "laufmanifest.json"),
    ]
    if (lauf / "reduktionen.parquet").is_file():
        argv += ["--reduktionen", str(lauf / "reduktionen.parquet")]
    return argv


#: Die Lieferung der Pruefstrecke des Ein-Policen-Bestandsfalls: die Abzuege
#: zu beiden Stichtagen und ein Geschaeftsvorfall-Protokoll ohne Vorfall.
ABZUG_1 = "abzug-2026-01-01.csv"
ABZUG_2 = "abzug-2027-01-01.csv"
GEVO_PROTOKOLL = "gevo-protokoll-2026.csv"
#: Der Pruefpunkt je aktuarieller Abnahme: A-M1 am Migrationsstichtag (Beginn
#: 2015-01-01, elf Jahre), A-M2 und A-M3 fuenf Jahre danach.
AT_PUNKTE = {"A-M1": (132, ANLASS_UEBERNAHME), "A-M2": (192, "verlauf"),
             "A-M3": (192, "verlauf")}
#: Die Verschiebungen der gelieferten Werte: keine und eine, die den Test rot macht.
AT_DRIFTS = (0.0, 25.0)
AT_STICHPROBE = "stichprobe-aktuartest.json"


def _at_lieferung(abnahme: str, drift: float) -> str:
    return f"erwartung-{abnahme}-{int(drift)}.json"


def _registriere_pruefstrecke(fall: Path, tmp_path: Path) -> None:
    """Die Abzuege und das Protokoll registrieren, auf denen die Suite rechnet.

    Ihre Werte sind die des Kerns fuer die eine Police auf der Spez des Falls,
    auf den Cent gerundet: dieselbe Rechnung (``qa.migrationssuite.
    pruefe_vertrag``) auf dem Modellpunkt, den der Erzeuger aus Stamm und
    Zelle bildet. Registriert wird vor A-Q1, denn jede Annahme steht auf der
    Lieferung ihres Auftrags (ADR-026); eine spaete Registrierung entwertete
    den Auftrag und mit ihm A-Q1.
    """
    from rechner_pipeline.gates.migrationssuite_lauf import _zelle, tarifregeln_des_falls
    from rechner_pipeline.models.bestand import model_point_kwargs
    from rechner_pipeline.qa.migrationssuite import pruefe_vertrag
    from rechner_pipeline.spez.validierung import lade_spez_aus_bytes, spez_pfad

    spez = lade_spez_aus_bytes(spez_pfad(fall, O3_GENERATION).read_bytes())
    regeln = tarifregeln_des_falls(fall, spez)
    stamm = {"entry_age": 35, "sex": "M", "duration": 20, "premium_duration": 15,
             "sum_insured": 100000.0, "zahlweise": 12}
    urteil = pruefe_vertrag(VertragsPruefung(
        police_id="7000001",
        model_point=model_point_kwargs(stamm, dict(_zelle(spez, {}).model_point)),
        # Beginn 2015-01-01: elf und zwoelf Jahre bis zu den Stichtagen.
        monate_stichtag_1=132, monate_stichtag_2=144,
        dk_erwartet_1=0.0, bjb_erwartet_1=0.0, dk_erwartet_2=0.0,
        scheiben_mit_gamma1=regeln.scheiben_mit_gamma1,
        stoab_je_baustein=regeln.stoab_je_baustein, tku_umfang=regeln.tku_umfang,
        dk_am_jahrestag=(regeln.dk_stichtag == "jahrestag"),
    ), red_verfahren=regeln.quell_red_verfahren)
    wert = {p["groesse"]: round(p["system"], 2) for p in urteil["pruefungen"]}
    lieferung = tmp_path / "pruefstrecke"
    lieferung.mkdir()
    # Die Lieferungen des aktuariellen Tests (gates.aktuartest_lauf): je
    # Abnahme ein Pruefpunkt, ihr Wert der des Kerns, auf den Cent gerundet,
    # und eine um 25 EUR verschobene Fassung fuer den roten Test.
    from rechner_pipeline.qa.aktuarieller_test import ANLASS_VERLAUF
    from rechner_pipeline.qa.aktuarieller_test import pruefe_vertrag as at_pruefe_vertrag
    from rechner_pipeline.qa.testprofil import vorlage

    for abnahme, (monate, anlass) in AT_PUNKTE.items():
        at_urteil = at_pruefe_vertrag(Vertragspruefung(
            police_id="7000001",
            model_point=model_point_kwargs(stamm, dict(_zelle(spez, {}).model_point)),
            historientyp="ohne_gevo",
            punkte=(Pruefpunkt(monate, {"kVx_MRV": 0.0}, anlass),),
            scheiben_mit_gamma1=regeln.scheiben_mit_gamma1,
            stoab_je_baustein=regeln.stoab_je_baustein, tku_umfang=regeln.tku_umfang,
        ), vorlage(abnahme, weite="vollbestand"), red_verfahren=regeln.quell_red_verfahren)
        [kvx] = [p["system"] for p in at_urteil["pruefungen"]]
        for drift in AT_DRIFTS:
            (lieferung / _at_lieferung(abnahme, drift)).write_text(json.dumps({
                "test": abnahme, "vertraege": [{
                    "police_id": "7000001", "historientyp": "ohne_gevo",
                    "punkte": [{"monate": monate, "anlass": anlass,
                                "erwartet": {"kVx_MRV": round(kvx + drift, 2)}}]}]},
                sort_keys=True), encoding="utf-8")
            registrieren(fall, lieferung / _at_lieferung(abnahme, drift))
    beleg = ziehe("vollbestand", ["7000001"]).als_beleg()
    (lieferung / AT_STICHPROBE).write_text(
        json.dumps({"A-M1_A-M2": beleg, "A-M3": beleg}, sort_keys=True), encoding="utf-8")
    registrieren(fall, lieferung / AT_STICHPROBE)
    assert ANLASS_VERLAUF in {a for _, a in AT_PUNKTE.values()}
    for name, text in (
            (ABZUG_1, "POLNR;DECKKAP;JBRUTTO;BEGINN\n"
                      f"7000001;{wert['dk_stichtag_1']:.2f};{wert['bjb_stichtag_1']:.2f};"
                      "2015-01-01\n"),
            (ABZUG_2, "POLNR;DECKKAP;JBRUTTO;BEGINN\n"
                      f"7000001;{wert['dk_stichtag_2']:.2f};;2015-01-01\n"),
            (GEVO_PROTOKOLL, "POLNR;GEVO;DATUM;BETRAG;PARAM\n")):
        (lieferung / name).write_text(text, encoding="utf-8")
        registrieren(fall, lieferung / name)


def _uebernimm_einpolice(fall: Path):
    """Die eine Police uebernehmen (transformierte Zeile, Uebernahme mit
    Beleg); ``(zeilen, uebernahme)``. Liegt die Uebernahme schon, bleibt sie."""
    zeilen = fall / "abgeleitet" / "transformation" / "zeilen.json"
    uebernahme = fall / "abgeleitet" / "bestand"
    if (uebernahme / "bestand.parquet").is_file():
        return zeilen, uebernahme
    zeilen.parent.mkdir(parents=True, exist_ok=True)
    zeilen.write_text(json.dumps([{
        "police_id": 7000001, "beginn": "2015-01-01", "entry_age": 35,
        "sex": "M", "duration": 20, "premium_duration": 15,
        "sum_insured": 100000.0, "zahlweise": 12,
    }]), encoding="utf-8")
    assert bestand_uebernehmen.main([
        "--fall", str(fall), "--zeilen", str(zeilen),
        "--tarif-generation", TARIF_GENERATION, "--stichtag", "2026-01-01",
        "--generation-spez", O3_GENERATION,
        "--out-dir", str(uebernahme),
    ]) == 0
    return zeilen, uebernahme


def _bereite_bestandsfall(tmp_path: Path, ohne_abnahmen=()) -> Path:
    """Echte P-Q3/P-K1/P-B1-/Suite-/Berichtsbelege fuer einen Bestandsfall."""
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="bestand")
    assert _o3_tg2012(fall).exit_code == 0

    lauf = fall / "abgeleitet" / "bestand-nach"
    # Der Bestandsfall hat exakt eine Police und die Suite prueft exakt
    # diese eine. Bis Review T22-01 war das ein EIN-ZEILEN-AUSSCHNITT eines
    # groesseren Laufs, ohne Journal und Ledger — und genau so ein
    # Teilprofil nahm A-M4 als Beleg an. Seit T22-01 ist es eine
    # Ein-Policen-WELT mit Journal, Ledger, Scheiben und Manifest. Seit der
    # Freischaltung (Schritt 6) ist diese Police UEBERNOMMEN: transformierte
    # Zeile, Uebernahme mit Beleg, Config aus der abgenommenen Spez,
    # Fortschreibung darauf — nur so kann die Fuehrungsprobe, die A-M4 im
    # Bestands-Scope verlangt, ueberhaupt etwas pruefen.
    zeilen, uebernahme = _uebernimm_einpolice(fall)
    # Seit Review T23-04 liegt jede P-B1-Rolle im Fall — auch die Config.
    config = einpolicen_config(fall / "abgeleitet", uebernahme=uebernahme)
    assert cli_fortschreibung.main([
        "--config", str(config),
        # Entscheid 2026-09-07 (Review T23-05): A-M4 verlangt ein volles
        # Bewegungsjahr — der Horizont liegt hinter dem Jahreswechsel.
        "--bis", HORIZONT_BESTANDSFALL,
        "--uebernahme", str(uebernahme),
        "--out-dir", str(lauf),
    ]) == 0
    ziel = lauf / "bestand_gesamt.parquet"
    assert len(read_portfolio(ziel)) == 1
    diagnostics = fall / "abgeleitet" / "diagnostics"
    pb1 = bestand_validate.main(pb1_vollprofil_argv(lauf, config, bis=HORIZONT_BESTANDSFALL) + [
        "--repo-root", str(REPO_ROOT),
        "--diagnostics-dir", str(diagnostics),
    ])
    assert pb1.exit_code == 0, pb1.errors

    ziel_hash = sha256(ziel.read_bytes()).hexdigest()

    # Die Suite entsteht beim Erzeuger (gates.migrationssuite_lauf) auf den
    # registrierten Abzuegen: Seit Pruefrunde T28 (Befund 01) faehrt A-M4 sie
    # mit ihrem Aufruf neu und haelt den ganzen Beleg dagegen. Eine Suite aus
    # der Bibliothek, wie dieser Test sie vorher baute, nennt keinen Aufruf
    # und ist kein Beleg mehr.
    suite_pfad = fall / "abgeleitet" / "suite.json"
    assert migrationssuite_lauf.main([
        "--fall", str(fall), "--generation", O3_GENERATION,
        "--abzug-1", ABZUG_1, "--abzug-2", ABZUG_2, "--gevo-protokoll", GEVO_PROTOKOLL,
        "--bestand", str(ziel), "--config", str(config),
        "--stichtag-1", "2026-01-01", "--stichtag-2", "2027-01-01",
        "--repo-root", str(REPO_ROOT), "--out", str(suite_pfad),
    ]) == 0, "Migrationssuite des uebernommenen Ein-Policen-Bestands"
    assert json.loads(suite_pfad.read_text(encoding="utf-8"))["suite_bestanden"] is True
    assert fuehrungsprobe.main([
        "--fall", str(fall), "--repo-root", str(REPO_ROOT),
        "--generation", O3_GENERATION,
        "--uebernahme", str(uebernahme), "--fortschreibung", str(lauf),
        "--config", str(config), "--zeilen", str(zeilen),
        "--stichtag", "2026-01-01",
    ]) == 0, "Fuehrungsprobe des uebernommenen Ein-Policen-Bestands"

    nachweise = fall / "abgeleitet" / "abnahmenachweise"
    nachweise.mkdir(parents=True, exist_ok=True)
    register = json.loads((fall / "eingang.json").read_text(encoding="utf-8"))
    transformationsquelle = next(
        quelle for quelle in register["quellen"]
        if quelle["datei"] == "synthetischer-bestand.csv"
    )
    spec = TransformationsSpec(
        quelle_datei=transformationsquelle["datei"],
        quelle_sha256=transformationsquelle["sha256"],
        akteur="test/fixture@todo10.5",
        erhoben_am="2026-08-20",
        felder=[
            FeldMapping(
                ziel=feld,
                typ="direkt",
                quellen=[feld],
                begruendung="synthetischer E2E-Nachweis",
            )
            for feld in ZIEL_PFLICHT
        ],
    )
    spec_pfad = nachweise / "transformationsspec.json"
    spec_pfad.write_text(spec.model_dump_json(), encoding="utf-8")
    (nachweise / "transformation.json").write_text(
        json.dumps({
            "schema_version": 1,
            "spec_sha256": sha256(spec_pfad.read_bytes()).hexdigest(),
            "quelle_sha256": transformationsquelle["sha256"],
            "quellspalten": list(ZIEL_PFLICHT),
            "ziel_datei": str(ziel.relative_to(fall)),
            "ziel_sha256": ziel_hash,
            "zeilen_quelle": 1,
            "zeilen_ziel": 1,
            "befunde": [],
        }),
        encoding="utf-8",
    )
    (nachweise / "bestand-vor.html").write_text(
        "<html>Bestand vor Migration</html>", encoding="utf-8")
    (nachweise / "bestand-nach.html").write_text(
        "<html>Bestand nach Migration</html>", encoding="utf-8")

    bericht = _abnahmebericht(fall)
    assert bericht.exit_code == 0
    abnahme_ledger = json.loads(
        (diagnostics / "abnahmebericht.gate.json").read_text(encoding="utf-8")
    )
    assert abnahme_ledger["status"] == "passed"
    assert set(abnahme_ledger["summary"]["bestandsbelege"]) == {
        "pb1_ledger", "migrationssuite", "fuehrungsprobe", "abnahmebericht",
    }
    assert set(abnahme_ledger["summary"]["renderer_artefakte"]) == {
        "spec",
        "transformation_ergebnis",
        "bestandsbericht_vor",
        "bestandsbericht_nach",
    }
    _aktuartest_belege(fall)
    assert _p9_annahme(
        fall, "A-M1", "aktuarieller Test auf dem Bestand geprueft"
    ).exit_code == 0
    # Im Bestands-Scope verlangt A-M4 seit 2026-08-31 alle drei
    # aktuariellen Abnahmen -- vorher kam ein Bestand mit richtigem
    # Stichtagswert und falscher Ablaufleistung durch das Controlling.
    for abnahme, text in (
        ("A-M2", "Bestandsverlauf ueber zwei Stichtage geprueft"),
        ("A-M3", "Geschaeftsvorfaelle des Pruefjahres geprueft"),
    ):
        if abnahme in ohne_abnahmen:
            continue
        _aktuartest_belege(fall, abnahme=abnahme)
        assert _p9_annahme(fall, abnahme, text).exit_code == 0
    return fall


def _am1_profil():
    """Das Profil des Stichtagstests mit den Toleranzen des Abzugsabgleichs."""
    from rechner_pipeline.qa.abzugsabgleich import ABS_TOL, REL_TOL
    from rechner_pipeline.qa.testprofil import Kriterium, Testprofil

    return Testprofil(
        kennung="A-M1", weite="vollbestand", kriterien={},
        grundtoleranz=Kriterium(abs_tol=ABS_TOL, rel_tol=REL_TOL),
    )


def _regeln_wie_der_produzent(fall: Path, beleg: dict) -> None:
    """Was ``gates.aktuartest_lauf`` jedem Beleg eines Bestandsfalls mitgibt:
    die gelesene Spez unter ``eingaben`` und ihre Regeln unter
    ``tarifregeln`` (A-M4 haelt beides, Pruefrunde G). Im Scope tarif rechnet
    die Bestandsstrecke nicht — dort bleibt der Beleg, wie er ist."""
    from rechner_pipeline import fall as fall_mod
    from rechner_pipeline.gates._common import Eingangsbindung
    from rechner_pipeline.gates.migrationssuite_lauf import tarifregeln_des_falls
    from rechner_pipeline.spez.validierung import lade_spez_aus_bytes, spez_pfad

    if fall_mod.lade_scope(fall) != "bestand":
        return
    bindung = Eingangsbindung(fall)
    regeln = tarifregeln_des_falls(fall, lade_spez_aus_bytes(
        bindung.binde(spez_pfad(fall, O3_GENERATION)).roh))
    beleg["eingaben"] = bindung.als_beleg()
    beleg["tarifregeln"] = regeln.als_beleg()


def _aktuartest_belege(
    fall: Path, *, drift: float = 0.0, erwarteter_exit: int = 0,
    abnahme: str = "A-M1",
):
    """Echte aktuartest-Belege (Engine-JSON, Bericht, Ledger).

    Die drei Abnahmen unterscheiden sich im Zeitpunkt und im Anlass, nicht
    im Weg: A-M1 prueft die Uebernahme, A-M2 den Verlauf fuenf Jahre
    danach. Der Dateiname folgt dem Gate (``aktuartest`` bzw.
    ``aktuartest-<abnahme>``).
    """
    from rechner_pipeline import fall as fall_mod
    from rechner_pipeline.qa.aktuarieller_test import ANLASS_VERLAUF
    from rechner_pipeline.qa.testprofil import vorlage

    kennung = "aktuartest" if abnahme == "A-M1" else f"aktuartest-{abnahme}"
    if fall_mod.lade_scope(fall) == "bestand":
        # Seit Pruefrunde T28 (Befund 01) rechnen Vorlage und Entscheid das
        # Ergebnis im Bestands-Scope mit seinem Aufruf nach: Es entsteht beim
        # Erzeuger, auf den registrierten Lieferungen der Pruefstrecke.
        _, uebernahme = _uebernimm_einpolice(fall)
        assert aktuartest_lauf.main([
            "--fall", str(fall), "--abnahme", abnahme, "--generation", O3_GENERATION,
            "--erwartungswerte", _at_lieferung(abnahme, drift),
            "--stichprobe", AT_STICHPROBE,
            "--bestand", str(uebernahme / "bestand.parquet"),
            "--repo-root", str(REPO_ROOT),
        ]) == 0, abnahme
        ergebnis = aktuartest.main([
            "--fall", str(fall), "--abnahme", abnahme,
            "--titel", "Aktuarieller Test E2E", "--repo-root", str(REPO_ROOT),
        ])
        assert ergebnis.exit_code == erwarteter_exit, ergebnis.errors
        return
    kern = Rechenkern(KLV_DEFAULT)
    ta = 12 * 9
    if abnahme == "A-M1":
        monate, anlass, profil = ta, ANLASS_UEBERNAHME, _am1_profil()
    else:
        monate = ta + 12 * 5
        anlass = ANLASS_VERLAUF
        profil = vorlage(abnahme, weite="vollbestand")
    test = pruefe_stichprobe(
        [Vertragspruefung(
            police_id="7000001",
            model_point=asdict(KLV_DEFAULT),
            historientyp="ohne_gevo",
            punkte=(Pruefpunkt(
                monate,
                {"kVx_MRV": round(
                    kern.verlaufszeile(monate // 12).vx_mrv + drift, 2
                )},
                anlass,
            ),), scheiben_mit_gamma1=False, stoab_je_baustein=False, tku_umfang=None,
        )],
        ziehe("vollbestand", ["7000001"]),
        profil,
        system=gate_entscheid.systemstand(REPO_ROOT), red_verfahren="prospektiv",
    )
    berichte = fall / "abgeleitet" / "berichte"
    berichte.mkdir(parents=True, exist_ok=True)
    _regeln_wie_der_produzent(fall, test)
    (berichte / f"{kennung}.json").write_text(
        json.dumps(test, sort_keys=True), encoding="utf-8"
    )
    ergebnis = aktuartest.main([
        "--fall", str(fall),
        "--abnahme", abnahme,
        "--titel", "Aktuarieller Test E2E",
        "--repo-root", str(REPO_ROOT),
    ])
    assert ergebnis.exit_code == erwarteter_exit


def test_echtes_pk1_schreibt_beleg_und_am4_nimmt_denselben_stand_an(
    tmp_path: Path,
):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))
    abox_datei = fall / "abgeleitet" / "abox" / "abox.json"
    abox_sha256 = sha256(abox_datei.read_bytes()).hexdigest()

    erster_pk1 = _o3_tg2012(fall)
    assert erster_pk1.exit_code == 0
    assert erster_pk1.summary["werte_verglichen"] == 616
    assert erster_pk1.input_hashes["abgeleitet/abox/abox.json"] == abox_sha256
    beleg_pfad = Path(erster_pk1.paths["pk1_beleg"])
    beleg, fehler = pruefe_pk1_beleg(beleg_pfad)
    assert fehler == []
    assert beleg is not None
    assert beleg["generation"] == "klv/tg2012"
    assert beleg["abox_sha256"] == abox_sha256
    assert beleg["system"] == gate_entscheid.systemstand(REPO_ROOT)

    # Derselbe Beweis ist idempotent: kein Overwrite und keine zweite Datei.
    zweiter_pk1 = _o3_tg2012(fall)
    assert zweiter_pk1.exit_code == 0
    assert Path(zweiter_pk1.paths["pk1_beleg"]) == beleg_pfad
    assert list(beleg_pfad.parent.glob("generation_golden.*.beleg.json")) == [
        beleg_pfad
    ]

    am4 = _p9_annahme(fall, "A-M4", "P-K1-Beweis vollstaendig geprueft")
    assert am4.exit_code == 0
    snapshot = json.loads(Path(am4.paths["snapshot"]).read_text(encoding="utf-8"))
    assert snapshot["pk1_belege"] == {
        "klv/tg2012": [beleg["beleg_sha256"]]
    }
    assert snapshot["fall_scope"] == "tarif"
    assert set(snapshot["pflichtbelege"]) == {
        "pq3_ledger", "aq1_snapshot", "am1_snapshot", "pk1_belege", "kernstand", "tboxstand",
        "tarifwerkstand",
    }
    assert not any("bestand" in rolle for rolle in snapshot["pflichtbelege"])


def test_tarif_scope_mit_fehlender_deklaration_blockiert_am4(tmp_path: Path):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))
    assert _o3_tg2012(fall).exit_code == 0
    manifest = json.loads((fall / "fall.json").read_text(encoding="utf-8"))
    manifest.pop("scope")
    (fall / "fall.json").write_text(json.dumps(manifest), encoding="utf-8")

    am4 = _p9_annahme(fall, "A-M4", "darf Scope nicht erraten")

    assert am4.exit_code == 20
    assert am4.errors[0]["code"] == "fall_scope"
    assert "nicht maschinenlesbar" in am4.errors[0]["message"]


def test_am4_blockiert_scope_downgrade_nach_signiertem_aq1(tmp_path: Path):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="bestand")
    assert _o3_tg2012(fall).exit_code == 0
    manifest = json.loads((fall / "fall.json").read_text(encoding="utf-8"))
    manifest["scope"]["typ"] = "tarif"
    (fall / "fall.json").write_text(json.dumps(manifest), encoding="utf-8")

    am4 = _p9_annahme(fall, "A-M4", "darf Bestands-Scope nicht herabstufen")

    assert am4.exit_code == 20
    assert "keine eindeutige, signierte A-Q1" in am4.errors[0]["message"]
    assert "Scope-" in am4.errors[0]["message"]


def test_bestands_scope_bindet_pb1_suite_und_abnahmebericht_bis_am4(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)

    am4 = _p9_annahme(fall, "A-M4", "Bestandsbeweise vollstaendig geprueft")

    assert am4.exit_code == 0
    snapshot = json.loads(Path(am4.paths["snapshot"]).read_text(encoding="utf-8"))
    assert snapshot["fall_scope"] == "bestand"
    assert set(snapshot["pflichtbelege"]) == {
        "pq3_ledger", "aq1_snapshot",
        "am1_snapshot", "am2_snapshot", "am3_snapshot",
        "pk1_belege", "kernstand", "tboxstand", "tarifwerkstand", "pb1_ledger", "migrationssuite",
        "fuehrungsprobe",
        "abnahmebericht",
    }
    assert all(snapshot["pflichtbelege"].values())


def test_der_abnahmebericht_verlangt_das_auskunftsfeld_der_suite(tmp_path: Path):
    """Block F, Nachbesserung (A-M4, GATE_VERSION 6.0.0): Die Suite eines
    Laufs, der die Auskunft zu den Herabsetzungsanteilen nicht nennen konnte
    (Feld ``red_anteile_datei`` fehlt), wird vom Bericht nicht angenommen;
    ``null`` (keine Auskunft) ist gueltig, ein Block, der nicht unter den
    Eingaben der Suite steht, nicht. Mutationsprobe: den Aufruf von
    ``_suite_auskunft_fehler`` in ``abnahmebericht.main`` entfernen -> rot."""
    fall = _bereite_bestandsfall(tmp_path)
    suite_pfad = fall / "abgeleitet" / "suite.json"
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    assert suite["red_anteile_datei"] is None
    assert _abnahmebericht(fall).exit_code == 0

    ohne = {k: v for k, v in suite.items() if k != "red_anteile_datei"}
    suite_pfad.write_text(json.dumps(ohne, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert bericht.errors[0]["code"] == "suite_scope_contract"
    assert "red_anteile_datei" in " ".join(f["message"] for f in bericht.errors)

    frei = dict(suite, red_anteile_datei={
        "name": "auskunft.csv", "sha256": "a" * 64, "bezug": {}})
    suite_pfad.write_text(json.dumps(frei, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert bericht.errors[0]["code"] == "suite_scope_contract"


def test_ohne_bestandene_fuehrungsprobe_gibt_es_keinen_gruenen_abnahmebericht(
    tmp_path: Path,
):
    """Freischaltung, Schritt 6: Die Fuehrungsprobe ist im Bestands-Scope
    Pflicht — fehlt sie, ist sie nicht bestanden oder gehoert sie zu einem
    anderen Bestand, entsteht kein gruener Beleg, und A-M4 kann nichts
    zeichnen. Vorher konnte A-M4 einen Bestand annehmen, dessen Fuehrung
    eine andere Welt rechnete als die Abnahmen."""
    fall = _bereite_bestandsfall(tmp_path)
    probe_pfad = fall / "abgeleitet" / "berichte" / "fuehrungsprobe.json"
    gut = json.loads(probe_pfad.read_text(encoding="utf-8"))
    assert gut["bestanden"] is True

    # 1. Nicht bestanden: ein Befund im Beleg.
    kaputt = dict(gut, bestanden=False,
                  befunde=[{"police_id": "7000001", "art": "stammsumme",
                            "text": "Stammsumme in der falschen Welt"}])
    probe_pfad.write_text(json.dumps(kaputt, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert bericht.errors[0]["code"] == "fuehrungsprobe_contract"
    assert "nicht bestanden" in " ".join(f["message"] for f in bericht.errors)

    # 2. Ein anderer Bestand: die Suite-Bindung fehlt unter den Eingaben.
    fremd = dict(gut, provenienz={"eingaben": {"x": "0" * 64}, "parameter": {}})
    probe_pfad.write_text(json.dumps(fremd, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert "bestand_sha256" in " ".join(f["message"] for f in bericht.errors)

    # 3. Gar keine Probe.
    probe_pfad.unlink()
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0

    # 4. Eine stehengebliebene Probe neben einer ausgetauschten Eingabe
    #    (Pilot-Review 2026-09-07): der Beleg sagt bestanden, aber die
    #    Fortschreibung, die er gelesen hat, ist nicht mehr die auf der
    #    Platte. Der Stamm bleibt gleich — die Suite-Bindung allein saehe
    #    nichts.
    probe_pfad.write_text(json.dumps(gut, sort_keys=True), encoding="utf-8")
    # Der Uebernahmebeleg ist eine Eingabe, die NUR die Probe bindet (P-B1
    # lief auf der Fortschreibung): ihn nachtraeglich zu aendern, saehe
    # ohne Nachhashen niemand.
    beleg_pfad = fall / "abgeleitet" / "bestand" / "uebernahme.json"
    original = beleg_pfad.read_bytes()
    beleg = json.loads(original.decode("utf-8"))
    beleg["anfangszustand"] = "grundvertrag"
    beleg_pfad.write_text(json.dumps(beleg, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert "veraendert" in " ".join(f["message"] for f in bericht.errors)
    beleg_pfad.write_bytes(original)
    # 5. Ein Beleg, der seine Pflichteingaben verschweigt.
    ohne = dict(gut, provenienz={
        "eingaben": {k: v for k, v in gut["provenienz"]["eingaben"].items()
                     if not k.endswith("uebernahme.json")},
        "parameter": gut["provenienz"]["parameter"]})
    probe_pfad.write_text(json.dumps(ohne, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert "Pflichteingaben" in " ".join(f["message"] for f in bericht.errors)

    # 6. Ein Beleg, der nur Flags traegt und keine Zahl (Review T25-01).
    #    Nachgemessen ging ein von Hand geschriebenes JSON mit fuenf
    #    beliebigen Dateien, passenden Hashes und genau diesen Flags durch
    #    — ohne stichtag, generation, tarifwerk, schichten oder eine
    #    einzige Zaehlung. "Bestanden: true" war der ganze Beleg.
    for feld in ("vertraege", "endbestand_geprueft"):
        leer = dict(gut)
        leer[feld] = 0
        probe_pfad.write_text(json.dumps(leer, sort_keys=True), encoding="utf-8")
        bericht = _abnahmebericht(fall)
        assert bericht.exit_code != 0, feld
        assert feld in " ".join(f["message"] for f in bericht.errors), feld
    for feld in ("stichtag", "generation", "tarifwerk", "schichten",
                 "buchungen_geprueft", "mit_anfangszustand"):
        ohne_feld = {k: v for k, v in gut.items() if k != feld}
        probe_pfad.write_text(json.dumps(ohne_feld, sort_keys=True), encoding="utf-8")
        bericht = _abnahmebericht(fall)
        assert bericht.exit_code != 0, feld
        assert feld in " ".join(f["message"] for f in bericht.errors), feld

    # 7. Der richtige Hash unter der falschen Rolle (Review T25-01):
    #    bestand_sha256 an die ledger.parquet der Fortschreibung gebunden.
    #    Die Pruefung fragte "steht der Hash irgendwo unter den Eingaben"
    #    und war damit rollenblind.
    ueber = gut["provenienz"]["parameter"]["uebernahme"]
    vertauscht = dict(gut, provenienz={
        "parameter": gut["provenienz"]["parameter"],
        "eingaben": {**gut["provenienz"]["eingaben"],
                     f"{ueber}/bestand.parquet": "a" * 64}})
    probe_pfad.write_text(json.dumps(vertauscht, sort_keys=True), encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    assert "bestand_sha256" in " ".join(f["message"] for f in bericht.errors)

    # Und mit dem echten Beleg wieder gruen — bis A-M4.
    probe_pfad.write_text(json.dumps(gut, sort_keys=True), encoding="utf-8")
    assert _abnahmebericht(fall).exit_code == 0
    am4 = _p9_annahme(fall, "A-M4", "mit Fuehrungsprobe")
    assert am4.exit_code == 0
    snapshot = json.loads(Path(am4.paths["snapshot"]).read_text(encoding="utf-8"))
    assert snapshot["pflichtbelege"]["fuehrungsprobe"] == [
        sha256(probe_pfad.read_bytes()).hexdigest()]


def test_abnahmebericht_blockiert_falschen_quellhash_trotz_konsistenter_kopie(
    tmp_path: Path,
):
    """Spec und Ergebnis duerfen dieselbe falsche Quellenbehauptung tragen."""
    fall = _bereite_bestandsfall(tmp_path)
    nachweise = fall / "abgeleitet" / "abnahmenachweise"
    spec_pfad = nachweise / "transformationsspec.json"
    ergebnis_pfad = nachweise / "transformation.json"
    spec = json.loads(spec_pfad.read_text(encoding="utf-8"))
    spec["quelle_sha256"] = "0" * 64
    spec_pfad.write_text(json.dumps(spec, sort_keys=True), encoding="utf-8")
    ergebnis = json.loads(ergebnis_pfad.read_text(encoding="utf-8"))
    ergebnis["spec_sha256"] = sha256(spec_pfad.read_bytes()).hexdigest()
    ergebnis["quelle_sha256"] = "0" * 64
    ergebnis_pfad.write_text(json.dumps(ergebnis, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    assert (bericht.exit_code, bericht.status) == (20, "failed")
    assert bericht.errors[0]["code"] == "transformation_contract"
    meldung = " ".join(fehler["message"] for fehler in bericht.errors)
    assert "tatsaechlich transformierten registrierten Datei" in meldung


def test_abnahmebericht_prueft_quellspalten_am_registrierten_csv_header_nach(
    tmp_path: Path,
):
    """Auch eine vollstaendig neu gehashte Spaltenbehauptung bleibt rot."""
    fall = _bereite_bestandsfall(tmp_path)
    quelle = fall / "eingang" / "synthetischer-bestand.csv"
    quelle.chmod(0o600)
    quelle.write_text(
        ";".join(ZIEL_PFLICHT[:-1]) + "\n"
        + ";".join([
            "7000001", "2015-01-01", "35", "M", "20", "15",
            "100000", "12", "POL",
        ]) + "\n",
        encoding="utf-8",
    )
    quelle.chmod(0o444)
    quelle_sha256 = sha256(quelle.read_bytes()).hexdigest()
    register_pfad = fall / "eingang.json"
    register = json.loads(register_pfad.read_text(encoding="utf-8"))
    eintrag = next(
        wert for wert in register["quellen"] if wert["datei"] == quelle.name
    )
    eintrag["sha256"] = quelle_sha256
    eintrag["bytes"] = quelle.stat().st_size
    register_pfad.write_text(json.dumps(register, sort_keys=True), encoding="utf-8")

    nachweise = fall / "abgeleitet" / "abnahmenachweise"
    spec_pfad = nachweise / "transformationsspec.json"
    ergebnis_pfad = nachweise / "transformation.json"
    spec = json.loads(spec_pfad.read_text(encoding="utf-8"))
    spec["quelle_sha256"] = quelle_sha256
    spec_pfad.write_text(json.dumps(spec, sort_keys=True), encoding="utf-8")
    ergebnis = json.loads(ergebnis_pfad.read_text(encoding="utf-8"))
    ergebnis["spec_sha256"] = sha256(spec_pfad.read_bytes()).hexdigest()
    ergebnis["quelle_sha256"] = quelle_sha256
    # Angreifer behaelt die alte, angeblich transformierte Spaltenliste bei.
    assert ergebnis["quellspalten"] == list(ZIEL_PFLICHT)
    ergebnis_pfad.write_text(json.dumps(ergebnis, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    assert (bericht.exit_code, bericht.status) == (20, "failed")
    assert bericht.errors[0]["code"] == "transformation_contract"
    meldung = " ".join(fehler["message"] for fehler in bericht.errors)
    assert "physischen Header" in meldung
    assert "tarifart" in meldung


def test_am4_prueft_neu_gehashte_transformationsquelle_gegen_das_register(
    tmp_path: Path,
):
    """Ein in sich konsistenter falscher Quellhash darf A-M4 nicht passieren."""
    fall = _bereite_bestandsfall(tmp_path)
    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    renderer = ledger["summary"]["renderer_artefakte"]
    spec_pfad = fall / renderer["spec"]["pfad"]
    ergebnis_pfad = fall / renderer["transformation_ergebnis"]["pfad"]

    register = json.loads((fall / "eingang.json").read_text(encoding="utf-8"))
    falscher_aber_formaler_hash = next(
        quelle["sha256"] for quelle in register["quellen"]
        if quelle["datei"] == lade_pk1_fixture().quelle.name
    )
    spec_roh = json.loads(spec_pfad.read_text(encoding="utf-8"))
    spec_roh["quelle_sha256"] = falscher_aber_formaler_hash
    spec_pfad.write_text(json.dumps(spec_roh, sort_keys=True), encoding="utf-8")
    ergebnis = json.loads(ergebnis_pfad.read_text(encoding="utf-8"))
    ergebnis["spec_sha256"] = sha256(spec_pfad.read_bytes()).hexdigest()
    ergebnis["quelle_sha256"] = falscher_aber_formaler_hash
    ergebnis_pfad.write_text(json.dumps(ergebnis, sort_keys=True), encoding="utf-8")

    for rolle, pfad in (
        ("spec", spec_pfad),
        ("transformation_ergebnis", ergebnis_pfad),
    ):
        eintrag = renderer[rolle]
        neuer_hash = sha256(pfad.read_bytes()).hexdigest()
        eintrag["sha256"] = neuer_hash
        ledger["input_hashes"][eintrag["pfad"]] = neuer_hash

    erzeugung = ledger["summary"]["bericht_erzeugung"]
    erzeugung["spec"] = spec_roh
    erzeugung["transformation_ergebnis"] = ergebnis
    suite_eintrag = ledger["summary"]["bestandsbelege"]["migrationssuite"]
    suite = json.loads((fall / suite_eintrag["pfad"]).read_text(encoding="utf-8"))
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    bericht_pfad = fall / bericht_eintrag["pfad"]
    bericht_pfad.write_text(abnahmebericht.baue_bericht(
        titel=erzeugung["titel"],
        stichtag_1=erzeugung["stichtag_1"],
        stichtag_2=erzeugung["stichtag_2"],
        suite=suite,
        spec=TransformationsSpec.model_validate(spec_roh),
        transformation_ergebnis=ergebnis,
        bestandsbericht_vor=erzeugung["bestandsbericht_vor"],
        bestandsbericht_nach=erzeugung["bestandsbericht_nach"],
    ), encoding="utf-8")
    bericht_hash = sha256(bericht_pfad.read_bytes()).hexdigest()
    bericht_eintrag["sha256"] = bericht_hash
    ledger["summary"]["output_hashes"] = {
        bericht_eintrag["pfad"]: bericht_hash,
    }
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall,
        "A-M4",
        "darf konsistent neu gehashte falsche Transformationsquelle nicht annehmen",
    )

    assert am4.exit_code == 20
    assert "tatsaechlich transformierten registrierten Datei" in (
        am4.errors[0]["message"]
    )


def test_abnahmebericht_bindet_behauptete_zielzeilen_an_pb1_und_suite(
    tmp_path: Path,
):
    """Gleiche 2->2-Zaehler duerfen keinen physischen Einzeiler belegen."""
    fall = _bereite_bestandsfall(tmp_path)
    quelle = fall / "eingang" / "synthetischer-bestand.csv"
    zweite_zeile = ";".join([
        "P-SCOPE-2", "2016-01-01", "36", "F", "20", "15",
        "90000", "12", "POL", "Einzel",
    ])
    quelle.chmod(0o600)
    quelle.write_text(
        quelle.read_text(encoding="utf-8") + zweite_zeile + "\n",
        encoding="utf-8",
    )
    quelle.chmod(0o444)
    quelle_sha256 = sha256(quelle.read_bytes()).hexdigest()
    register_pfad = fall / "eingang.json"
    register = json.loads(register_pfad.read_text(encoding="utf-8"))
    eintrag = next(
        wert for wert in register["quellen"] if wert["datei"] == quelle.name
    )
    eintrag.update(sha256=quelle_sha256, bytes=quelle.stat().st_size)
    register_pfad.write_text(json.dumps(register, sort_keys=True), encoding="utf-8")

    nachweise = fall / "abgeleitet" / "abnahmenachweise"
    spec_pfad = nachweise / "transformationsspec.json"
    ergebnis_pfad = nachweise / "transformation.json"
    spec = json.loads(spec_pfad.read_text(encoding="utf-8"))
    spec["quelle_sha256"] = quelle_sha256
    spec_pfad.write_text(json.dumps(spec, sort_keys=True), encoding="utf-8")
    ergebnis = json.loads(ergebnis_pfad.read_text(encoding="utf-8"))
    ergebnis.update(
        spec_sha256=sha256(spec_pfad.read_bytes()).hexdigest(),
        quelle_sha256=quelle_sha256,
        zeilen_quelle=2,
        zeilen_ziel=2,
    )
    ergebnis_pfad.write_text(json.dumps(ergebnis, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    assert (bericht.exit_code, bericht.status) == (20, "failed")
    assert bericht.errors[0]["code"] == "transformation_contract"
    assert "P-B1 und Migrationssuite geprueften Bestandszeilenzahl" in (
        bericht.errors[0]["message"]
    )


def test_bestands_scope_blockiert_jedes_nachtraeglich_geaenderte_pflichtartefakt(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    ledger = json.loads(
        (fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json")
        .read_text(encoding="utf-8")
    )

    for rolle, eintrag in ledger["summary"]["bestandsbelege"].items():
        artefakt = fall / eintrag["pfad"]
        original = artefakt.read_bytes()
        artefakt.write_bytes(original + b"\n")
        try:
            am4 = _p9_annahme(
                fall, "A-M4", f"darf geaenderten Beleg {rolle} nicht annehmen"
            )
        finally:
            artefakt.write_bytes(original)

        assert am4.exit_code == 20, rolle
        assert am4.errors[0]["code"] == "vorbedingung", rolle
        assert rolle in am4.errors[0]["message"], rolle
        assert "SHA-256" in am4.errors[0]["message"], rolle


@pytest.mark.parametrize(
    "rolle", ["pb1_ledger", "migrationssuite", "abnahmebericht"]
)
def test_bestands_scope_blockiert_jeden_fehlenden_pflichtbeleg(
    tmp_path: Path,
    rolle: str,
):
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    ledger_pfad = diagnostics / "abnahmebericht.gate.json"
    ledger = json.loads(
        ledger_pfad.read_text(encoding="utf-8")
    )
    if rolle == "abnahmebericht":
        ledger_pfad.unlink()
    else:
        (fall / ledger["summary"]["bestandsbelege"][rolle]["pfad"]).unlink()

    am4 = _p9_annahme(
        fall, "A-M4", f"darf fehlenden Bestandsbeleg {rolle} nicht annehmen"
    )

    assert am4.exit_code == 20
    assert am4.errors[0]["code"] == "vorbedingung"
    assert rolle in am4.errors[0]["message"]
    assert "fehlt" in am4.errors[0]["message"]


@pytest.mark.parametrize("aenderung", ["geaendert", "geloescht"])
def test_am4_blockiert_veraltete_belege_nach_portfolio_drift(
    tmp_path: Path,
    aenderung: str,
):
    fall = _bereite_bestandsfall(tmp_path)
    pb1_ledger = json.loads(
        (fall / "abgeleitet" / "diagnostics" / "bestand_validate.gate.json")
        .read_text(encoding="utf-8")
    )
    portfolio = Path(pb1_ledger["summary"]["portfolio_input"])
    if not portfolio.is_absolute():
        portfolio = REPO_ROOT / portfolio
    if aenderung == "geaendert":
        portfolio.write_bytes(portfolio.read_bytes() + b"drift")
    else:
        portfolio.unlink()

    am4 = _p9_annahme(fall, "A-M4", "darf alten P-B1-Stand nicht annehmen")

    assert am4.exit_code == 20
    assert "P-B1-Eingangsartefakt" in am4.errors[0]["message"]


def test_am4_loest_repo_relatives_portfolio_nicht_ueber_schattenkopie_auf():
    with tempfile.TemporaryDirectory(prefix=".todo-10-3-", dir=REPO_ROOT) as tmp:
        fall = _bereite_bestandsfall(Path(tmp))
        pb1 = json.loads(
            (fall / "abgeleitet" / "diagnostics" / "bestand_validate.gate.json")
            .read_text(encoding="utf-8")
        )
        portfolio_schluessel = pb1["summary"]["portfolio_input"]
        assert not Path(portfolio_schluessel).is_absolute()
        portfolio = REPO_ROOT / portfolio_schluessel
        schattenkopie = fall / portfolio_schluessel
        schattenkopie.parent.mkdir(parents=True, exist_ok=True)
        schattenkopie.write_bytes(portfolio.read_bytes())
        portfolio.write_bytes(b"manipulierter echter Repo-Pfad")

        am4 = _p9_annahme(
            fall,
            "A-M4",
            "darf eine Schattenkopie am falschen Aufloesungspfad nicht nutzen",
        )

        assert am4.exit_code == 20
        assert "P-B1-Eingangsartefakt" in am4.errors[0]["message"]


def test_am4_validiert_neu_gehashte_unvollstaendige_suite_semantisch(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    ledger_pfad = diagnostics / "abnahmebericht.gate.json"
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    suite_eintrag = ledger["summary"]["bestandsbelege"]["migrationssuite"]
    suite_pfad = fall / suite_eintrag["pfad"]
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    suite["vollstaendig_geprueft"] = False
    suite["pruefluecken"] = ["manipulierte Pruefluecke"]
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")
    neuer_hash = sha256(suite_pfad.read_bytes()).hexdigest()
    suite_eintrag["sha256"] = neuer_hash
    ledger["input_hashes"][suite_eintrag["pfad"]] = neuer_hash
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf neu gehashte unvollstaendige Suite nicht annehmen"
    )

    assert am4.exit_code == 20
    assert "vollstaendig gepruefte Migrationssuite" in am4.errors[0]["message"]


def test_am4_fuehrt_pb1_auf_konsistent_neu_behauptetem_portfolio_erneut_aus(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    pb1_pfad = diagnostics / "bestand_validate.gate.json"
    pb1 = json.loads(pb1_pfad.read_text(encoding="utf-8"))
    portfolio_schluessel = pb1["summary"]["portfolio_input"]
    portfolio = Path(portfolio_schluessel)
    if not portfolio.is_absolute():
        portfolio = REPO_ROOT / portfolio
    portfolio.write_bytes(b"kein Parquet und kein gueltiger P-B1-Bestand")
    portfolio_hash = sha256(portfolio.read_bytes()).hexdigest()
    pb1["input_hashes"][portfolio_schluessel] = portfolio_hash
    pb1["summary"]["portfolio_sha256"] = portfolio_hash
    pb1_pfad.write_text(json.dumps(pb1, sort_keys=True), encoding="utf-8")

    suite_pfad = fall / "abgeleitet" / "suite.json"
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    suite["bestand_sha256"] = portfolio_hash
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")

    abnahme_pfad = diagnostics / "abnahmebericht.gate.json"
    abnahme = json.loads(abnahme_pfad.read_text(encoding="utf-8"))
    for rolle, pfad in (("pb1_ledger", pb1_pfad), ("migrationssuite", suite_pfad)):
        eintrag = abnahme["summary"]["bestandsbelege"][rolle]
        neuer_hash = sha256(pfad.read_bytes()).hexdigest()
        eintrag["sha256"] = neuer_hash
        abnahme["input_hashes"][eintrag["pfad"]] = neuer_hash
    abnahme_pfad.write_text(json.dumps(abnahme, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf einen neu behaupteten roten P-B1-Bestand nicht annehmen"
    )

    assert am4.exit_code == 20
    assert "nicht als Bestand lesbar" in am4.errors[0]["message"]


def test_am4_reproduziert_konsistent_neu_gehashten_abnahmebericht(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    ledger_pfad = diagnostics / "abnahmebericht.gate.json"
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    bericht_pfad = fall / bericht_eintrag["pfad"]
    bericht_pfad.write_text(
        "<html><body>ABNAHME ROT / frei erfunden</body></html>\n",
        encoding="utf-8",
    )
    neuer_hash = sha256(bericht_pfad.read_bytes()).hexdigest()
    bericht_eintrag["sha256"] = neuer_hash
    ledger["summary"]["output_hashes"][bericht_eintrag["pfad"]] = neuer_hash
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf einen frei erfundenen Bericht nicht annehmen"
    )

    assert am4.exit_code == 20
    assert "deterministischen Erzeugung" in am4.errors[0]["message"]


def test_am4_blockiert_umkodierte_zeilenenden_im_abnahmebericht(
    tmp_path: Path,
):
    """Bytegenau heisst bytegenau — auch bei blosser Umkodierung.

    Der Vergleich las den Bericht frueher als Text ein; Pythons
    Universal-Newlines uebersetzten CRLF still nach LF, sodass eine
    umkodierte Fassung samt nachgezogenem Hash als "bytegenau
    reproduziert" durchging. Der Inhalt bleibt dabei sichtbar gleich —
    genau deshalb faellt es ohne Test niemandem auf.
    """
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    ledger_pfad = diagnostics / "abnahmebericht.gate.json"
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    bericht_pfad = fall / bericht_eintrag["pfad"]

    original = bericht_pfad.read_bytes()
    umkodiert = original.replace(b"\n", b"\r\n")
    assert umkodiert != original, "Vorbedingung: der Bericht hat Zeilenumbrueche"
    bericht_pfad.write_bytes(umkodiert)
    neuer_hash = sha256(umkodiert).hexdigest()
    bericht_eintrag["sha256"] = neuer_hash
    ledger["summary"]["output_hashes"][bericht_eintrag["pfad"]] = neuer_hash
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf eine umkodierte Berichtsfassung nicht annehmen"
    )

    assert am4.exit_code == 20
    assert "deterministischen Erzeugung" in am4.errors[0]["message"]


def test_am4_blockiert_neu_gehashten_bericht_mit_zeilenverlust(
    tmp_path: Path,
):
    """Ein roter Renderer-Vertrag darf nicht unter altem Grün passieren."""
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    ledger_pfad = diagnostics / "abnahmebericht.gate.json"
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    suite_eintrag = ledger["summary"]["bestandsbelege"]["migrationssuite"]
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    suite = json.loads(
        (fall / suite_eintrag["pfad"]).read_text(encoding="utf-8"))
    bericht_pfad = fall / bericht_eintrag["pfad"]
    erzeugung = ledger["summary"]["bericht_erzeugung"]
    erzeugung["transformation_ergebnis"]["zeilen_ziel"] = 0
    bericht_pfad.write_text(abnahmebericht.baue_bericht(
        titel=erzeugung["titel"],
        stichtag_1=erzeugung["stichtag_1"],
        stichtag_2=erzeugung["stichtag_2"],
        suite=suite,
        spec=TransformationsSpec.model_validate(erzeugung["spec"]),
        transformation_ergebnis=erzeugung["transformation_ergebnis"],
        bestandsbericht_vor=erzeugung["bestandsbericht_vor"],
        bestandsbericht_nach=erzeugung["bestandsbericht_nach"],
    ), encoding="utf-8")
    neuer_hash = sha256(bericht_pfad.read_bytes()).hexdigest()
    bericht_eintrag["sha256"] = neuer_hash
    ledger["summary"]["output_hashes"][bericht_eintrag["pfad"]] = neuer_hash
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf Zeilenverlust nicht aus alter Summary begruenen"
    )

    assert am4.exit_code == 20
    assert "gebundenen Transformationsergebnis" in am4.errors[0]["message"]


def test_am4_blockiert_entfernte_renderer_rolle_samt_pflichtartefakt(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    spec_eintrag = ledger["summary"]["renderer_artefakte"].pop("spec")
    ledger["input_hashes"].pop(spec_eintrag["pfad"])
    (fall / spec_eintrag["pfad"]).unlink()
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf fehlendes Berichtsartefakt nicht uebergehen"
    )

    assert am4.exit_code == 20
    assert "exakt die Renderer-Artefakte" in am4.errors[0]["message"]


def test_am4_blockiert_neu_gehashtes_rotes_transformationsartefakt_bei_gruener_kopie(
    tmp_path: Path,
):
    """Dateiinhalt statt der frei editierbaren Renderer-Kopie entscheidet."""
    fall = _bereite_bestandsfall(tmp_path)
    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    eintrag = ledger["summary"]["renderer_artefakte"][
        "transformation_ergebnis"
    ]
    transformation_pfad = fall / eintrag["pfad"]
    transformation = json.loads(
        transformation_pfad.read_text(encoding="utf-8")
    )
    transformation["zeilen_ziel"] = 0
    transformation_pfad.write_text(
        json.dumps(transformation, sort_keys=True), encoding="utf-8"
    )
    neuer_hash = sha256(transformation_pfad.read_bytes()).hexdigest()
    eintrag["sha256"] = neuer_hash
    ledger["input_hashes"][eintrag["pfad"]] = neuer_hash
    # bericht_erzeugung und der bereits gruene HTML-Bericht bleiben unveraendert.
    assert ledger["summary"]["bericht_erzeugung"][
        "transformation_ergebnis"
    ]["zeilen_ziel"] == 1
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall,
        "A-M4",
        "darf rotes Transformationsartefakt nicht aus gruener Kopie begruenen",
    )

    assert am4.exit_code == 20
    meldung = am4.errors[0]["message"]
    assert "gebundenen Transformationsergebnis" in meldung
    assert "Zeilenverlust blockiert" in meldung


def test_am4_blockiert_pfadalias_auf_vorbericht_als_fehlenden_nachbericht(
    tmp_path: Path,
):
    """Zwei Rollen duerfen nicht per ``./`` dieselben Bytes vortaeuschen."""
    fall = _bereite_bestandsfall(tmp_path)
    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    renderer = ledger["summary"]["renderer_artefakte"]
    vor_eintrag = renderer["bestandsbericht_vor"]
    nach_eintrag = renderer["bestandsbericht_nach"]
    (fall / nach_eintrag["pfad"]).unlink()

    vor_pfad = Path(vor_eintrag["pfad"])
    alias = f"{vor_pfad.parent.as_posix()}/./{vor_pfad.name}"
    ledger["input_hashes"].pop(nach_eintrag["pfad"])
    nach_eintrag.update(pfad=alias, sha256=vor_eintrag["sha256"])
    ledger["input_hashes"][alias] = vor_eintrag["sha256"]

    erzeugung = ledger["summary"]["bericht_erzeugung"]
    erzeugung["bestandsbericht_nach"] = alias
    suite_eintrag = ledger["summary"]["bestandsbelege"]["migrationssuite"]
    suite = json.loads(
        (fall / suite_eintrag["pfad"]).read_text(encoding="utf-8")
    )
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    bericht_pfad = fall / bericht_eintrag["pfad"]
    bericht_pfad.write_text(
        abnahmebericht.baue_bericht(
            titel=erzeugung["titel"],
            stichtag_1=erzeugung["stichtag_1"],
            stichtag_2=erzeugung["stichtag_2"],
            suite=suite,
            spec=TransformationsSpec.model_validate(erzeugung["spec"]),
            transformation_ergebnis=erzeugung["transformation_ergebnis"],
            bestandsbericht_vor=erzeugung["bestandsbericht_vor"],
            bestandsbericht_nach=erzeugung["bestandsbericht_nach"],
        ),
        encoding="utf-8",
    )
    neuer_hash = sha256(bericht_pfad.read_bytes()).hexdigest()
    bericht_eintrag["sha256"] = neuer_hash
    ledger["summary"]["output_hashes"] = {
        bericht_eintrag["pfad"]: neuer_hash
    }
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall,
        "A-M4",
        "darf fehlenden Nachbericht nicht durch Pfadalias ersetzen",
    )

    assert am4.exit_code == 20
    assert "kein kanonischer Fallpfad" in am4.errors[0]["message"]


def test_am4_blockiert_hardlink_zwischen_vor_und_nachbericht(
    tmp_path: Path,
):
    """Zwei Pfade auf dasselbe Dateiobjekt sind keine zwei Pflichtbelege."""
    fall = _bereite_bestandsfall(tmp_path)
    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    renderer = ledger["summary"]["renderer_artefakte"]
    vor_eintrag = renderer["bestandsbericht_vor"]
    nach_eintrag = renderer["bestandsbericht_nach"]
    vor_pfad = fall / vor_eintrag["pfad"]
    nach_pfad = fall / nach_eintrag["pfad"]
    nach_pfad.unlink()
    nach_pfad.hardlink_to(vor_pfad)
    nach_eintrag["sha256"] = vor_eintrag["sha256"]
    ledger["input_hashes"][nach_eintrag["pfad"]] = vor_eintrag["sha256"]
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall,
        "A-M4",
        "darf einen Hardlink nicht als zweiten Bestandsbericht annehmen",
    )

    assert am4.exit_code == 20
    assert "physisch verschiedene Dateien" in am4.errors[0]["message"]


def test_am4_blockiert_bestandsberichtrolle_auf_abnahmebericht_output(
    tmp_path: Path,
):
    """Der HTML-Output darf keine fehlende Vor-/Nachrolle ersetzen."""
    fall = _bereite_bestandsfall(tmp_path)
    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "abnahmebericht.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    renderer = ledger["summary"]["renderer_artefakte"]
    nach_eintrag = renderer["bestandsbericht_nach"]
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    ledger["input_hashes"].pop(nach_eintrag["pfad"])
    renderer["bestandsbericht_nach"] = dict(bericht_eintrag)

    erzeugung = ledger["summary"]["bericht_erzeugung"]
    erzeugung["bestandsbericht_nach"] = bericht_eintrag["pfad"]
    suite_eintrag = ledger["summary"]["bestandsbelege"]["migrationssuite"]
    suite = json.loads(
        (fall / suite_eintrag["pfad"]).read_text(encoding="utf-8")
    )
    bericht_pfad = fall / bericht_eintrag["pfad"]
    bericht_pfad.write_text(
        abnahmebericht.baue_bericht(
            titel=erzeugung["titel"],
            stichtag_1=erzeugung["stichtag_1"],
            stichtag_2=erzeugung["stichtag_2"],
            suite=suite,
            spec=TransformationsSpec.model_validate(erzeugung["spec"]),
            transformation_ergebnis=erzeugung["transformation_ergebnis"],
            bestandsbericht_vor=erzeugung["bestandsbericht_vor"],
            bestandsbericht_nach=erzeugung["bestandsbericht_nach"],
        ),
        encoding="utf-8",
    )
    neuer_hash = sha256(bericht_pfad.read_bytes()).hexdigest()
    bericht_eintrag["sha256"] = neuer_hash
    renderer["bestandsbericht_nach"]["sha256"] = neuer_hash
    ledger["input_hashes"][bericht_eintrag["pfad"]] = neuer_hash
    ledger["summary"]["output_hashes"] = {
        bericht_eintrag["pfad"]: neuer_hash
    }
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall,
        "A-M4",
        "darf den Output nicht als fehlenden Nachbericht annehmen",
    )

    assert am4.status == "failed"
    assert am4.exit_code != 0
    assert "Eingabe- und Outputrollen" in am4.errors[0]["message"]


def test_am4_blockiert_neu_gehashte_rote_suite_trotz_alter_gruener_summary(
    tmp_path: Path,
):
    """A-M4 muss das Suiteurteil selbst statt aus dem Ledger lesen."""
    fall = _bereite_bestandsfall(tmp_path)
    diagnostics = fall / "abgeleitet" / "diagnostics"
    ledger_pfad = diagnostics / "abnahmebericht.gate.json"
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    suite_eintrag = ledger["summary"]["bestandsbelege"]["migrationssuite"]
    bericht_eintrag = ledger["summary"]["bestandsbelege"]["abnahmebericht"]
    suite_pfad = fall / suite_eintrag["pfad"]
    bericht_pfad = fall / bericht_eintrag["pfad"]

    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    urteil = suite["vertraege"][0]
    pruefung = urteil["pruefungen"][0]
    pruefung["erwartet"] += 500.0
    pruefung["residuum"] = pruefung["system"] - pruefung["erwartet"]
    pruefung["ok"] = False
    urteil["bestanden"] = False
    suite["bestanden"], suite["fehlgeschlagen"] = 0, 1
    suite["suite_bestanden"] = False
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")

    erzeugung = ledger["summary"]["bericht_erzeugung"]
    assert erzeugung["spec"] is not None
    bericht_pfad.write_text(abnahmebericht.baue_bericht(
        titel=erzeugung["titel"],
        stichtag_1=erzeugung["stichtag_1"],
        stichtag_2=erzeugung["stichtag_2"],
        suite=suite,
        spec=TransformationsSpec.model_validate(erzeugung["spec"]),
        transformation_ergebnis=erzeugung["transformation_ergebnis"],
        bestandsbericht_vor=erzeugung["bestandsbericht_vor"],
        bestandsbericht_nach=erzeugung["bestandsbericht_nach"],
    ), encoding="utf-8")

    for rolle, pfad in (
        ("migrationssuite", suite_pfad),
        ("abnahmebericht", bericht_pfad),
    ):
        eintrag = ledger["summary"]["bestandsbelege"][rolle]
        neuer_hash = sha256(pfad.read_bytes()).hexdigest()
        eintrag["sha256"] = neuer_hash
        if rolle == "migrationssuite":
            ledger["input_hashes"][eintrag["pfad"]] = neuer_hash
        else:
            ledger["summary"]["output_hashes"][eintrag["pfad"]] = neuer_hash
    ledger_pfad.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")

    am4 = _p9_annahme(
        fall, "A-M4", "darf rote Suite nicht aus alter Summary begruenen"
    )

    assert am4.exit_code == 20
    assert "suite_bestanden" in am4.errors[0]["message"]
    assert "Migrationssuite ist nicht bestanden" in am4.errors[0]["message"]


def test_abnahmebericht_blockiert_unvollstaendige_suite_vor_gruenem_beleg(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    suite_pfad = fall / "abgeleitet" / "suite.json"
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    urteil = suite["vertraege"][0]
    urteil["pruefungen"] = [
        pruefung for pruefung in urteil["pruefungen"]
        if pruefung["groesse"] != "bjb_stichtag_1"
    ]
    urteil["nicht_geprueft"] = ["bjb_stichtag_1"]
    suite["vollstaendig_geprueft"] = False
    suite["pruefluecken"] = [
        "bjb_stichtag_1: bei 1 von 1 Verträgen NICHT geprüft "
        "(kein gelieferter Erwartungswert oder abgebrochene Prüfung)."
    ]
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    assert bericht.exit_code == 20
    assert bericht.errors[0]["code"] == "suite_scope_contract"
    assert "vollstaendig gepruefte Migrationssuite" in bericht.errors[0]["message"]


def test_abnahmebericht_verwechselt_portfolio_rolle_nicht_mit_pb1_nebeneingang(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    pb1_pfad = fall / "abgeleitet" / "diagnostics" / "bestand_validate.gate.json"
    pb1 = json.loads(pb1_pfad.read_text(encoding="utf-8"))
    config_pfad = REPO_ROOT / "plv" / "configs" / "bestand_klv.toml"
    config_hash = sha256(config_pfad.read_bytes()).hexdigest()
    pb1["input_hashes"]["plv/configs/bestand_klv.toml"] = config_hash
    pb1_pfad.write_text(json.dumps(pb1, sort_keys=True), encoding="utf-8")
    suite_pfad = fall / "abgeleitet" / "suite.json"
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    suite["bestand_sha256"] = config_hash
    # Der Fuehrungswert-Kopf bindet denselben Bestand (abnahmebericht 8.0.0);
    # stimmig mitgezogen, damit die Pruefung bis zur P-B1-Bindung kommt.
    suite["fuehrungswert"]["bestand_sha256"] = suite["bestand_sha256"]
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    # Seit Pruefrunde G (G03) rechnet A-M4 den Fuehrungswert auf den
    # gebundenen Bytes nach — die umgehaengte Bestandsbindung faellt dort
    # zuerst. Die P-B1-Bindung bleibt eigens geprueft, an derselben Engine.
    assert bericht.exit_code == 20
    assert bericht.errors[0]["code"] == "suite_scope_contract"
    assert "nachgerechnet" in bericht.errors[0]["message"]
    assert any("verschiedene Bestaende" in f for f in _b1_fehler_direkt(fall, suite))


def test_abnahmebericht_blockiert_veralteten_suite_systemstand(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    suite_pfad = fall / "abgeleitet" / "suite.json"
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    suite["system"]["commit"] = "0" * 40
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    assert bericht.exit_code == 20
    assert bericht.errors[0]["code"] == "suite_scope_contract"
    assert "aktuellen Systemstand" in bericht.errors[0]["message"]


def test_abnahmebericht_blockiert_teilpruefung_des_pb1_portfolios(
    tmp_path: Path,
):
    fall = _bereite_bestandsfall(tmp_path)
    lauf = fall / "abgeleitet" / "bestand-nach"
    # Seit Review T23-04 liegt jede P-B1-Rolle im Fall — auch die Config.
    config = fall / "abgeleitet" / "bestand-config.toml"
    config.write_bytes((REPO_ROOT / "plv" / "configs" / "bestand_klv.toml").read_bytes())
    assert cli_fortschreibung.main([
        "--config", str(config),
        "--neuzugang-ab", f"{EINPOLICE_VERKAUFSJAHR}-01-01",
        "--bis", "2020-01-01",
        "--out-dir", str(lauf),
    ]) == 0
    portfolio = lauf / "bestand_gesamt.parquet"
    diagnostics = fall / "abgeleitet" / "diagnostics"
    pb1 = bestand_validate.main(pb1_vollprofil_argv(lauf, config) + [
        "--repo-root", str(REPO_ROOT),
        "--diagnostics-dir", str(diagnostics),
    ])
    assert pb1.exit_code == 0, pb1.errors
    assert pb1.summary["portfolio_zeilen"] > 1
    suite_pfad = fall / "abgeleitet" / "suite.json"
    suite = json.loads(suite_pfad.read_text(encoding="utf-8"))
    suite["bestand_sha256"] = sha256(portfolio.read_bytes()).hexdigest()
    # Der Fuehrungswert-Kopf bindet denselben Bestand (abnahmebericht 8.0.0);
    # stimmig mitgezogen, damit die Pruefung bis zur P-B1-Bindung kommt.
    suite["fuehrungswert"]["bestand_sha256"] = suite["bestand_sha256"]
    suite_pfad.write_text(json.dumps(suite, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)

    # Pruefrunde G (G03): der nachgerechnete Fuehrungswert faellt zuerst;
    # die P-B1-Bindung der Pruefmenge bleibt eigens geprueft.
    assert bericht.exit_code == 20
    assert bericht.errors[0]["code"] == "suite_scope_contract"
    assert "nachgerechnet" in bericht.errors[0]["message"]
    assert any("Suite-Pruefmenge" in f for f in _b1_fehler_direkt(fall, suite))


def test_pk1_bleibt_bei_gescheitertem_belegschreiben_nicht_gruen(
    tmp_path: Path,
    monkeypatch,
):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))

    def _schreibfehler(*_args, **_kwargs):
        raise OSError("Belegziel nicht beschreibbar")

    monkeypatch.setattr(
        generation_golden, "schreibe_pk1_beleg", _schreibfehler
    )
    ergebnis = _o3_tg2012(fall)

    assert ergebnis.exit_code == 20
    assert ergebnis.status == "failed"
    assert ergebnis.errors[0]["code"] == "pk1_beleg"
    diagnostics = fall / "abgeleitet" / "diagnostics"
    assert list(diagnostics.glob("generation_golden.*.beleg.json")) == []
    ledger = json.loads(
        (diagnostics / "generation_golden.gate.json").read_text(
            encoding="utf-8"
        )
    )
    assert ledger["status"] == "failed"


def test_am4_blockt_wenn_bei_mehreren_generationen_ein_pk1_beleg_fehlt(
    tmp_path: Path,
):
    fall = _bereite_fall(tmp_path, ("klv/tg2012", "klv/tg2013"))
    assert _o3_tg2012(fall).exit_code == 0

    am4 = _p9_annahme(fall, "A-M4", "darf nicht angenommen werden")
    assert am4.exit_code == 20
    [fehler] = am4.errors
    assert fehler["code"] == "vorbedingung"
    assert "P-K1-Beleg fehlt fuer ['klv/tg2013']" in fehler["message"]


def test_am4_blockt_einen_beleg_fuer_fremde_generation(tmp_path: Path):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))
    pk1_ergebnis = _o3_tg2012(fall)
    assert pk1_ergebnis.exit_code == 0
    beleg = json.loads(
        Path(pk1_ergebnis.paths["pk1_beleg"]).read_text(encoding="utf-8")
    )
    fremde_summary = {**beleg["summary"], "generation": "klv/tg2013"}
    schreibe_pk1_beleg(
        fall / "abgeleitet" / "diagnostics",
        gate_version=beleg["gate_version"],
        status=beleg["status"],
        exit_code=beleg["exit_code"],
        generation="klv/tg2013",
        abox_sha256=beleg["abox_sha256"],
        system=beleg["system"],
        input_hashes=beleg["input_hashes"],
        summary=fremde_summary,
    )

    am4 = _p9_annahme(fall, "A-M4", "darf nicht angenommen werden")
    assert am4.exit_code == 20
    assert "fremde Generationen ['klv/tg2013']" in am4.errors[0]["message"]


def test_am4_blockt_pk1_beleg_eines_anderen_abox_stands(tmp_path: Path):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))
    assert _o3_tg2012(fall).exit_code == 0

    abox = lade(fall)
    abox.generationen[0].anmerkungen.append("neuer fachlicher Stand")
    speichere(abox, fall)
    assert pq3([
        "--fall", str(fall), "--repo-root", str(REPO_ROOT),
    ]).exit_code == 0
    assert _p9_annahme(
        fall, "A-Q1", "geaenderten A-Box-Stand geprueft"
    ).exit_code == 0

    am4 = _p9_annahme(fall, "A-M4", "darf nicht angenommen werden")
    assert am4.exit_code == 20
    assert "A-Box-Stand abweichend" in am4.errors[0]["message"]


def test_am4_blockt_pk1_beleg_eines_anderen_systemstands(
    tmp_path: Path,
    monkeypatch,
):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))
    assert _o3_tg2012(fall).exit_code == 0

    abweichend = dict(gate_entscheid.systemstand(REPO_ROOT))
    alt = abweichend["quellcode_sha256"]
    abweichend["quellcode_sha256"] = "0" * 64 if alt != "0" * 64 else "1" * 64
    monkeypatch.setattr(gate_entscheid, "systemstand", lambda _repo: abweichend)

    am4 = _p9_annahme(fall, "A-M4", "darf nicht angenommen werden")
    assert am4.exit_code == 20
    assert "Systemstand abweichend" in am4.errors[0]["message"]


def test_am4_blockt_nachtraeglich_geaenderte_pk1_erwartungsdatei(
    tmp_path: Path,
):
    fall = _bereite_fall(tmp_path, ("klv/tg2012",))
    assert _o3_tg2012(fall).exit_code == 0
    erwartung = (
        verzeichnis_der_generation(fall, "klv/tg2012")
        / "Kalkulation_table_values.csv"
    )
    erwartung.write_bytes(erwartung.read_bytes() + b"\n")

    am4 = _p9_annahme(fall, "A-M4", "darf nicht angenommen werden")
    assert am4.exit_code == 20
    assert "P-K1-Eingangsartefakte abweichend" in am4.errors[0]["message"]


def test_ungueltige_generations_id_im_beleg_wird_befund_statt_crash(
    tmp_path: Path,
):
    pfad = tmp_path / f"generation_golden.x.{'a' * 64}.beleg.json"
    pfad.write_text(json.dumps({
        "generation": "!!!",
        "beleg_sha256": "a" * 64,
    }), encoding="utf-8")

    _beleg, fehler = pruefe_pk1_beleg(pfad)
    assert any("Knoten-ID" in meldung for meldung in fehler)
    assert any("Dateiname nicht ableitbar" in meldung for meldung in fehler)


def test_am4_verlangt_geltendes_am1_vor_sich(tmp_path: Path):
    """ADR-010: A-M1 geht A-M4 voraus — ein A-M4-Entscheid ohne geltende,
    signierte A-M1-Annahme ist unmoeglich; danach pinnt A-M4 den
    A-M1-Snapshot als Pflichtrolle."""
    fall = bereite_pk1_fall(tmp_path, ("klv/tg2012",), scope="tarif")
    assert pq3([
        "--fall", str(fall), "--repo-root", str(REPO_ROOT),
    ]).exit_code == 0
    assert _p9_annahme(fall, "A-Q1", "A-Box fachlich geprueft").exit_code == 0
    zeichne_stand(fall, REPO_ROOT)
    assert _o3_tg2012(fall).exit_code == 0

    vorzeitig = _p9_annahme(fall, "A-M4", "vor der aktuariellen Abnahme")
    assert vorzeitig.exit_code == 20
    meldung = vorzeitig.errors[0]["message"]
    assert "A-M1" in meldung and "--gate A-M1" in meldung
    assert list((fall / "entscheide").glob("A-M4-*.json")) == []

    # Eine A-M1-ABLEHNUNG ist snapshotbar, oeffnet A-M4 aber nicht:
    ablehnung = gate_entscheid.main([
        "--fall", str(fall), "--gate", "A-M1",
        "--entscheid", "abgelehnt", "--rolle", VA,
        "--entscheider", "fachrolle",
        "--begruendung", "Methode noch offen",
        "--repo-root", str(REPO_ROOT),
        *annahme_args(fall),
    ])
    assert ablehnung.exit_code == 0
    weiterhin = _p9_annahme(fall, "A-M4", "trotz abgelehntem A-M1")
    assert weiterhin.exit_code == 20
    assert "A-M1" in weiterhin.errors[0]["message"]

    am1 = _p9_annahme(fall, "A-M1", "aktuarielle Methode geprueft")
    assert am1.exit_code == 0
    am4 = _p9_annahme(fall, "A-M4", "nach der aktuariellen Abnahme")
    assert am4.exit_code == 0
    snapshot = json.loads(
        Path(am4.paths["snapshot"]).read_text(encoding="utf-8")
    )
    assert snapshot["pflichtbelege"]["am1_snapshot"] == [
        am1.summary["snapshot_sha256"]
    ]


def test_am1_annahme_im_bestandsscope_verlangt_gruene_aktuartest_belege(
    tmp_path: Path,
):
    """A-M1 pinnt im Bestands-Scope die Testartefakte: fehlend, nicht
    bestanden oder byte-abweichend zum Ledger blockt die Annahme; die
    Ablehnung bleibt jederzeit snapshotbar."""
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="bestand")

    ohne_belege = _p9_annahme(fall, "A-M1", "ohne Testbelege")
    assert ohne_belege.exit_code == 20
    assert "gates.aktuartest" in ohne_belege.errors[0]["message"]

    # Roter Test: Vorlage nicht bestanden -> Annahme unmoeglich,
    # Ablehnung moeglich.
    _aktuartest_belege(fall, drift=25.0, erwarteter_exit=30)
    rot = _p9_annahme(fall, "A-M1", "trotz rotem Test")
    assert rot.exit_code == 20
    assert "nicht bestanden" in rot.errors[0]["message"]
    ablehnung = gate_entscheid.main([
        "--fall", str(fall), "--gate", "A-M1",
        "--entscheid", "abgelehnt", "--rolle", VA,
        "--entscheider", "fachrolle",
        "--begruendung", "Test nicht bestanden",
        "--repo-root", str(REPO_ROOT),
        *annahme_args(fall),
    ])
    assert ablehnung.exit_code == 0

    # Gruene Belege, dann Bytes veraendern: die Ledger-Bindung bricht.
    _aktuartest_belege(fall)
    test_pfad = fall / "abgeleitet" / "berichte" / "aktuartest.json"
    test_pfad.write_text(
        test_pfad.read_text(encoding="utf-8") + "\n", encoding="utf-8"
    )
    manipuliert = _p9_annahme(fall, "A-M1", "auf manipulierten Bytes")
    assert manipuliert.exit_code == 20
    assert "aktuellen Bytes" in manipuliert.errors[0]["message"]

    _aktuartest_belege(fall)
    angenommen = _p9_annahme(fall, "A-M1", "aktuarieller Test geprueft")
    assert angenommen.exit_code == 0
    snapshot = json.loads(
        Path(angenommen.paths["snapshot"]).read_text(encoding="utf-8")
    )
    assert set(snapshot["pflichtbelege"]) == {
        "aktuartest", "aktuartest_bericht",
    }
    assert snapshot["fall_scope"] == "bestand"


def test_am1_rechnet_das_testverdikt_statt_dem_ledger_zu_glauben(
    tmp_path: Path,
):
    """Review-Fix: Ein editierter Ledger-Status (failed -> passed) ueber
    einem echt roten Test darf A-M1 nicht oeffnen — die Annahme leitet
    das Verdikt aus dem Artefakt neu ab und reproduziert den Bericht
    bytegenau."""
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="bestand")
    _aktuartest_belege(fall, drift=25.0, erwarteter_exit=30)

    ledger_pfad = (
        fall / "abgeleitet" / "diagnostics" / "aktuartest.gate.json"
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    ledger["status"] = "passed"
    ledger_pfad.write_text(json.dumps(ledger), encoding="utf-8")

    geflippt = _p9_annahme(fall, "A-M1", "auf geflipptem Ledger")
    assert geflippt.exit_code == 20
    assert "nicht bestanden" in geflippt.errors[0]["message"]

    # Auch ein handgeschriebenes, intern konsistentes gruenes Ergebnis
    # ohne aktuellen Systemstand oeffnet A-M1 nicht:
    from rechner_pipeline.qa.aktuarieller_test import (
        pruefe_stichprobe as _ps,
    )
    from rechner_pipeline.qa.stichprobe import ziehe as _ziehe

    kern = Rechenkern(KLV_DEFAULT)
    erfunden = _ps(
        [Vertragspruefung(
            police_id="7000001", model_point=asdict(KLV_DEFAULT),
            historientyp="ohne_gevo",
            punkte=(Pruefpunkt(
                12 * 9,
                {"kVx_MRV": round(kern.verlaufszeile(9).vx_mrv, 2)},
                ANLASS_UEBERNAHME,
            ),), scheiben_mit_gamma1=False, stoab_je_baustein=False, tku_umfang=None,
        )],
        _ziehe("vollbestand", ["7000001"]),
        _am1_profil(),
        system={"commit": "0" * 40, "branch": "erfunden",
                "dirty": "false", "quellcode_sha256": "1" * 64},
        red_verfahren="prospektiv",
    )
    test_pfad = fall / "abgeleitet" / "berichte" / "aktuartest.json"
    test_pfad.write_text(json.dumps(erfunden, sort_keys=True),
                         encoding="utf-8")
    ergebnis = aktuartest.main([
        "--fall", str(fall), "--titel", "Aktuarieller Test E2E",
        "--repo-root", str(REPO_ROOT),
    ])
    # Seit Pruefrunde T28 (Befund 01) rechnet schon die Vorlage im
    # Bestands-Scope nach: Ein Ergebnis ohne Aufruf ist kein Beleg.
    assert ergebnis.exit_code == 20
    assert "nennt seinen Aufruf nicht" in ergebnis.errors[0]["message"]
    # Wer auch das Ledger schreibt, scheitert an der Annahme: Sie bindet den
    # Stand (und rechnet danach ebenfalls nach).
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    ledger.setdefault("summary", {})["belege"] = {
        f"abgeleitet/berichte/{name}": sha256(
            (fall / "abgeleitet" / "berichte" / name).read_bytes()).hexdigest()
        for name in ("aktuartest.json", "aktuartest.html")}
    ledger_pfad.write_text(json.dumps(ledger), encoding="utf-8")
    fremd = _p9_annahme(fall, "A-M1", "auf fremdem Systemstand")
    assert fremd.exit_code == 20
    assert "Systemstand" in fremd.errors[0]["message"]

    # Und ein nachtraeglich ausgetauschter Bericht bricht die
    # deterministische Wiedergabe:
    _aktuartest_belege(fall)
    bericht_pfad = fall / "abgeleitet" / "berichte" / "aktuartest.html"
    inhalt = bericht_pfad.read_text(encoding="utf-8")
    bericht_pfad.write_text(
        inhalt.replace("NICHT BESTANDEN", "BESTANDEN")
        if "NICHT BESTANDEN" in inhalt else inhalt + "<!-- x -->\n",
        encoding="utf-8",
    )
    ledger = json.loads(ledger_pfad.read_text(encoding="utf-8"))
    ledger["summary"]["belege"][
        "abgeleitet/berichte/aktuartest.html"
    ] = sha256(bericht_pfad.read_bytes()).hexdigest()
    ledger_pfad.write_text(json.dumps(ledger), encoding="utf-8")
    getauscht = _p9_annahme(fall, "A-M1", "auf getauschtem Bericht")
    assert getauscht.exit_code == 20
    assert "deterministische Wiedergabe" in getauscht.errors[0]["message"]


def test_alle_drei_aktuariellen_abnahmen_sind_zeichenbar(tmp_path: Path):
    """A-M2 und A-M3 sind menschlich entscheidbar wie A-M1.

    Frueher kannte ``P9_GATES`` nur A-M1: Die Vorlagen fuer Verlaufs- und
    Geschaeftsvorfalltest entstanden, liessen sich aber nicht zeichnen —
    ein Bestand konnte also durch das Controlling, dessen ABLAUFLEISTUNG
    niemand unterschrieben hatte.
    """
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="bestand")

    for abnahme in ("A-M2", "A-M3"):
        rolle = f"aktuartest_{abnahme.replace('-', '').lower()}"

        ohne_belege = _p9_annahme(fall, abnahme, "ohne Testbelege")
        assert ohne_belege.exit_code == 20
        assert "gates.aktuartest" in ohne_belege.errors[0]["message"]

        _aktuartest_belege(fall, abnahme=abnahme)
        entscheid = _p9_annahme(fall, abnahme, "Vorlage fachlich geprueft")
        assert entscheid.exit_code == 0, (abnahme, entscheid.errors)
        snapshot = json.loads(
            Path(entscheid.paths["snapshot"]).read_text(encoding="utf-8")
        )
        assert snapshot["gate"] == abnahme
        assert set(snapshot["pflichtbelege"]) == {rolle, f"{rolle}_bericht"}


def test_ein_am1_ergebnis_unter_dem_namen_von_am2_zeichnet_nicht(
    tmp_path: Path,
):
    """Der Entscheid glaubt dem Dateinamen nicht, sondern dem Profil.

    Wer ein bestandenes A-M1-Ergebnis unter den Namen des Verlaufstests
    legt und das Ledger passend umschreibt, haette sonst die
    Ablaufleistung gezeichnet, ohne sie geprueft zu haben — alle
    uebrigen Bindungen (Ledger-Kommando, Belegbytes, Systemstand,
    Berichtsreproduktion) haelt die Faelschung ein.
    """
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="bestand")
    _aktuartest_belege(fall)
    berichte = fall / "abgeleitet" / "berichte"
    diagnostics = fall / "abgeleitet" / "diagnostics"

    test = json.loads((berichte / "aktuartest.json").read_text("utf-8"))
    assert test["profil"]["kennung"] == "A-M1"
    (berichte / "aktuartest-A-M2.json").write_text(
        json.dumps(test, sort_keys=True), encoding="utf-8"
    )
    (berichte / "aktuartest-A-M2.html").write_text(
        aktuartest.baue_bericht(titel="Aktuarieller Test E2E", test=test),
        encoding="utf-8",
    )
    ledger = json.loads(
        (diagnostics / "aktuartest.gate.json").read_text("utf-8")
    )
    ledger["command"] = "aktuartest-A-M2"
    ledger["summary"]["belege"] = {
        f"abgeleitet/berichte/aktuartest-A-M2.{endung}":
            sha256((berichte / f"aktuartest-A-M2.{endung}").read_bytes())
            .hexdigest()
        for endung in ("json", "html")
    }
    (diagnostics / "aktuartest-A-M2.gate.json").write_text(
        json.dumps(ledger, sort_keys=True), encoding="utf-8"
    )

    gefaelscht = _p9_annahme(fall, "A-M2", "auf einem A-M1-Ergebnis")
    assert gefaelscht.exit_code == 20
    assert "A-M1" in gefaelscht.errors[0]["message"]
    assert list((fall / "entscheide").glob("A-M2-*.json")) == []


def test_der_snapshot_bindet_den_fall_ueber_den_namen(tmp_path: Path):
    """Die Fallbindung ist der NAME, nicht der Pfad.

    Das Feld dient der Identitaet — "gehoert dieser Snapshot hierher?".
    Ein absoluter Pfad leistet das schlechter (er bricht beim Umzug) und
    traegt das Heimatverzeichnis des Bedieners in ein signiertes
    Artefakt. In einer veroeffentlichten Kette ist das nicht mehr zu
    entfernen: Der Wert liegt INNERHALB der gehashten Nutzlast und der
    Signaturnachricht, jede Redaktion braeche Selbsthash, Dateiname,
    Signatur und die Bindung der Folgeentscheide in einem Zug.
    """
    # _bereite_fall zeichnet A-Q1 bereits; ein zweiter Entscheid waere
    # ein neuer Snapshot und nicht der zu pruefende.
    fall = _bereite_fall(tmp_path, ("klv/tg2012",), scope="tarif")
    schnappschuesse = sorted((fall / "entscheide").glob("A-Q1-*.json"))
    assert len(schnappschuesse) == 1
    snapshot = json.loads(
        schnappschuesse[0].read_text(encoding="utf-8")
    )

    assert snapshot["fall"] == fall.name
    assert "/" not in snapshot["fall"] and "\\" not in snapshot["fall"]
    # Der gesamte Snapshot darf keinen absoluten Pfad tragen — auch nicht
    # in artefakt_hashes oder pflichtbelegen.
    roh = json.dumps(snapshot, ensure_ascii=False)
    assert str(tmp_path) not in roh
    assert str(Path.home()) not in roh


def test_am4_verlangt_im_bestandsscope_auch_am2_und_am3(tmp_path: Path):
    """Entscheidung 2026-08-31: A-M4 verlangt alle drei Abnahmen.

    Vorher war nur A-M1 Voraussetzung — ein Bestand mit richtigem
    Stichtagswert (A-M1 gruen) und falscher Ablaufleistung (A-M2 nie
    gezeichnet) kam durch das Controlling. Der Test baut genau diesen
    Bestand: alles gezeichnet ausser A-M2.
    """
    fall = _bereite_bestandsfall(tmp_path, ohne_abnahmen=("A-M2",))

    vorzeitig = _p9_annahme(fall, "A-M4", "ohne Verlaufs-Abnahme")
    assert vorzeitig.exit_code == 20
    meldung = vorzeitig.errors[0]["message"]
    assert "A-M2" in meldung and "--gate A-M2" in meldung
    assert list((fall / "entscheide").glob("A-M4-*.json")) == []

    # Mit der nachgeholten A-M2-Annahme oeffnet sich A-M4 — die
    # Rueckschleife bleibt zulaessig, nur die Umkehrung nicht.
    _aktuartest_belege(fall, abnahme="A-M2")
    assert _p9_annahme(
        fall, "A-M2", "Bestandsverlauf nachgeprueft"
    ).exit_code == 0
    am4 = _p9_annahme(fall, "A-M4", "jetzt vollstaendig")
    assert am4.exit_code == 0
    snapshot = json.loads(
        Path(am4.paths["snapshot"]).read_text(encoding="utf-8"))
    assert snapshot["pflichtbelege"]["am2_snapshot"]
    assert snapshot["pflichtbelege"]["am3_snapshot"]


#: Selbstbehauptungen im Fuehrungsbeleg — jede eine andere Art, ein Urteil
#: zu schreiben statt es zu belegen (Befund T26-04). Der Gutachter hat
#: EINE davon vorgefuehrt; hier steht die Familie.
SELBSTBEHAUPTUNGEN = [
    ("stichtag_null", {"stichtag": None}, "leer"),
    ("generation_null", {"generation": None}, "leer"),
    ("tarifwerk_null", {"tarifwerk": None}, "leer"),
    ("tarifwerk_kein_objekt", {"tarifwerk": "ja"}, "kein Objekt"),
    # Nicht 1: Der Fall des Fixtures fuehrt genau einen Vertrag, und eine
    # "Mutation", die nichts aendert, pruefte nichts.
    ("vertraege_erfunden", {"vertraege": 4711}, "vertraege"),
    ("endbestand_ueberzaehlt", {"endbestand_geprueft": 1_000_000},
     "endbestand_geprueft"),
]


@pytest.mark.parametrize("was,aenderung,stichwort", SELBSTBEHAUPTUNGEN,
                         ids=[w for w, _, _ in SELBSTBEHAUPTUNGEN])
def test_der_fuehrungsbeleg_darf_sein_urteil_nicht_selbst_schreiben(
    tmp_path: Path, was, aenderung, stichwort
):
    """Befund T26-04: Ein vollstaendig selbst geschriebener Beleg kam durch.

    Fuenf Dateien mit gewoehnlichem Text statt Parquet, ``bestanden =
    true``, ``befunde = []``, positive Zaehler ``vertraege = 1`` und
    ``endbestand_geprueft = 1`` — und alle uebrigen geforderten Felder
    vorhanden, aber ``null``. Der echte A-M4-Consumer nahm ihn an.

    Der Fix von T25-01 hatte die Zaehler verlangt, aber nicht gebunden:
    "Zaehler und Feldnamen lassen sich genauso frei schreiben wie
    bestanden". Jetzt wird ``vertraege`` gegen die ZEILENZAHL der
    gebundenen Bestandstabelle gehalten — wer zaehlen muss, muss lesen —
    und die beschreibenden Felder duerfen nicht leer sein.
    """
    fall = _bereite_bestandsfall(tmp_path)
    probe_pfad = fall / "abgeleitet" / "berichte" / "fuehrungsprobe.json"
    gut = json.loads(probe_pfad.read_text(encoding="utf-8"))
    assert _abnahmebericht(fall).exit_code == 0, "der unveraenderte Fall muss gruen sein"

    probe_pfad.write_text(json.dumps({**gut, **aenderung}, sort_keys=True),
                          encoding="utf-8")
    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0, f"{was} kam durch"
    meldungen = " ".join(f["message"] for f in bericht.errors)
    assert stichwort in meldungen, (was, meldungen[:300])


def test_eine_gebundene_tabelle_muss_eine_tabelle_sein(tmp_path: Path):
    """Der Kern des Befunds: Die fuenf Dateien waren gewoehnlicher Text.

    Hashes allein bezeugen nur, dass sich nichts geaendert hat — nicht,
    dass die Datei ist, was der Beleg behauptet. Wer die Vertraege zaehlen
    muss, muss die Tabelle LESEN; damit faellt ein Textfile auf, ohne dass
    es dafuer eine eigene Formatpruefung braucht.
    """
    import hashlib

    fall = _bereite_bestandsfall(tmp_path)
    probe_pfad = fall / "abgeleitet" / "berichte" / "fuehrungsprobe.json"
    probe = json.loads(probe_pfad.read_text(encoding="utf-8"))
    assert _abnahmebericht(fall).exit_code == 0

    ueber = probe["provenienz"]["parameter"]["uebernahme"]
    stamm = fall / ueber / "bestand.parquet"
    stamm.chmod(0o644)
    stamm.write_text("das ist kein Parquet, sondern Text\n", encoding="utf-8")
    # Der Beleg wird mitgezogen, damit NICHT der Hashvergleich anschlaegt,
    # sondern die Frage, ob die Datei eine Bestandstabelle ist.
    probe["provenienz"]["eingaben"][f"{ueber}/bestand.parquet"] = (
        hashlib.sha256(stamm.read_bytes()).hexdigest())
    probe_pfad.write_text(json.dumps(probe, sort_keys=True), encoding="utf-8")

    bericht = _abnahmebericht(fall)
    assert bericht.exit_code != 0
    meldungen = " ".join(f["message"] for f in bericht.errors)
    assert "lesbare Bestandstabelle" in meldungen or "vertraege" in meldungen, (
        meldungen[:300])
