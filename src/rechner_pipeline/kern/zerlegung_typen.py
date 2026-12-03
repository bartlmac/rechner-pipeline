"""Zeit- und Ergebnisvertrag der tariflichen Beitragszerlegung.

Relative Monate halten Kalenderabgrenzung aus der Mathematik heraus. Der
KLVStand ist exakt der vorhandene Vertragsstand, kein weiterer Verlauf.
Knoten: klv, bu
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from math import isfinite

from rechner_pipeline.kern.produkte.bu import BUModelPoint
from rechner_pipeline.kern.rechenkern import Rechenkern
from rechner_pipeline.kern.vorgangsfolge import Vertragsstand, Vorgang

KLVStand = Vertragsstand
NACH_VORGAENGEN_VOR_RATE = "nach_vorgaengen_vor_rate"
VOR_VORGAENGEN_VOR_RATE = "vor_vorgaengen_vor_rate"
NACH_ABLAUFLEISTUNG = "nach_ablaufleistung"
VOR_VORGANG = "vor_vorgang"
NACH_VORGANG = "nach_vorgang"


class Zerlegungsfehler(ValueError):
    """Nicht belegte Zustände und Zeitregeln werden nicht ergänzt."""


def _endlich(*werte: float) -> None:
    if not all(isfinite(x) for x in werte):
        raise Zerlegungsfehler("Nicht endlicher Zerlegungswert")


def ganzer_monat(wert: int, name: str) -> None:
    if type(wert) is not int or wert < 0:
        raise Zerlegungsfehler(f"{name} muss ein nicht negativer ganzer Vertragsmonat sein")


@dataclass(frozen=True)
class Kernperiode:
    von_monat: int
    bis_monat: int
    phase_von: str = NACH_VORGAENGEN_VOR_RATE
    phase_bis: str = VOR_VORGAENGEN_VOR_RATE

    def __post_init__(self):
        ganzer_monat(self.von_monat, "von_monat")
        ganzer_monat(self.bis_monat, "bis_monat")
        if self.bis_monat < self.von_monat:
            raise Zerlegungsfehler("Periode läuft rückwärts")
        erwartet = ((VOR_VORGANG, NACH_VORGANG) if self.von_monat == self.bis_monat
                    else (NACH_VORGAENGEN_VOR_RATE, self.phase_bis))
        if (self.phase_von, self.phase_bis) != erwartet or (
            self.von_monat != self.bis_monat and self.phase_bis not in
            (VOR_VORGAENGEN_VOR_RATE, NACH_ABLAUFLEISTUNG)
        ):
            raise Zerlegungsfehler("Nicht unterstützte Randphasen der Kernperiode")

    @classmethod
    def vorfall(cls, monat: int) -> Kernperiode:
        return cls(monat, monat, VOR_VORGANG, NACH_VORGANG)


@dataclass(frozen=True)
class BUStand:
    mp: BUModelPoint
    zustand: str
    bu_beginn_monat: int | None = None

    def __post_init__(self):
        if not isinstance(self.mp, BUModelPoint):
            raise Zerlegungsfehler("BUStand verlangt einen BUModelPoint")
        if self.zustand not in ("aktiv", "bu", "tot"):
            raise Zerlegungsfehler(f"Unbekannter BU-Zustand {self.zustand!r}")
        if self.zustand == "bu":
            ganzer_monat(self.bu_beginn_monat, "bu_beginn_monat")
            if self.bu_beginn_monat < 12 or self.bu_beginn_monat % 12:
                raise Zerlegungsfehler("BU-Beginn muss auf einem Jahrestag ab Monat 12 liegen")
        elif self.bu_beginn_monat is not None:
            raise Zerlegungsfehler("BU-Beginn nur im Zustand bu zulässig")

    def dauer(self, monat: int) -> int:
        ganzer_monat(monat, "Bewertungsmonat")
        if self.zustand != "bu":
            return 0
        if monat < self.bu_beginn_monat:
            raise Zerlegungsfehler("Bewertungsmonat liegt vor dem BU-Beginn")
        return (monat - self.bu_beginn_monat) // 12


@dataclass(frozen=True)
class Kernvorgang:
    art: str
    reduktion: Vorgang | None = None
    erhoehung: Rechenkern | None = None


@dataclass(frozen=True)
class Betraege:
    P: float = 0.0
    S: float = 0.0
    R: float = 0.0
    C: float = 0.0
    Z: float = 0.0
    Hv: float = 0.0
    Hn: float = 0.0

    def __post_init__(self):
        if not all(isfinite(getattr(self, f.name)) for f in fields(self)):
            raise Zerlegungsfehler("Nicht endlicher Zerlegungsbetrag")

    def gewichtet(self, gewicht: float) -> Betraege:
        return Betraege(**{f.name: getattr(self, f.name)*gewicht for f in fields(self)})

    def __add__(self, andere: Betraege) -> Betraege:
        return Betraege(**{f.name: getattr(self, f.name)+getattr(andere, f.name)
                         for f in fields(self)})


@dataclass(frozen=True)
class Zeitpunkt:
    monat: int
    phase: str


@dataclass(frozen=True)
class Jahreskomponente:
    baustein: int
    V0: float
    V1_vor_auszahlung: float
    V1_nach_auszahlung: float
    betraege: Betraege


@dataclass(frozen=True)
class Jahresanker:
    jahr: int
    reserve_anfang: Zeitpunkt
    reserve_ende_vor_auszahlung: Zeitpunkt
    reserve_ende_nach_auszahlung: Zeitpunkt
    leistung_vorschuessig: Zeitpunkt
    leistung_nachschuessig: Zeitpunkt
    komponenten: tuple[Jahreskomponente, ...]

    @property
    def betraege(self) -> Betraege:
        return sum((k.betraege for k in self.komponenten), Betraege())

    @property
    def V0(self) -> float:
        return sum(k.V0 for k in self.komponenten)

    @property
    def V1_vor_auszahlung(self) -> float:
        return sum(k.V1_vor_auszahlung for k in self.komponenten)

    @property
    def V1_nach_auszahlung(self) -> float:
        return sum(k.V1_nach_auszahlung for k in self.komponenten)


@dataclass(frozen=True)
class Gewichtung:
    anker: Jahresanker
    gewicht_von: float
    gewicht_bis: float
    betraege: Betraege


@dataclass(frozen=True)
class Vorfallkomponente:
    """Baustein nach Erhöhungsjahr; -1 bezeichnet die gemeinsame Auszahlung.

    Gemeinsame Stornoabzugsgrenzen begründen eine eigene Vertragsposition,
    statt einzelne Rückkäufe vorzutäuschen, deren Summe fachlich falsch wäre.
    """

    baustein: int
    V_vor: float
    V_nach: float
    H: float
    C_AK: float

    def __post_init__(self):
        _endlich(self.V_vor, self.V_nach, self.H, self.C_AK, self.J)

    @property
    def J(self) -> float:
        return self.V_nach-self.V_vor+self.H+self.C_AK


@dataclass(frozen=True)
class Zerlegung:
    vertrag_id: str
    produkt: str
    periode: Kernperiode
    zustand_vor: KLVStand | BUStand | None
    zustand_nach: KLVStand | BUStand | None
    reserve_anfang: Zeitpunkt
    reserve_ende: Zeitpunkt
    V0: float
    V1: float
    jahresanker: tuple[Gewichtung, ...]
    betraege: Betraege
    bewertungsregel: str
    vorfallkomponenten: tuple[Vorfallkomponente, ...] = ()
    vorgang: str | None = None

    def __post_init__(self):
        _endlich(self.V0, self.V1, self.H, self.C_AK, self.J)

    @property
    def H(self) -> float:
        return sum(k.H for k in self.vorfallkomponenten)

    @property
    def C_AK(self) -> float:
        return sum(k.C_AK for k in self.vorfallkomponenten)

    @property
    def J(self) -> float:
        return sum(k.J for k in self.vorfallkomponenten)
