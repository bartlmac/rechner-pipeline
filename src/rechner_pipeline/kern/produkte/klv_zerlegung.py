"""Tarifliche KLV-Zerlegung auf den bestehenden Zahlungspfaden.

Kosten und Risiko werden vor der Identitätskontrolle bestimmt. Insbesondere
bleiben die Folgekosten nach Beitragsende und die Stückkosten erhalten.
Knoten: klv
"""
from rechner_pipeline.kern.zerlegung_typen import (
    Betraege, Jahreskomponente, KLVStand, Kernvorgang, Vorfallkomponente,
    Zerlegungsfehler,
)


def pruefe(stand: KLVStand, monat: int) -> None:
    if not stand.bausteine or stand.bausteine[0].erh_jahr != 0:
        raise Zerlegungsfehler("zustand.bausteine: KLVStand ohne Grundversicherung")
    if stand.schicht is not None or any(b.zuschlag != 0 for b in stand.bausteine):
        raise Zerlegungsfehler("zustand.schicht/bausteine.zuschlag: Migration benötigt einen unterstützten Korrekturschichtvertrag")
    if not 0 <= monat <= 12*stand.grund_mp.n:
        raise Zerlegungsfehler("KLV-Periode außerhalb der Vertragslaufzeit")
    if stand.pex_jahr is not None and monat < 12*stand.pex_jahr:
        raise Zerlegungsfehler("zustand.pex_jahr: KLVStand enthält eine spätere Beitragsfreistellung")
    if len({b.erh_jahr for b in stand.bausteine}) != len(stand.bausteine):
        raise Zerlegungsfehler("zustand.bausteine.erh_jahr: Doppelte Erhöhungsjahre im KLVStand")
    for b in stand.bausteine:
        if b.erh_jahr + b.kern.mp.n != stand.grund_mp.n:
            raise Zerlegungsfehler("zustand.bausteine.kern.mp.n: Bausteine mit verschiedenen Ablaufzeitpunkten nicht unterstützt")
        if monat < 12*(b.erh_jahr + b.abschnitte[-1][0]):
            raise Zerlegungsfehler("zustand.bausteine.erh_jahr/abschnitte: KLVStand enthält spätere Vorgänge oder Bausteine")


def jahreskomponenten(stand: KLVStand, a: int) -> tuple[Jahreskomponente, ...]:
    out = []
    for b in stand.bestehend(12*a):
        k, m = b.kern, b.kern.mp
        j = a-b.erh_jahr
        if stand.beitragsfrei:
            s = b.s_bfr
            v0, v1 = s*b.satz_bfr(12*j), s*b.satz_bfr(12*(j+1))
            p, c, h = 0.0, m.gamma3*s, s
        else:
            pfad = b.pfad()
            cf = pfad.beitrag[j] if j < m.t else 0.0
            cp, q = pfad.profil_bpfl(m)[j], pfad.profil_bfr(m)[j]
            p = b.beitragskern().gross_payable_premium()*m.zw if j < m.t else 0.0
            c = (p-cf*k.gross_annual_premium()
                 + cf*(m.beta1*k.gross_annual_premium()+m.gamma1*m.sum_insured)
                 + m.sum_insured*(m.gamma2*(cp-cf)+m.gamma3*q))
            v0 = b.monatsreserve(12*j).drx_bpfl
            v1 = b.monatsreserve(12*(j+1)).drx_bpfl
            h = m.sum_insured*pfad.leistung[j]
        r = k.basis.qx_at(m.x+j)*(h-v1)
        z = m.zins*(v0+p-c)
        hn = h if j+1 == m.n else 0.0
        out.append(Jahreskomponente(b.erh_jahr, v0, v1, v1-hn,
                                    Betraege(p, p-c-r, r, c, z, 0.0, hn)))
    return tuple(out)


