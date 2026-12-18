"""Rohpunkte, Eingangsmenge und Uebergang statt geglaubter Ergebniszaehler.

Die Herkunftsangaben hier sind synthetische Datenvertrags-Fixtures;
sie bezeugen keinen ausgefuehrten Regressionslauf.

Knoten: system/assurance
"""
from copy import deepcopy

import pytest

from rechner_pipeline.qa.kernregression import Regressionsfehler, sha256, wertstruktur, historischer_punktvertrag
from rechner_pipeline.qa.kernregressionsbeleg import baue_beleg, pruefe_beleg


@pytest.fixture
def auftrag():
    inventar = [
        {"bestand": "vollbestand", "police_id": "17", "punkt": "2026-01-01", "bewertet": True},
        {"bestand": "vollbestand", "police_id": "42", "punkt": "2026-01-01", "bewertet": False},
        {"bestand": "fall", "police_id": "17", "punkt": "A-M1/0",
         "vertrag_felder": ["fuehrungswert", "police_id"],
         "pruefung_felder": ["deckungskapital", "stichtag"]},
    ]
    inventar.sort(key=lambda z: (z["bestand"], z["police_id"], z["punkt"]))
    plan = {"schema_version": 1, "bestaende": [{"name": "vollbestand"}],
            "dateien": {"eingaben/bestand.parquet": "a" * 64}, "inventar": inventar}
    aenderung = {"von_version": "3.22.0", "nach_version": "3.23.0",
                 "kern_alt_sha256": "b" * 64, "kern_sha256": "c" * 64,
                 "git": {"dirty": "nein", "referenz_commit": "d" * 40, "aktuell": "e" * 40}}
    basis = {"schema_version": 1, "plan_sha256": sha256(plan),
             "bestand_sha256": sha256(plan["dateien"]), "eingaben": plan["dateien"],
             "inventar": inventar, "laufumgebung": {"python": "synthetisch", "pakete": []},
             "exporthelfer_sha256": "f" * 64, "kernstand_sha256": "1" * 64,
             "werte": [
                 {"bestand": "vollbestand", "police_id": "17", "punkt": "2026-01-01",
                  "werte": {"bewertet": True, "produkt": "KLV", "tarif_generation": "tg2015",
                            "status": "POL", "bu_leistungsbezug": False,
                            "deckungskapital": 10.0, "leistung": 100.0, "rueckkaufswert": 9.0,
                            "korrekturschicht": 1.0, "vs_bfr": 50.0,
                            "jahresbeitrag": 2.0, "bzb_jahr": 2.0}},
                 {"bestand": "vollbestand", "police_id": "42", "punkt": "2026-01-01",
                  "werte": {"bewertet": False}},
                 {"bestand": "fall", "police_id": "17", "punkt": "A-M1/0",
                  "werte": {"vertrag": {"police_id": "17", "fuehrungswert": 5.0},
                            "pruefung": {"stichtag": "2026-01-01", "deckungskapital": 10.0}}},
             ]}
    alt, neu = deepcopy(basis), deepcopy(basis)
    for ex, commit, kern in ((alt, "d" * 40, "b" * 64), (neu, "e" * 40, "c" * 64)):
        ex.update(system={"commit": commit, "dirty": "nein", "branch": "test", "quellcode_sha256": "2" * 64},
                  kern_sha256=kern)
    native = next(z["werte"] for z in alt["werte"] if z["bestand"] == "fall")
    inventar[0] = {k: v for k, v in inventar[0].items() if not k.endswith("_felder")}
    inventar[0].update(historisch_sha256=sha256(native), wertstruktur=wertstruktur(native))
    plan["inventar"] = deepcopy(inventar)
    for ex in (alt, neu):
        ex["inventar"] = deepcopy(inventar)
        ex["plan_sha256"] = sha256(plan)
    return alt, neu, plan, aenderung, inventar


def baue(auftrag):
    alt, neu, plan, aenderung, inventar = auftrag
    return baue_beleg(alt, neu, plan, aenderung, inventar=inventar,
                     quellen={"alt": "/tmp/alt.json", "neu": "/tmp/neu.json", "plan": "/tmp/plan.json"})


def test_zaehler_und_differenzen_werden_aus_jedem_rohpunkt_berechnet(auftrag):
    auftrag[1]["werte"][0]["werte"]["deckungskapital"] = 11.0
    auftrag[1]["werte"][2]["werte"]["vertrag"]["fuehrungswert"] = 7.0
    beleg = baue(auftrag)
    assert beleg["vertraege_gesamt"] == beleg["vertraege_geprueft"] == 3
    assert beleg["punkte_geprueft"] == 3
    assert beleg["groesste_abweichung"] == 2.0
    assert sorted(z["differenz"] for z in beleg["abweichungen"]) == [1.0, 2.0]
    assert pruefe_beleg(beleg, auftrag[3], inventar=auftrag[4]) == []


