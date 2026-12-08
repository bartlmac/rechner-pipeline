"""Datenvertrag des einzelvertraglichen Kernregressionsbelegs.

Die Mengen stammen aus einem getrennt rekonstruierten Eingangsauftrag.
Weder Zaehler noch die Differenzliste eines Producers gelten als Nachweis.

Knoten: system/assurance
"""
from __future__ import annotations

import re
import math

from rechner_pipeline.models.kernabnahme import BINDUNGSFELDER, REGRESSION_SCHEMA_VERSION
from rechner_pipeline.models.bestand import ABSCHLUSS_ZAHLEN
from rechner_pipeline.qa.kernregression import Regressionsfehler, json_bytes, sha256, vergleiche, wertstruktur

SCHEMA_VERSION = REGRESSION_SCHEMA_VERSION


def _pruefe_punktwerte(export: dict, inventar: list[dict], *, historisch: bool) -> None:
    zahlen = frozenset(ABSCHLUSS_ZAHLEN) | {"bzb_jahr"}
    texte = {"produkt", "tarif_generation", "status"}
    umfang = zahlen | texte | {"bewertet", "bu_leistungsbezug"}
    key = lambda z: (z["bestand"], z["police_id"], z["punkt"])
    auftrag = {key(z): z for z in inventar}
    if sorted(export["inventar"], key=key) != sorted(inventar, key=key):
        raise Regressionsfehler("Exportinventar verliert Pflichtangaben des Auftrags")
    for z in export["werte"]:
        erwartet, werte = auftrag[key(z)], z["werte"]
        if "bewertet" in erwartet:
            if type(erwartet["bewertet"]) is not bool or werte.get("bewertet") is not erwartet["bewertet"]:
                raise Regressionsfehler(f"Bewertungsumfang: falsche Aktivitaet bei {key(z)}")
            if not erwartet["bewertet"]:
                if werte != {"bewertet": False}:
                    raise Regressionsfehler("nicht bewertete Police enthaelt Bewertungswerte")
                continue
            if set(werte) != umfang:
                raise Regressionsfehler(f"Bewertungsumfang unvollstaendig bei {key(z)}")
            for f in zahlen:
                if type(werte[f]) not in (int, float) or not math.isfinite(werte[f]):
                    raise Regressionsfehler(f"Bewertungsumfang: {f} ist keine endliche Zahl")
            if any(type(werte[f]) is not str or not werte[f] for f in texte):
                raise Regressionsfehler("Bewertungsumfang: falscher Texttyp")
            if type(werte["bu_leistungsbezug"]) is not bool:
                raise Regressionsfehler("Bewertungsumfang: bu_leistungsbezug ist kein Bool")
        else:
            if wertstruktur(werte) != erwartet["wertstruktur"]:
                raise Regressionsfehler("historischer Vergleichspunkt verliert rekursive Felder oder Typen")
            if historisch and sha256(werte) != erwartet["historisch_sha256"]:
                raise Regressionsfehler("historischer Export reproduziert den gebundenen Originalpunkt nicht")


def _hash(wert, name, stellen=64):
    if type(wert) is not str or re.fullmatch(r"[0-9a-f]{" + str(stellen) + "}", wert) is None:
        raise Regressionsfehler(f"{name} ist kein vollstaendiger Hash")


