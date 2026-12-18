"""Die Kernregression vergleicht jeden beauftragten Punkt, ohne Summenausgleich.

Knoten: system/assurance
"""
from __future__ import annotations

from copy import deepcopy
import inspect

import pytest

from rechner_pipeline.qa.kernregression import Regressionsfehler, sha256, vergleiche


INVENTAR = [{"bestand": "vollbestand", "police_id": p, "punkt": tag}
            for p in ("17", "42") for tag in ("2026-01-01", "2027-01-01")]


def export():
    eingaben = {"bestand.parquet": "a" * 64, "historie.parquet": "b" * 64}
    return {"schema_version": 1, "plan_sha256": "c" * 64,
            "bestand_sha256": sha256(eingaben), "eingaben": eingaben,
            "inventar": deepcopy(INVENTAR),
            "werte": [{**p, "werte": {"deckungskapital": 10.0, "status": "POL", "aktiv": True}}
                      for p in INVENTAR]}


def test_jeder_vertrag_und_jeder_punkt_wird_exakt_gezaehlt():
    a, n = export(), export()
    n["werte"].reverse()
    n["inventar"].reverse()
    ergebnis = vergleiche(a, n, inventar=INVENTAR)
    assert ergebnis["vertraege_gesamt"] == ergebnis["vertraege_geprueft"] == 2
    assert ergebnis["punkte_geprueft"] == 4
    assert ergebnis["abweichungen"] == []
    assert ergebnis["groesste_abweichung"] == 0.0


def test_gegenlaeufige_betraege_verschwinden_nicht_in_einem_aggregat():
    a, n = export(), export()
    n["werte"][0]["werte"]["deckungskapital"] = 11.0
    n["werte"][2]["werte"]["deckungskapital"] = 9.0
    ergebnis = vergleiche(a, n, inventar=INVENTAR)
    assert [z["differenz"] for z in ergebnis["abweichungen"]] == [1.0, -1.0]
    assert ergebnis["groesste_abweichung"] == 1.0


def test_kleinste_darstellbare_abweichung_wird_nicht_weggerundet():
    a, n = export(), export()
    n["werte"][0]["werte"]["deckungskapital"] = 10.000000000000002
    assert len(vergleiche(a, n, inventar=INVENTAR)["abweichungen"]) == 1


@pytest.mark.parametrize("fehler", ["fehlt", "doppelt", "fremd", "beide_gekuerzt", "werte_leer", "nan", "inf", "inventar_doppelt"])
def test_unvollstaendige_und_nichtendliche_exports_sind_keine_regression(fehler):
    a, n = export(), export()
    if fehler == "fehlt":
        n["werte"].pop()
    elif fehler == "doppelt":
        n["werte"].append(deepcopy(n["werte"][0]))
    elif fehler == "fremd":
        n["werte"][0]["police_id"] = "99"
    elif fehler == "beide_gekuerzt":
        for e in (a, n):
            e["werte"].pop()
            e["inventar"].pop()
    elif fehler == "werte_leer":
        n["werte"][0]["werte"] = {}
    elif fehler in ("nan", "inf"):
        n["werte"][0]["werte"]["deckungskapital"] = float(fehler)
    else:
        n["inventar"].append(deepcopy(n["inventar"][0]))
    with pytest.raises(Regressionsfehler):
        vergleiche(a, n, inventar=INVENTAR)


def test_status_und_boolesche_werte_bleiben_typstrikt():
    a, n = export(), export()
    n["werte"][0]["werte"]["aktiv"] = 1
    n["werte"][1]["werte"]["status"] = "PEX"
    assert len(vergleiche(a, n, inventar=INVENTAR)["abweichungen"]) == 2


def test_zahlengleiche_null_und_ganzzahl_sind_technisch_gleich():
    a, n = export(), export()
    a["werte"][0]["werte"]["deckungskapital"] = -0.0
    n["werte"][0]["werte"]["deckungskapital"] = 0
    assert vergleiche(a, n, inventar=INVENTAR)["abweichungen"] == []


@pytest.mark.parametrize("vorher,erwartet", [(9007199254740993, -1.0), (9007199254740995, -3.0)])
def test_gemischte_grosse_zahlen_verlieren_ihre_tatsaechliche_differenz_nicht(vorher, erwartet):
    a, n = export(), export()
    a["werte"][0]["werte"]["deckungskapital"] = vorher
    n["werte"][0]["werte"]["deckungskapital"] = 9007199254740992.0
    beleg = vergleiche(a, n, inventar=INVENTAR)
    assert beleg["abweichungen"][0]["differenz"] == erwartet
    assert beleg["groesste_abweichung"] == abs(erwartet)


def test_der_auftrag_ist_ein_pflichtargument_und_keine_selbstauskunft_des_exports():
    assert inspect.signature(vergleiche).parameters["inventar"].default is inspect.Parameter.empty


@pytest.mark.parametrize("feld", ["plan_sha256", "bestand_sha256", "eingaben"])
def test_verschiedene_eingaben_werden_nicht_verglichen(feld):
    a, n = export(), export()
    n[feld] = "d" * 64
    with pytest.raises(Regressionsfehler, match="Eingangsbindung"):
        vergleiche(a, n, inventar=INVENTAR)


def test_eine_neue_oder_verlorene_groesse_wird_nicht_ignoriert():
    a, n = export(), export()
    del n["werte"][0]["werte"]["status"]
    with pytest.raises(Regressionsfehler, match="Groessenmenge"):
        vergleiche(a, n, inventar=INVENTAR)
