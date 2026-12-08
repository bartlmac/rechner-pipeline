"""Einzelvertraglicher Vergleich zweier vollstaendiger Bewertungsexporte.

Keine Bewertung und keine Summenentscheidung: Jeder explizit beauftragte
Vertrag und jeder Punkt muss auf beiden Seiten genau einmal vorliegen.

Knoten: system/assurance
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from fractions import Fraction
from typing import Any


class Regressionsfehler(ValueError):
    """Der Vergleich ist unvollstaendig oder nicht an dieselben Eingaben gebunden."""


def json_bytes(wert: Any) -> bytes:
    return (json.dumps(wert, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def sha256(wert: Any) -> str:
    return hashlib.sha256(json_bytes(wert)).hexdigest()


def wertstruktur(wert: Any) -> Any:
    """Rekursiver Feld-/Typumfang; echte optionale None bleiben erlaubt."""
    _endlich(wert)
    if type(wert) is dict:
        return {k: wertstruktur(v) for k, v in sorted(wert.items())}
    if type(wert) is list:
        return [wertstruktur(v) for v in wert]
    if type(wert) in (int, float):
        return "zahl"
    return {str: "text", bool: "bool", type(None): "null"}[type(wert)]


def historischer_punktvertrag(vertrag: dict, punkt: dict) -> dict:
    """Bindung an die unveraenderte historische Ausgabe aus den Eingangsbytes.

    Der alte Export muss diesen Punkt reproduzieren. Der neue darf andere
    Zahlen liefern; Feldverlust und ein anderer Zeitpunkt sind kein Ersatz.
    """
    werte = {"vertrag": {k: v for k, v in vertrag.items() if k != "pruefungen"},
             "pruefung": punkt}
    return {"historisch_sha256": sha256(werte), "wertstruktur": wertstruktur(werte)}


def _schluessel(zeile: dict) -> tuple[str, str, str]:
    if not isinstance(zeile, dict):
        raise Regressionsfehler("Punkt ist kein Objekt")
    werte = tuple(zeile.get(f) for f in ("bestand", "police_id", "punkt"))
    if not all(type(w) is str and w for w in werte):
        raise Regressionsfehler("bestand, police_id und punkt muessen nichtleere Zeichenketten sein")
    return werte


def _endlich(wert: Any) -> None:
    if type(wert) in (int, float):
        try:
            endlich = math.isfinite(wert)
        except OverflowError:
            endlich = False
        if not endlich:
            raise Regressionsfehler("nichtendlicher Bewertungswert")
    elif type(wert) is dict:
        for k, v in wert.items():
            if type(k) is not str:
                raise Regressionsfehler("Wertschluessel ist keine Zeichenkette")
            _endlich(v)
    elif type(wert) is list:
        for v in wert:
            _endlich(v)
    elif type(wert) not in (str, bool, type(None)):
        raise Regressionsfehler("unbekannter Werttyp")


def _werte(export: dict, inventar: list[dict]) -> dict:
    if not isinstance(export, dict) or type(export.get("schema_version")) is not int or export["schema_version"] != 1:
        raise Regressionsfehler("unbekanntes Exportschema")
    zeilen = export.get("werte")
    if not isinstance(inventar, list) or not inventar or not isinstance(zeilen, list):
        raise Regressionsfehler("Export ohne vollstaendiges Inventar oder Werte")
    erwartet = [_schluessel(z) for z in inventar]
    if len(set(erwartet)) != len(erwartet):
        raise Regressionsfehler("doppelter Punkt im Inventar")
    geliefert = export.get("inventar")
    if not isinstance(geliefert, list) or sorted((_schluessel(z) for z in geliefert)) != sorted(erwartet):
        raise Regressionsfehler("Exportinventar weicht vom unabhaengigen Auftrag ab")
    ist = {}
    for z in zeilen:
        key = _schluessel(z)
        if key in ist:
            raise Regressionsfehler(f"doppelter Wertpunkt: {key}")
        w = z.get("werte")
        if not isinstance(w, dict) or not w:
            raise Regressionsfehler(f"Punkt ohne Werte: {key}")
        _endlich(w)
        ist[key] = w
    if set(ist) != set(erwartet):
        raise Regressionsfehler(f"Punktmenge weicht vom Inventar ab: fehlen={sorted(set(erwartet)-set(ist))}, fremd={sorted(set(ist)-set(erwartet))}")
    return ist


def _differenzen(alt: Any, neu: Any, pfad: str = "") -> list[tuple[str, Any, Any, float | None]]:
    zahlen = (int, float)
    if type(alt) in zahlen and type(neu) in zahlen:
        if alt == neu:
            return []
        try:
            # Bei gemischten Typen wuerde Python zuerst den int runden.
            # Die exakte Differenz entsteht vor ihrer Float-Darstellung.
            diff = (float(Fraction(neu) - Fraction(alt))
                    if type(alt) is not type(neu) else neu - alt)
            endlich = math.isfinite(diff)
        except OverflowError:
            endlich = False
        if not endlich:
            raise Regressionsfehler("nichtdarstellbare Wertdifferenz")
        return [(pfad, alt, neu, diff)]
    if type(alt) is not type(neu):
        return [(pfad, alt, neu, None)]
    if isinstance(alt, dict):
        if set(alt) != set(neu):
            raise Regressionsfehler(f"abweichende Groessenmenge bei {pfad}")
        return [d for k in sorted(alt) for d in _differenzen(alt[k], neu[k], f"{pfad}/{k}".lstrip("/"))]
    if isinstance(alt, list):
        if len(alt) != len(neu):
            raise Regressionsfehler(f"abweichende Listenlaenge bei {pfad}")
        return [d for i, (a, n) in enumerate(zip(alt, neu)) for d in _differenzen(a, n, f"{pfad}/{i}")]
    return [] if alt == neu else [(pfad, alt, neu, None)]


def vergleiche(alt: dict, neu: dict, *, inventar: list[dict]) -> dict:
    """Vergleiche jeden Wert exakt; Strukturverlust ist ein harter Fehler."""
    a, n = _werte(alt, inventar), _werte(neu, inventar)
    if set(a) != set(n):
        raise Regressionsfehler("Vertrags-/Punktmenge zwischen den Exporten verschieden")
    for feld in ("plan_sha256", "eingaben", "bestand_sha256"):
        if not alt.get(feld) or alt.get(feld) != neu.get(feld):
            raise Regressionsfehler(f"unterschiedliche oder fehlende Eingangsbindung: {feld}")
    for feld in ("plan_sha256", "bestand_sha256"):
        if type(alt[feld]) is not str or re.fullmatch(r"[0-9a-f]{64}", alt[feld]) is None:
            raise Regressionsfehler(f"ungueltiger SHA-256: {feld}")
    eingaben = alt["eingaben"]
    if type(eingaben) is not dict or not eingaben or any(
        type(p) is not str or not p or type(h) is not str or re.fullmatch(r"[0-9a-f]{64}", h) is None
        for p, h in eingaben.items()
    ):
        raise Regressionsfehler("ungueltiges Eingangsinventar")
    if sha256(eingaben) != alt["bestand_sha256"]:
        raise Regressionsfehler("bestand_sha256 bindet nicht das Eingangsinventar")
    abweichungen = []
    for (bestand, police, punkt) in sorted(a):
        for groesse, vorher, nachher, diff in _differenzen(a[(bestand, police, punkt)], n[(bestand, police, punkt)]):
            abweichungen.append({"bestand": bestand, "police_id": police, "punkt": punkt,
                                 "groesse": groesse, "vorher": vorher, "nachher": nachher,
                                 "differenz": diff})
    vertraege = {(b, p) for b, p, _ in a}
    return {"vertraege_gesamt": len(vertraege), "vertraege_geprueft": len(vertraege),
            "punkte_geprueft": len(a), "abweichungen": abweichungen,
            "groesste_abweichung": max((abs(d["differenz"]) for d in abweichungen if d["differenz"] is not None), default=0.0),
            "bestand_sha256": alt["bestand_sha256"], "plan_sha256": alt["plan_sha256"],
            "inventar_sha256": sha256(sorted(inventar, key=_schluessel))}
