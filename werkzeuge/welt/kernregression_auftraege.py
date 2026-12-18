"""Validierte native QA-Auftraege als feste Daten aufnehmen und wieder lesen.

Nur der externe ALT-Prozess beobachtet die beiden statisch benannten
QA-Aufrufe. Er veraendert weder Funktionen noch Frames noch Rueckgaben.
Der Daten-Replay ist keine neue Ausfuehrung eines Fall-Abnahmekommandos.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
import inspect
import math
import sys

from rechner_pipeline.qa import aktuarieller_test as at, migrationssuite as ms
from rechner_pipeline.qa.stichprobe import Stichprobe
from rechner_pipeline.qa.testprofil import Kriterium, Testprofil
from rechner_pipeline.zielsystem import anbieter
from rechner_pipeline.zielsystem.bewertung import Schicht


KONSTRUKTOREN = {
    c.__name__: c for c in (at.Vertragspruefung, at.Pruefpunkt,
                            ms.VertragsPruefung, ms.GeVoErwartung,
                            Stichprobe, Kriterium, Testprofil)
}
FUNKTIONEN = {"aktuartest": at.pruefe_stichprobe, "migrationssuite": ms.pruefe_bestand}


def kodieren(wert):
    """Keine Klassennamen aus Daten laden; nur diese bekannte Auftragsmenge."""
    if isinstance(wert, Schicht):
        return {"typ": "Schicht", "wert": kodieren(wert.als_beleg())}
    if is_dataclass(wert) and type(wert).__name__ in KONSTRUKTOREN:
        if KONSTRUKTOREN[type(wert).__name__] is not type(wert):
            raise ValueError("fremde Klasse mit gleichem Auftragsnamen")
        return {"typ": type(wert).__name__,
                "wert": {f.name: kodieren(getattr(wert, f.name)) for f in fields(wert)}}
    if isinstance(wert, Mapping):
        if any(type(k) is not str for k in wert):
            raise ValueError("Auftragsabbildung braucht Zeichenkettenschluessel")
        return {"typ": "dict", "wert": {k: kodieren(v) for k, v in sorted(wert.items())}}
    if type(wert) in (tuple, list):
        return {"typ": "tuple" if type(wert) is tuple else "list", "wert": [kodieren(v) for v in wert]}
    if type(wert) in (int, float):
        if not math.isfinite(wert):
            raise ValueError("nichtendlicher Rechenauftrag")
        return wert
    if type(wert) in (str, bool, type(None)):
        return wert
    raise ValueError(f"unbekannter Auftragswerttyp: {type(wert).__name__}")


def dekodieren(daten):
    if type(daten) is not dict:
        if type(daten) not in (int, float, str, bool, type(None)):
            raise ValueError("ungueltiger kodierter Auftragswert")
        if type(daten) in (int, float) and not math.isfinite(daten):
            raise ValueError("nichtendlicher kodierter Auftragswert")
        return daten
    if set(daten) != {"typ", "wert"} or type(daten["typ"]) is not str:
        raise ValueError("unbekannte Auftragskodierung")
    art, wert = daten["typ"], daten["wert"]
    if art in {"tuple", "list"}:
        if type(wert) is not list:
            raise ValueError("kodierte Folge ist keine Liste")
        folge = [dekodieren(v) for v in wert]
        return tuple(folge) if art == "tuple" else folge
    if art == "dict":
        if type(wert) is not dict or any(type(k) is not str for k in wert):
            raise ValueError("kodierte Abbildung ist kein Objekt")
        return {k: dekodieren(v) for k, v in wert.items()}
    if art == "Schicht":
        beleg = dekodieren(wert)
        bewertung = anbieter.zielsystem().faehigkeit("bewertung")
        if type(beleg) is not dict or set(beleg) != set(bewertung.schichtfelder()):
            raise ValueError("unvollstaendiger Schichtauftrag")
        return bewertung.schicht_aus_beleg(beleg)
    if art not in KONSTRUKTOREN:
        raise ValueError(f"unbekannter Auftragstyp: {art}")
    klasse = KONSTRUKTOREN[art]
    if type(wert) is not dict or set(wert) != {f.name for f in fields(klasse)}:
        raise ValueError(f"unvollstaendiger Feldumfang des Auftrags {art}")
    return klasse(**{k: dekodieren(v) for k, v in wert.items()})


def beobachte(art, aufruf):
    """EINEN nativen QA-Aufruf beobachten; erst nach voller Rueckkehr liefern."""
    funktion = FUNKTIONEN[art]
    parameter = tuple(inspect.signature(funktion).parameters)
    aufnahmen = []

    def profil(frame, ereignis, arg):
        if ereignis == "call" and frame.f_code is funktion.__code__:
            aufnahmen.append(kodieren({k: frame.f_locals[k] for k in parameter}))

    vorher = sys.getprofile()
    try:
        sys.setprofile(profil)
        ergebnis = aufruf()
    finally:
        sys.setprofile(vorher)
    if len(aufnahmen) != 1:
        raise ValueError(f"nativer Aufruf erzeugte {len(aufnahmen)} statt genau eines QA-Auftrags")
    return aufnahmen[0], ergebnis


def rechenargumente(art, kodiert):
    """Jedes native Argument explizit; neue Parameter brauchen einen Anschluss."""
    daten = dekodieren(kodiert)
    if type(daten) is not dict or set(daten) != set(inspect.signature(FUNKTIONEN[art]).parameters):
        raise ValueError("unvollstaendiger nativer QA-Aufruf")
    return daten