def baue_beleg(alt: dict, neu: dict, plan: dict, aenderung: dict, *, inventar: list[dict], quellen: dict) -> dict:
    """Aus Rohpunkten und expliziter Vollmenge einen Beleg nachrechnen."""
    if type(alt) is not dict or type(neu) is not dict or type(aenderung) is not dict:
        raise Regressionsfehler("Exporte und Aenderungsbeleg muessen Objekte sein")
    if type(quellen) is not dict or set(quellen) != {"alt", "neu", "plan"} or any(
        type(p) is not str or not p for p in quellen.values()
    ):
        raise Regressionsfehler("Quellorte von Plan und Roh-Exporten fehlen")
    if type(plan) is not dict or type(plan.get("schema_version")) is not int or plan["schema_version"] != 1:
        raise Regressionsfehler("unbekannter Regressionsplan")
    if not isinstance(plan.get("bestaende"), list) or not plan["bestaende"]:
        raise Regressionsfehler("Regressionsplan ohne Vollbestand")
    if plan.get("inventar") != inventar:
        raise Regressionsfehler("Planinventar weicht von den gebundenen Rohdaten ab")
    if alt.get("plan_sha256") != sha256(plan) or neu.get("plan_sha256") != sha256(plan):
        raise Regressionsfehler("Exporte gehoeren zu einem anderen Plan")
    if alt.get("eingaben") != plan.get("dateien") or neu.get("eingaben") != plan.get("dateien"):
        raise Regressionsfehler("Exporte decken die Eingangsdateien des Plans nicht")
    git = aenderung.get("git")
    if not isinstance(git, dict) or git.get("dirty") != "nein":
        raise Regressionsfehler("Aenderungsbeleg verlangt einen sauberen Git-Stand")
    for export, seite, commit, kernfeld in (
        (alt, "alt", git.get("referenz_commit"), "kern_alt_sha256"),
        (neu, "neu", git.get("aktuell"), "kern_sha256"),
    ):
        _hash(commit, f"{seite}.commit", 40)
        stand = export.get("system")
        if not isinstance(stand, dict) or stand.get("commit") != commit or stand.get("dirty") != "nein":
            raise Regressionsfehler(f"{seite}: Export gehoert nicht zum sauberen Vergleichscommit")
        _hash(stand.get("quellcode_sha256"), f"{seite}.quellcode_sha256")
        _hash(export.get("kern_sha256"), f"{seite}.kern_sha256")
        _hash(export.get("kernstand_sha256"), f"{seite}.kernstand_sha256")
        _hash(export.get("exporthelfer_sha256"), f"{seite}.exporthelfer_sha256")
        if export["kern_sha256"] != aenderung.get(kernfeld):
            raise Regressionsfehler(f"{seite}: anderer Kern als im Aenderungsbeleg")
    if not alt.get("laufumgebung") or alt["laufumgebung"] != neu.get("laufumgebung"):
        raise Regressionsfehler("alte und neue Rechnung verwenden verschiedene Laufumgebungen")
    if alt["exporthelfer_sha256"] != neu["exporthelfer_sha256"]:
        raise Regressionsfehler("alte und neue Rechnung verwenden verschiedene Exporthelfer")
    if plan.get("fallaufrufe"):
        meta = plan.get("fallauftraege")
        if (type(meta) is not dict or meta.get("system_alt") != alt["system"]
                or meta.get("exporthelfer_sha256") != alt["exporthelfer_sha256"]):
            raise Regressionsfehler("Fallrechenauftraege gehoeren nicht zum vollstaendigen ALT-Stand")
    if plan.get("nachfahrpaket") is not None:
        stand = plan["nachfahrpaket"]["stand"]
        if (stand["NACH"] != git["referenz_commit"]
                or stand["KERNSTAND_SHA256"] != alt["kernstand_sha256"]):
            raise Regressionsfehler("Nachfahrpaket bindet einen anderen alten Kernstand")
    ergebnis = vergleiche(alt, neu, inventar=inventar)
    _pruefe_punktwerte(alt, inventar, historisch=True)
    _pruefe_punktwerte(neu, inventar, historisch=False)
    bindung = {}
    for feld in BINDUNGSFELDER:
        if not aenderung.get(feld):
            raise Regressionsfehler(f"Aenderungsbeleg ohne {feld}")
        bindung[feld] = aenderung[feld]
    return {"schema_version": SCHEMA_VERSION, **bindung, **ergebnis,
            "plan": plan, "alt": alt, "neu": neu, "quellen": quellen}


def pruefe_beleg(daten: dict, aenderung: dict, *, inventar: list[dict]) -> list[str]:
    """Den gesamten Beleg erneut aus seinen Rohdaten bilden."""
    try:
        if type(daten) is not dict:
            raise Regressionsfehler("Regressionsbeleg ist kein Objekt")
        soll = baue_beleg(daten["alt"], daten["neu"], daten["plan"], aenderung,
                         inventar=inventar, quellen=daten["quellen"])
        if json_bytes(soll) != json_bytes(daten):
            raise Regressionsfehler("Regressionsbeleg weicht von der Nachrechnung ab")
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        return [str(exc)]
    return []
