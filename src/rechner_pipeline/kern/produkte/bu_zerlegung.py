"""BU-Zerlegung auf dem Semi-Markov-Rückgrat, mit exakter Phasendauer.

Nur der Tafelzugriff kappt Select-Dauern. Die laufende BU-Phase wird weder
zurückgesetzt noch durch eine hypothetische neue Invalidisierung ersetzt.
Knoten: bu
"""
from rechner_pipeline.kern.produkte.bu import BU, AKTIV, BU_ZUSTAND, TOT
from rechner_pipeline.kern.zerlegung_typen import (
    BUStand, Betraege, Jahreskomponente, Vorfallkomponente, Zerlegungsfehler,
)


def pruefe(stand: BUStand, monat: int) -> None:
    if monat > 12*stand.mp.n:
        raise Zerlegungsfehler("BU-Periode außerhalb der Vertragslaufzeit")
    try:
        stand.dauer(monat)
    except Zerlegungsfehler as exc:
        raise Zerlegungsfehler(f"zustand.bu_beginn_monat: {exc}") from exc


def reserve(b: BU, stand: BUStand, monat: int) -> float:
    a = monat//12
    if stand.zustand == TOT:
        return 0.0
    return (b.reserve_aktiv(a) if stand.zustand == AKTIV
            else b.reserve_bu(a, stand.dauer(12*a)))


def jahreskomponenten(stand: BUStand, a: int, b: BU) -> tuple[Jahreskomponente, ...]:
    d = stand.dauer(12*a)
    v0, v1 = reserve(b, stand, 12*a), reserve(b, stand, 12*(a+1))
    p = b.bruttobeitrag() if stand.zustand == AKTIV else 0.0
    c = p-b.nettobeitrag() if stand.zustand == AKTIV else 0.0
    hv = b.mp.bu_rente if stand.zustand == BU_ZUSTAND else 0.0
    verteilung = b.modell.verteilung(stand.zustand, b.mp.x+a, 1,
                                    start_dauer=min(d, b.modell.max_dauer))
    def folgereserve(s, dauer):
        if s == TOT:
            return 0.0
        return b.reserve_aktiv(a+1) if s == AKTIV else b.reserve_bu(a+1, dauer)
    r = sum(w*(folgereserve(s, dauer)-v1) for (s, dauer), w in verteilung.items())
    z = b.mp.zins*(v0+p-c-hv)
    return (Jahreskomponente(0, v0, v1, v1, Betraege(p, p-c-r, r, c, z, hv, 0.0)),)


def vorfall(stand: BUStand, monat: int, v, b: BU):
    if v.art == "ZUG":
        if monat != 0 or stand.zustand != AKTIV:
            raise Zerlegungsfehler("BU-Zugang verlangt aktiv in Monat null")
        return None, stand, Vorfallkomponente(0, 0.0, b.reserve_aktiv(0), 0.0, 0.0)
    if monat == 0 or stand.zustand == TOT:
        raise Zerlegungsfehler("BU-Vorfall verlangt einen lebenden Stand ab Jahrestag eins")
    if monat == 12*stand.mp.n and v.art != "ABL":
        raise Zerlegungsfehler("Am Ablaufzeitpunkt ist nur ABL unterstützt")
    if v.art == "INV" and stand.zustand == AKTIV:
        nach = BUStand(stand.mp, BU_ZUSTAND, monat)
    elif v.art == "REA" and stand.zustand == BU_ZUSTAND:
        nach = BUStand(stand.mp, AKTIV)
    elif v.art in ("TOD", "ABL"):
        if v.art == "ABL" and monat != 12*stand.mp.n:
            raise Zerlegungsfehler("ABL nur am Ablaufzeitpunkt zulässig")
        nach = BUStand(stand.mp, TOT)
    else:
        raise Zerlegungsfehler(f"Nicht unterstützter BU-Vorfall {v.art!r} in {stand.zustand}")
    before = reserve(b, stand, monat)
    return stand, nach, Vorfallkomponente(0, before, reserve(b, nach, monat), 0.0, 0.0)
