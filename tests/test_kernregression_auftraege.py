"""Validierte Auftraege bleiben vollstaendig, einschliesslich aller Regeln.

Knoten: system/assurance
"""
from copy import deepcopy
from dataclasses import fields, replace
import inspect
import json
import sys

import pytest

from rechner_pipeline.qa import aktuarieller_test as at, migrationssuite as ms
from tests.test_aktuarieller_test import _auftrag, _stichprobe, PROFIL
from tests.test_migrationssuite import _pruefung
from tests.test_kernregression_export import _helfer


@pytest.mark.parametrize("art", ["aktuartest", "migrationssuite"])
def test_aufnahme_und_datenreplay_reproduzieren_die_unveraenderte_qa(art):
    h = _helfer("auftraege")
    if art == "aktuartest":
        args = {"vertraege": [_auftrag()], "stichprobe": _stichprobe("P1"),
                "profil": PROFIL, "red_verfahren": "prospektiv"}
    else:
        args = {"vertraege": [_pruefung()], "erwartete_anzahl": 1, "red_verfahren": "prospektiv"}
    funktion = h.FUNKTIONEN[art]
    vorher = sys.getprofile()
    kodiert, original = h.beobachte(art, lambda: funktion(**args))
    assert sys.getprofile() is vorher
    auftrag = h.rechenargumente(art, json.loads(json.dumps(kodiert)))
    assert set(auftrag) == set(inspect.signature(funktion).parameters)
    assert funktion(**auftrag) == original


def test_jedes_dataclass_feld_ist_gebunden_und_keine_defaultregel_ersetzt_es():
    h = _helfer("auftraege")
    original = _auftrag()
    daten = h.kodieren(original)
    assert set(daten["wert"]) == {f.name for f in fields(original)}
    for feld in fields(original):
        ohne = deepcopy(daten)
        del ohne["wert"][feld.name]
        with pytest.raises(ValueError, match="Feldumfang"):
            h.dekodieren(ohne)


def test_punktparameter_und_kandidaten_ueberleben_den_json_roundtrip():
    h = _helfer("auftraege")
    original = _auftrag()
    original = replace(original, punkte=(replace(original.punkte[0], parameter={"anteil": 0.6}),),
                       reduktion_kandidaten=(0.5, 0.6, 0.75),
                       scheiben_mit_gamma1=True, stoab_je_baustein=True, tku_umfang="alle_bausteine")
    neu = h.dekodieren(json.loads(json.dumps(h.kodieren(original))))
    assert neu == original
    assert neu.punkte[0].parameter == {"anteil": 0.6}
    assert neu.reduktion_kandidaten == (0.5, 0.6, 0.75)


@pytest.mark.parametrize("anzahl", [0, 2])
def test_keine_oder_doppelte_aufnahme_ist_kein_eindeutiger_auftrag(anzahl):
    h = _helfer("auftraege")

    def aufruf():
        for _ in range(anzahl):
            ms.pruefe_bestand([_pruefung()], erwartete_anzahl=1, red_verfahren="prospektiv")

    vorher = sys.getprofile()
    with pytest.raises(ValueError, match="statt genau eines"):
        h.beobachte("migrationssuite", aufruf)
    assert sys.getprofile() is vorher


def test_nativer_fehler_nach_der_aufnahme_veroeffentlicht_keinen_auftrag():
    h = _helfer("auftraege")

    def aufruf():
        ms.pruefe_bestand([_pruefung()], erwartete_anzahl=1, red_verfahren="prospektiv")
        raise ValueError("native Nachpruefung fehlgeschlagen")

    vorher = sys.getprofile()
    with pytest.raises(ValueError, match="native Nachpruefung"):
        h.beobachte("migrationssuite", aufruf)
    assert sys.getprofile() is vorher


def test_fehler_im_beobachter_stellt_den_vorherigen_profiler_wieder_her(monkeypatch):
    h = _helfer("auftraege")
    original = sys.getprofile()

    def profiler(*args):
        pass

    def verweigere(*args):
        raise ValueError("Serialisierung verweigert")

    sys.setprofile(profiler)
    try:
        monkeypatch.setattr(h, "kodieren", verweigere)
        with pytest.raises(ValueError, match="Serialisierung verweigert"):
            h.beobachte("migrationssuite", lambda: ms.pruefe_bestand(
                [_pruefung()], erwartete_anzahl=1, red_verfahren="prospektiv"))
        assert sys.getprofile() is profiler
    finally:
        sys.setprofile(original)


def test_daten_koennen_keinen_fremden_konstruktor_waehlen():
    h = _helfer("auftraege")
    with pytest.raises(ValueError, match="unbekannter Auftragstyp"):
        h.dekodieren({"typ": "unbekannt.modul.Klasse", "wert": {}})


def test_schichtparameter_werden_vollstaendig_erhalten_ohne_defaults():
    from rechner_pipeline.zielsystem import anbieter

    h = _helfer("auftraege")
    bewertung = anbieter.zielsystem().faehigkeit("bewertung")
    original = bewertung.schicht_aus_beleg({
        "schichttyp": "hist", "verankerungszustand": "aktiv", "verweildauer": 7,
        "rho": -123.5, "formfunktion": "konstantes_fenster", "formparameter": {"fenster": 6},
        "vererbend": [["aktiv", "tot"]], "kohorte": "t_a", "in_ueberschuss": False,
        "in_zzr": False, "rumpfmonate": 5})
    daten = json.loads(json.dumps(h.kodieren(original)))
    neu = h.dekodieren(daten)
    assert neu.als_beleg() == original.als_beleg()
    assert set(neu.als_beleg()) == set(bewertung.schichtfelder())
    del daten["wert"]["wert"]["rumpfmonate"]
    with pytest.raises(ValueError, match="unvollstaendiger Schichtauftrag"):
        h.dekodieren(daten)