def vorfall(stand: KLVStand, monat: int, v: Kernvorgang):
    a = monat//12
    if v.art == "ZUG":
        if monat != 0 or len(stand.bausteine) != 1 or stand.beitragsfrei:
            raise Zerlegungsfehler("Zugang verlangt den ursprünglichen Stand in Monat null")
        nach, vor = stand, None
        cak = sum(b.kern.mp.alpha*b.kern.mp.t*b.kern.gross_annual_premium()
                  for b in stand.bausteine)
        return vor, nach, (Vorfallkomponente(0, 0.0, stand.werte(0)["deckungskapital"], 0.0, cak),)
    if monat == 0:
        raise Zerlegungsfehler("Vorfall vor dem ersten Jahrestag nicht unterstützt")
    if a == stand.grund_mp.n and v.art != "ABL":
        raise Zerlegungsfehler("Am Ablaufzeitpunkt ist nur ABL unterstützt")
    h = cak = 0.0
    if v.art in ("TOD", "STO", "ABL"):
        if v.art == "ABL" and a != stand.grund_mp.n:
            raise Zerlegungsfehler("ABL nur am Ablaufzeitpunkt zulässig")
        h = stand.rkw(a) if v.art == "STO" else stand.leistung()
        nach, after = None, 0.0
    elif v.art == "PEX":
        nach = stand.nach_pex(a)
        after = nach.werte(monat)["deckungskapital"]
    elif v.art == "ERH":
        if v.erhoehung is None:
            raise Zerlegungsfehler("ERH verlangt einen Erhöhungskern")
        if any(b.erh_jahr == a for b in stand.bausteine):
            raise Zerlegungsfehler("Doppelte Erhöhung am selben Jahrestag")
        m = v.erhoehung.mp
        if m.n+a != stand.grund_mp.n or m.x != stand.grund_mp.x+a:
            raise Zerlegungsfehler("Erhöhungskern passt nicht zum Vertragszeitpunkt")
        nach = stand.nach_erhoehung(a, v.erhoehung)
        after = nach.werte(monat)["deckungskapital"]
        cak = m.alpha*m.t*v.erhoehung.gross_annual_premium()
    elif v.art in ("RED", "TKU"):
        if v.reduktion is None or v.reduktion.art != v.art or v.reduktion.jahr != a:
            raise Zerlegungsfehler("Reduktionsvorgang passt nicht zu Art und Zeitpunkt")
        nach, ergebnis = stand.nach_vorgang(v.reduktion)
        after = nach.werte(monat)["deckungskapital"]
        h = max(0.0, ergebnis.auszahlung) if v.art == "TKU" else 0.0
    else:
        raise Zerlegungsfehler(f"Nicht unterstützter KLV-Vorfall {v.art!r}")
    # Einzelreserven kommen aus denselben Bausteinen wie die Jahresanker.
    # Ein vertragsweiter Rückkauf lässt sich wegen der gemeinsamen
    # Abzugsgrenzen nicht als Summe fiktiver Einzelrückkäufe darstellen.
    def reserve_je(s):
        if s is None:
            return {}
        return {b.erh_jahr: ((b.s_bfr*b.satz_bfr(monat-12*b.erh_jahr))
                            if s.beitragsfrei else b.monatsreserve(monat-12*b.erh_jahr).drx_bpfl)
                for b in s.bestehend(monat)}
    alt, neu = reserve_je(stand), reserve_je(nach)
    komponenten = []
    for jahr in sorted(alt.keys() | neu.keys()):
        zahlung = 0.0
        if v.art in ("TOD", "ABL"):
            teil = next(b for b in stand.bausteine if b.erh_jahr == jahr)
            zahlung = teil.s_bfr if stand.beitragsfrei else teil.vs
        komponenten.append(Vorfallkomponente(
            jahr, alt.get(jahr, 0.0), neu.get(jahr, 0.0), zahlung,
            cak if v.art == "ERH" and jahr == a else 0.0))
    if v.art in ("STO", "TKU"):
        komponenten.append(Vorfallkomponente(-1, 0.0, 0.0, h, 0.0))
    return stand, nach, tuple(komponenten)
