"""Probe des Cashflow-Systems der PLV (ADR-033).

Kein Rechenwerk: Die Funktion summiert eine Beitragsspalte je Jahr, ohne
Zins und ohne Sterblichkeit. Sie liest ihre Eingabe nur und importiert
nichts aus anderen Schichten (tests/test_landeplatz_cashflow.py).

Knoten: system/cashflow
"""

from fractions import Fraction
from math import fsum, isfinite
from pathlib import Path
from typing import Dict

import pandas as pd


def _ganzes_jahr(wert, spalte: str) -> int:
    """Ein Jahr als int; Wahrheitswerte und Bruchjahre brechen ab."""
    meldung = f"Spalte {spalte!r} hat einen Wert, der kein ganzes Jahr ist: {wert!r}"
    if pd.api.types.is_bool(wert):
        raise ValueError(meldung)
    try:
        ganz = int(wert)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(meldung) from None
    if not isinstance(wert, str) and wert != ganz:
        raise ValueError(meldung)
    return ganz


def _gleitsumme(werte) -> float:
    """Die Eingabereihenfolge darf keinen bloßen Zwischenüberlauf erzeugen.

    Bei einem Überlauf von fsum wird aus den exakten binären Einzelwerten
    rational summiert. Ein nicht darstellbarer Endwert bleibt ein Fehler.
    """
    try:
        return fsum(float(w) for w in werte)
    except OverflowError:
        return float(sum((Fraction(float(w)) for w in werte), Fraction()))


def beitragsreihe(pfad: Path, *, jahr: str, beitrag: str) -> Dict[int, float]:
    """Summe der Spalte ``beitrag`` je vorkommendem Jahr, aufsteigend.

    Die Spaltennamen nennt der Aufrufer; die Probe legt kein Format fest.
    Identische Namen für beide Spalten sind zulässig.
    Eine fehlende Spalte bricht beim Lesen ab. Leere Werte in einer der beiden
    Spalten, eine nicht numerische oder nicht endliche Beitragsspalte und
    ein Jahr, das keine ganze Zahl ist, brechen hier ab. Das Jahr wird vor der Gruppierung in int
    umgewandelt. Gleitkommazahlen werden vor der Addition auf die
    Rückgabepräzision verbreitert; Ganzzahlen werden ohne feste Wortbreite
    summiert und erst anschließend in den Rückgabetyp umgewandelt.
    """
    tabelle = pd.read_parquet(pfad, columns=list(dict.fromkeys((jahr, beitrag))))
    for spalte in (jahr, beitrag):
        if tabelle[spalte].isna().any():
            raise ValueError(f"Spalte {spalte!r} hat leere Werte")
    werte = tabelle[beitrag]
    if not pd.api.types.is_numeric_dtype(werte) or pd.api.types.is_bool_dtype(werte):
        raise ValueError(f"Spalte {beitrag!r} ist nicht numerisch ({werte.dtype})")
    if not all(isfinite(w) for w in werte):
        raise ValueError(f"Spalte {beitrag!r} hat nicht endliche Werte")
    jahre = pd.Series([_ganzes_jahr(j, jahr) for j in tabelle[jahr]], index=tabelle.index)
    ganzzahlig = pd.api.types.is_integer_dtype(werte)
    return {
        int(j): float(sum(int(w) for w in gruppe)) if ganzzahlig else _gleitsumme(gruppe)
        for j, gruppe in werte.groupby(jahre, sort=True)
    }