@pytest.mark.parametrize("feld,wert", [("vertraege_geprueft", 2), ("punkte_geprueft", 2),
                                        ("groesste_abweichung", 99), ("schema_version", True),
                                        ("fremd", 1)])
def test_ein_geschoenter_oder_erweiterter_beleg_wird_verworfen(auftrag, feld, wert):
    beleg = baue(auftrag)
    beleg[feld] = wert
    assert pruefe_beleg(beleg, auftrag[3], inventar=auftrag[4])


@pytest.mark.parametrize("angriff", ["groesse", "aktivitaet", "native_groesse", "typ", "punkt", "inventar"])
def test_beidseitig_identischer_verlust_ist_keine_nullabweichung(auftrag, angriff):
    for ex in auftrag[:2]:
        if angriff == "groesse":
            del ex["werte"][0]["werte"]["deckungskapital"]
        elif angriff == "aktivitaet":
            ex["werte"][0]["werte"] = {"bewertet": False}
        elif angriff == "native_groesse":
            del ex["werte"][2]["werte"]["vertrag"]["fuehrungswert"]
        elif angriff == "typ":
            ex["werte"][0]["werte"]["deckungskapital"] = True
        elif angriff == "punkt":
            ex["werte"].pop()
        else:
            ex["inventar"][0] = {k: v for k, v in ex["inventar"][0].items() if k != "wertstruktur"}
    with pytest.raises(Regressionsfehler):
        baue(auftrag)


@pytest.mark.parametrize("seite,feld,wert", [
    (0, "kern_sha256", "0" * 64), (1, "kern_sha256", "0" * 64),
    (0, "exporthelfer_sha256", "0" * 64), (1, "laufumgebung", {"python": "anders"}),
    (0, "plan_sha256", "0" * 64), (1, "eingaben", {}),
])
def test_ein_anderer_rechenauftrag_oder_rechenstand_wird_verworfen(auftrag, seite, feld, wert):
    auftrag[seite][feld] = wert
    with pytest.raises(Regressionsfehler):
        baue(auftrag)


def test_schmutzige_exporte_und_schmutzige_aenderung_sind_keine_abnahmegrundlage(auftrag):
    auftrag[0]["system"]["dirty"] = "ja"
    with pytest.raises(Regressionsfehler, match="sauberen"):
        baue(auftrag)
    auftrag[0]["system"]["dirty"] = "nein"
    auftrag[3]["git"]["dirty"] = "ja"
    with pytest.raises(Regressionsfehler, match="sauberen"):
        baue(auftrag)


@pytest.mark.parametrize("angriff", ["leer", "null", "doppelter_punkt"])
def test_historische_punkte_bleiben_an_den_tatsaechlichen_alten_rechenwert_gebunden(auftrag, angriff):
    from tests.test_aktuarieller_test import _auftrag, _punkt, pruefe_verankerung, TA

    alt, neu, plan, aenderung, inventar = auftrag
    raw = pruefe_verankerung(_auftrag(punkte=(_punkt(TA), _punkt(TA + 12))))
    inventar[:] = [z for z in inventar if z["bestand"] != "fall"]
    for ex in (alt, neu):
        ex["werte"] = [z for z in ex["werte"] if z["bestand"] != "fall"]
    for i, punkt in enumerate(raw["pruefungen"]):
        werte = {"vertrag": {k: v for k, v in raw.items() if k != "pruefungen"},
                 "pruefung": punkt}
        inv = {"bestand": "fall", "police_id": raw["police_id"], "punkt": f"A-M1/{i}",
               **historischer_punktvertrag(raw, punkt)}
        inventar.append(inv)
        for ex in (alt, neu):
            ex["werte"].append({**{k: inv[k] for k in ("bestand", "police_id", "punkt")},
                                "werte": deepcopy(werte)})
    inventar.sort(key=lambda z: (z["bestand"], z["police_id"], z["punkt"]))
    plan["inventar"] = deepcopy(inventar)
    for ex in (alt, neu):
        ex["inventar"] = deepcopy(inventar)
        ex["plan_sha256"] = sha256(plan)
    assert baue(auftrag)["abweichungen"] == []
    for ex in (alt, neu):
        zeilen = [z for z in ex["werte"] if z["bestand"] == "fall"]
        if angriff == "leer":
            zeilen[0]["werte"]["vertrag"]["auftrag"] = {}
        elif angriff == "null":
            zeilen[0]["werte"]["pruefung"]["system"] = None
        else:
            zeilen[1]["werte"] = deepcopy(zeilen[0]["werte"])
    with pytest.raises(Regressionsfehler, match="historisch"):
        baue(auftrag)


def test_neuer_historischer_punkt_darf_keine_pflichtzahl_durch_none_ersetzen(auftrag):
    auftrag[1]["werte"][2]["werte"]["vertrag"]["fuehrungswert"] = None
    with pytest.raises(Regressionsfehler, match="historisch"):
        baue(auftrag)
