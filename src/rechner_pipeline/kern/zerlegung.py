"""Öffentliche Zerlegung eines Zustands, ohne Kalender oder Zustandsrekonstruktion.

Ein Intervall bleibt im gelieferten Stand. Vorfälle sind eigene Abschnitte;
ihr Nachzustand stammt ausschließlich aus den vorhandenen Kernanschlüssen.
Knoten: klv, bu
"""
from dataclasses import replace

from rechner_pipeline.kern.produkte import klv_zerlegung, bu_zerlegung
from rechner_pipeline.kern.zerlegung_eingaben import (
    pruefe_eingaben, pruefe_ankeralter, pruefe_tarifierbarkeit, _kernpruefung,
)
from rechner_pipeline.kern.zerlegung_typen import (
    BUStand, KLVStand, Kernperiode, Kernvorgang, Zerlegung, Zerlegungsfehler,
    Betraege, Zeitpunkt, Jahresanker, Gewichtung, NACH_ABLAUFLEISTUNG,
)


def zerlege(vertrag_id: str, zustand: KLVStand | BUStand,
            periode: Kernperiode, *, vorgang: Kernvorgang | None = None) -> Zerlegung:
    """Tarifliche Jahresanker und ihre additive Zuordnung zum Monatsintervall.

    ``vor_vorgaengen_vor_rate`` am Ablauf enthält die Reserve VOR Auszahlung.
    Die Endphase ``nach_ablaufleistung`` schließt stattdessen Hn ein. Wer einen
    eigenen ABL-Abschnitt anschließt, benutzt die erste Variante; damit zählt
    die Endleistung genau einmal. Jahresanker enthalten beide Reservephasen.

    Für KLV lässt der Aufrufer die gesamte Folge durch die vorhandene Vorgangsfolge
    prüfen, einschließlich Reihenfolge und doppelter RED am selben Jahrestag.
    zerlege bewertet den gelieferten Zustand und den einzelnen lokalen Vorfall;
    aus lokalen Zuständen rekonstruiert es keine Ereignishistorie. Verbindlich gilt
    die Aufrufvorbedingung vom 03.12.2026: Allein die Vorgangsfolge prüft die Abfolge; der Aufrufer
    übergibt deren Zustände unverändert. Das ist eine Aufrufvorbedingung.

    Bei nicht darstellbaren Extremtarifen ist die verbleibende zustandsabhängige
    Tarifierbarkeit als Grenze zugelassen (03.12.2026). Genauigkeit ist für
    darstellbare, realistische Größen zugesagt; Auslöschung und Unterlauf bei
    extremen Größen unterliegen der zugelassenen numerischen Grenze. Eine neue
    Präzisionsregel oder universelle relative Genauigkeit ist nicht zugesagt.
    """
    try:
        if not isinstance(vertrag_id, str) or not vertrag_id.strip():
            raise Zerlegungsfehler("vertrag_id muss eine nicht leere Zeichenfolge sein")
        if not isinstance(periode, Kernperiode):
            raise Zerlegungsfehler("periode muss eine Kernperiode sein")
        if not isinstance(zustand, (KLVStand, BUStand)):
            raise Zerlegungsfehler("zustand: Unbekanntes Produkt oder nicht unterstützter Zustand")
        pruefe_eingaben(zustand, periode, vorgang)
        klv = isinstance(zustand, KLVStand)
        produkt = "klv" if klv else "bu"
        modul = klv_zerlegung if klv else bu_zerlegung
        m0, m1 = periode.von_monat, periode.bis_monat
        _kernpruefung('periode.von_monat', modul.pruefe, zustand, m0)
        _kernpruefung('periode.bis_monat', modul.pruefe, zustand, m1)
        pruefe_ankeralter(zustand, periode)
        mp = zustand.grund_mp if klv else zustand.mp
        n = 12*mp.n
        if m0 != m1:
            if vorgang is not None:
                raise Zerlegungsfehler("vorgang: Vorgang benötigt einen eigenen Abschnitt ohne Zeitdauer")
            if periode.phase_bis == NACH_ABLAUFLEISTUNG and (not klv or m1 != n):
                raise Zerlegungsfehler("periode.phase_bis: nach_ablaufleistung nur am KLV-Ablauf unterstützt")
        def reserve(monat):
            return (zustand.werte(monat)["deckungskapital"] if klv
                    else bu_zerlegung.reserve(b, zustand, monat))
        if m0 == m1:
            if not isinstance(vorgang, Kernvorgang):
                raise Zerlegungsfehler("Ein Vorfallabschnitt verlangt einen Kernvorgang")
            if m0 % 12:
                raise Zerlegungsfehler("Vorfälle nur auf dem Jahrestagsgitter unterstützt")
            if (vorgang.erhoehung is not None and (not klv or vorgang.art != "ERH")) or (
                vorgang.reduktion is not None and (not klv or vorgang.art not in ("RED", "TKU"))
            ):
                raise Zerlegungsfehler("vorgang.erhoehung/reduktion: Unpassende Zusatzdaten des Kernvorgangs")
            b = pruefe_tarifierbarkeit(zustand, vorgang)
            if klv:
                vor, nach, komponenten = _kernpruefung(
                    'vorgang.art/erhoehung/reduktion, periode.von_monat',
                    modul.vorfall, zustand, m0, vorgang)
            else:
                vor, nach, komp = _kernpruefung(
                    'vorgang.art, zustand.zustand/bu_beginn_monat, periode.von_monat',
                    modul.vorfall, zustand, m0, vorgang, b)
                komponenten = (komp,)
            return Zerlegung(vertrag_id, produkt, periode, vor, nach,
                             Zeitpunkt(m0, periode.phase_von), Zeitpunkt(m1, periode.phase_bis),
                             sum(k.V_vor for k in komponenten), sum(k.V_nach for k in komponenten),
                             (), Betraege(), "lokaler_vorfall", komponenten, vorgang.art)
        b = pruefe_tarifierbarkeit(zustand, vorgang)
        gewichte = []
        total = Betraege()
        for a in range(m0//12, (m1-1)//12+1):
            if klv:
                komponenten = modul.jahreskomponenten(zustand, a)
            else:
                komponenten = modul.jahreskomponenten(zustand, a, b)
            anker = Jahresanker(
                a, Zeitpunkt(12*a, "nach_vorgaengen_vor_rate"),
                Zeitpunkt(12*(a+1), "vor_auszahlung_vor_folgerate"),
                Zeitpunkt(12*(a+1), "nach_auszahlung_vor_folgerate"),
                Zeitpunkt(12*a, "vorschuessig_nach_statuswechsel"),
                Zeitpunkt(12*(a+1), "nachschuessig_vor_folgerate"), komponenten)
            def gewicht(monat):
                if monat >= 12*(a+1):
                    return 1.0
                return max(0, monat-12*a)/12.0 if klv else 0.0
            w0, w1 = gewicht(m0), gewicht(m1)
            werte = anker.betraege.gewichtet(w1-w0)
            # Die Ablaufzahlung ist eine Punktzahlung. Ihre Jahresgröße wird
            # nicht monatsanteilig ausgezahlt, auch nicht im letzten Jahr.
            hn = (anker.betraege.Hn if m1 == n and periode.phase_bis == NACH_ABLAUFLEISTUNG
                  and a+1 == mp.n else 0.0)
            werte = replace(werte, Hn=hn)
            total += werte
            gewichte.append(Gewichtung(anker, w0, w1, werte))
        return Zerlegung(vertrag_id, produkt, periode, zustand,
                         None if periode.phase_bis == NACH_ABLAUFLEISTUNG else zustand,
                         Zeitpunkt(m0, periode.phase_von), Zeitpunkt(m1, periode.phase_bis),
                         reserve(m0), reserve(m1)-total.Hn, tuple(gewichte), total,
                         "lineare_monatsmischung" if klv else "jahreszeile")
    except Zerlegungsfehler:
        raise
    except (ArithmeticError, LookupError, ValueError, TypeError, NotImplementedError) as exc:
        # Die letzte Grenze erfasst zusätzlich alle Reserve-, Komponenten-
        # und Aggregationswege; kein arithmetischer Ersatzwert entsteht.
        raise Zerlegungsfehler(f'Bewertung von Tarif/Barwert/Reserve/Zerlegungsbetrag: {exc}') from exc
