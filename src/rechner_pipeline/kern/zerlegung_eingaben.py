"""Geschlossener Feldvertrag und abgeleitete Tarifgrößen vor der Bewertung.

Die Feldschemas sind geschlossen: ein neues Datenfeld braucht eine Regel.
Bestehende Tafeldomänen und Vorgangswachen bleiben die fachlichen Prüfer.
Die gemeinsame Prüfung verspricht keine vollständige zustandsunabhängige
Tarifierbarkeit nicht darstellbarer Extremtarife. Diese Restgrenze und die
numerische Grenze bei extremen Größen sind am 03.12.2026 zugelassen;
Genauigkeit ist für darstellbare, realistische Größen zugesagt.
Knoten: klv, bu
"""
from dataclasses import fields
from math import copysign, isfinite

from rechner_pipeline.kern import tafeln
from rechner_pipeline.kern.beitragsreduktion import (
    VERFAHREN, _pruefe_eingaben, pruefe_vorgangsjahr,
)
from rechner_pipeline.kern.model_point import ModelPoint
from rechner_pipeline.kern.produkte.bu import BU, BUModelPoint
from rechner_pipeline.kern.produkte.klv import KLV
from rechner_pipeline.kern.rechenkern import Rechenkern, pruefe_scheibenjahre
from rechner_pipeline.kern.vorgangsfolge import Baustein, Vorgang, TKU_UMFAENGE, vorgang as baue_vorgang
from rechner_pipeline.kern.zerlegung_typen import (
    BUStand, KLVStand, Kernperiode, Kernvorgang, Zerlegungsfehler,
)

# Die Produktmengen werden gegen die positiv ausgeführten Dispatches geprüft.
_KLV_ARTEN = frozenset(('ZUG', 'TOD', 'STO', 'ABL', 'PEX', 'ERH', 'RED', 'TKU'))
_BU_ARTEN = frozenset(('ZUG', 'INV', 'REA', 'TOD', 'ABL'))


def _zahl(wert, name, minimum=0, maximum=None, *, ganz=False, offen=False):
    if type(wert) not in ((int,) if ganz else (int, float)):
        raise Zerlegungsfehler(f'{name}: falscher Zahlentyp')
    try:
        endlich = isfinite(wert)
    except OverflowError as exc:
        raise Zerlegungsfehler(f'{name}: außerhalb des darstellbaren Zahlenbereichs') from exc
    if not endlich:
        raise Zerlegungsfehler(f'Nicht endlicher Wert in {name}')
    if (wert <= minimum if offen else wert < minimum) or (maximum is not None and wert > maximum):
        raise Zerlegungsfehler(f'{name}: außerhalb des Wertebereichs')


def _text(wert, name, erlaubt=None):
    if not isinstance(wert, str) or not wert.strip() or (erlaubt is not None and wert not in erlaubt):
        raise Zerlegungsfehler(f'{name}: unbekannter oder leerer Wert')


def _felder(obj, typ, regeln, name):
    if not isinstance(obj, typ):
        raise Zerlegungsfehler(f'{name}: erwartet {typ.__name__}')
    namen = {f.name for f in fields(obj)}
    if namen != regeln.keys():
        raise Zerlegungsfehler(f'{name}: ungeprüfte Felder {sorted(namen ^ regeln.keys())}')
    for feld in fields(obj):
        regeln[feld.name](getattr(obj, feld.name), f'{name}.{feld.name}')


def _optional(regel):
    def pruefe(wert, name):
        if wert is not None:
            regel(wert, name)
    return pruefe


def _ganz(wert, name):
    _zahl(wert, name, ganz=True)


def _bool(wert, name):
    if type(wert) is not bool:
        raise Zerlegungsfehler(f'{name}: erwartet bool')


def _ohne_schicht(wert, name):
    if wert is not None:
        raise Zerlegungsfehler(f'{name}: Migration benötigt einen unterstützten Korrekturschichtvertrag')


def _kernpruefung(name, pruefung, *args):
    try:
        return pruefung(*args)
    except (ValueError, TypeError, IndexError, NotImplementedError, ArithmeticError) as exc:
        raise Zerlegungsfehler(f'{name}: {exc}') from exc


def _modell(mp, name, *, bu=False):
    regeln = dict(x=_ganz, sex=lambda w, n: _text(w, n, ('M', 'F')),
                  n=lambda w, n: _zahl(w, n, 1, ganz=True),
                  zins=lambda w, n: _zahl(w, n, -1, offen=True))
    if bu:
        regeln.update(bu_rente=lambda w, n: _zahl(w, n, offen=True), zuschlag=_zahl,
                      **{f: _text for f in ('tafel_aktiv', 'tafel_i', 'tafel_ri', 'tafel_ti')})
    else:
        regeln.update(t=lambda w, n: _zahl(w, n, 1, ganz=True),
                      sum_insured=_zahl, zw=lambda w, n: (_ganz(w, n), _text(str(w), n, ('1','2','4','12'))),
                      tafel=_text, min_alter_flex=_ganz, min_rlz_flex=_ganz,
                      zillmer_dauer=lambda w, n: _zahl(w, n, 1, ganz=True),
                      **{f: _zahl for f in ('alpha','beta1','gamma1','gamma2','gamma3','policy_fee',
                                           'stoab_satz','stoab_min','stoab_max',
                                           'ratzu_zw2','ratzu_zw4','ratzu_zw12')})
    _felder(mp, BUModelPoint if bu else ModelPoint, regeln, name)
    if not bu and mp.t > mp.n:
        raise Zerlegungsfehler(f'{name}.t: länger als n')
    if not bu and mp.stoab_min > mp.stoab_max:
        raise Zerlegungsfehler(f'{name}.stoab_min: größer als stoab_max')
    if bu:
        for feld in ('tafel_aktiv', 'tafel_i'):
            basis = _kernpruefung(f'{name}.{feld}', tafeln.basis, mp.sex, getattr(mp, feld))
            # BU liest qx/ix direkt. Die Erschöpfung einer bedingten
            # KLV-Sterbetafel ist hier keine zusätzliche Produktregel.
            _kernpruefung(f'{name}.x/n/{feld}', basis.qx_at, mp.x)
            _kernpruefung(f'{name}.x/n/{feld}', basis.qx_at, mp.x+mp.n-1)
        for feld in ('tafel_ri', 'tafel_ti'):
            tafel = _kernpruefung(f'{name}.{feld}', tafeln.select_tafel, getattr(mp, feld), mp.sex)
            dauer = _kernpruefung(f'{name}.{feld}', tafeln.select_max_dauer, getattr(mp, feld), mp.sex)
            # BU._verlauf -> Zustandsmodell._rueckwaerts liest jede
            # Select-Dauer an jedem Alter, unabhängig vom Startzustand.
            for alter in range(mp.x, mp.x+mp.n):
                for d in range(dauer+1):
                    if (alter, d) not in tafel:
                        raise Zerlegungsfehler(f'{name}.x/n/{feld}: Alter {alter}, Dauer {d} fehlt')
    else:
        basis = _kernpruefung(f'{name}.tafel', tafeln.basis, mp.sex, mp.tafel)
        # KLV-Beiträge: x+t und x+n; Verlaufszeile zusätzlich x+zd.
        # Die Restbarwerte ab x+a enden bei denselben Altern, höchstens
        # x+n. Der Erlebenspass mit Horizont n+1 liest noch q(x+n).
        for feld in ('t', 'n', 'zillmer_dauer'):
            _kernpruefung(f'{name}.x/{feld}/tafel', basis.pruefe_alter, mp.x, mp.x+getattr(mp, feld))


def _kern(kern, name):
    if not isinstance(kern, Rechenkern):
        raise Zerlegungsfehler(f'{name}: erwartet Rechenkern')
    _modell(getattr(kern, 'mp', None), f'{name}.mp')
    if not isinstance(getattr(kern, 'produkt', None), KLV):
        raise Zerlegungsfehler(f'{name}.produkt: erwartet KLV')
    _modell(getattr(kern.produkt, 'mp', None), f'{name}.produkt.mp')
    if kern.mp != kern.produkt.mp:
        raise Zerlegungsfehler(f'{name}.mp: Fassade und Produkt widersprechen sich')
    for feld in ('basis', 'bw'):
        wert = getattr(kern, feld, None)
        if wert is None or wert is not getattr(kern.produkt, feld, None):
            raise Zerlegungsfehler(f'{name}.{feld}: Fassade und Produkt widersprechen sich')


def _baustein(b, name):
    def abschnitte(werte, pfad):
        if not isinstance(werte, tuple) or not werte:
            raise Zerlegungsfehler(f'{pfad}: erwartet nicht leeres Tupel')
        letzter = -1
        for i, teil in enumerate(werte):
            n = f'{pfad}[{i}]'
            if not isinstance(teil, tuple) or len(teil) != 3:
                raise Zerlegungsfehler(f'{n}: erwartet (ab, c, q)')
            ab, c, q = teil
            _ganz(ab, n+'.ab'); _zahl(c, n+'.c', maximum=1); _zahl(q, n+'.q')
            if ab <= letzter or (i == 0 and ab != 0) or ab >= b.kern.mp.n:
                raise Zerlegungsfehler(f'{n}: ungeordnete oder unzulässige abschnitte')
            letzter = ab
    _felder(b, Baustein, dict(erh_jahr=_ganz, kern=_kern, vs=_zahl,
                             abschnitte=abschnitte, s_bfr=_optional(_zahl), zuschlag=_zahl), name)


def pruefe_eingaben(zustand, periode, vorgang):
    """Alle strukturellen und fachlichen Eingangsregeln vor jeder Bewertung."""
    _felder(periode, Kernperiode, dict(von_monat=_ganz, bis_monat=_ganz,
                                      phase_von=_text, phase_bis=_text), 'periode')
    _kernpruefung('periode.von_monat/bis_monat/phase_von/phase_bis', periode.__post_init__)
    bu = isinstance(zustand, BUStand)
    if bu:
        _felder(zustand, BUStand, dict(mp=lambda w, n: _modell(w, n, bu=True),
                                       zustand=lambda w, n: _text(w, n, ('aktiv','bu','tot')),
                                       bu_beginn_monat=_optional(_ganz)), 'zustand')
        _kernpruefung('zustand.zustand/bu_beginn_monat', zustand.__post_init__)
        if zustand.bu_beginn_monat is not None and zustand.bu_beginn_monat > 12*zustand.mp.n:
            raise Zerlegungsfehler('zustand.bu_beginn_monat: nach dem Ablauf')
    else:
        def bausteine(werte, name):
            if not isinstance(werte, tuple) or not werte:
                raise Zerlegungsfehler(f'{name}: erwartet nicht leeres Tupel')
            for i, b in enumerate(werte):
                _baustein(b, f'{name}[{i}]')
        _felder(zustand, KLVStand, dict(grund_mp=_modell, bausteine=bausteine,
                                        stoab_je_baustein=_bool,
                                        tku_umfang=lambda w, n: _text(w, n, TKU_UMFAENGE),
                                        pex_jahr=_optional(_ganz), schicht=_ohne_schicht), 'zustand')
        _kernpruefung('zustand.bausteine.erh_jahr', pruefe_scheibenjahre, zustand.grund_mp,
                      [(b.erh_jahr, b.kern) for b in zustand.bausteine[1:]])
        if zustand.pex_jahr is not None:
            _kernpruefung('zustand.pex_jahr', pruefe_vorgangsjahr, zustand.grund_mp, zustand.pex_jahr, 'PEX')
        if any((b.s_bfr is not None) != (zustand.pex_jahr is not None) for b in zustand.bausteine):
            raise Zerlegungsfehler('zustand.bausteine.s_bfr/pex_jahr: widersprüchlicher Beitragsfreistand')
    if vorgang is not None:
        _felder(vorgang, Kernvorgang, dict(art=_text, reduktion=_optional(
            lambda w, n: _felder(w, Vorgang, dict(jahr=_ganz, art=_text, anteil=_zahl,
                                                 verfahren=lambda w, n: _text(w, n, VERFAHREN)), n)),
            erhoehung=_optional(_kern)), 'vorgang')
        if vorgang.art not in (_BU_ARTEN if bu else _KLV_ARTEN):
            raise Zerlegungsfehler(f'vorgang.art: Nicht unterstützter Vorfall {vorgang.art!r}')
        if vorgang.reduktion is not None:
            if bu:
                raise Zerlegungsfehler('vorgang.reduktion: nur KLV unterstützt')
            r = vorgang.reduktion
            _kernpruefung('vorgang.reduktion.jahr/anteil/verfahren', _pruefe_eingaben,
                          zustand.grund_mp, r.jahr, r.anteil, r.verfahren)
            if r.art != baue_vorgang(r.jahr, r.anteil, r.verfahren).art:
                raise Zerlegungsfehler('vorgang.reduktion.art/verfahren: widersprüchliche Zuordnung')
            if r.art != vorgang.art or r.jahr != periode.von_monat//12:
                raise Zerlegungsfehler('vorgang.reduktion.art/jahr: passt nicht zum Vorfall')


def pruefe_ankeralter(zustand, periode):
    """Bedingte KLV-Anker getrennt von den tariflichen Endaltern prüfen.

    Die ganze Vertragsdauer ist ein Zahlungsreihenhorizont. Lebend sein
    müssen die hier tatsächlich bewerteten Anker, einschließlich des
    rechten Jahrestags eines nur angebrochenen Jahres.
    """
    if isinstance(zustand, KLVStand):
        links = periode.von_monat//12
        rechts = (periode.bis_monat+11)//12
        for i, b in enumerate(zustand.bausteine):
            name = f'periode.von_monat/bis_monat, zustand.bausteine[{i}].kern.mp.x/n/tafel'
            for jahr in (links-b.erh_jahr, rechts-b.erh_jahr):
                _kernpruefung(name, b.kern.basis.pruefe_alter, b.kern.mp.x+jahr)


def pruefe_tarifierbarkeit(zustand, vorgang):
    """Vorhandene Tarifgrößen prüfen, mit zugelassener Extremtarifgrenze.

    Bedingte Größen können erst im benötigten Zustand nicht darstellbar werden;
    die gemeinsame Vorprüfung verspricht keine zustandsunabhängige Vollprüfung
    (zugelassene Restgrenze vom 03.12.2026).
    """
    # Erst nach sämtlichen Feldprüfungen folgen die aufgeführten Tarifgrößen.
    # Auch ein beendeter Zustand muss diese Prüfungen bestehen. Bedingte
    # Extremgrößen können erst bei ihrer späteren Verwendung verweigert werden.
    if isinstance(zustand, BUStand):
        b = _kernpruefung('zustand.mp.tafel_aktiv/tafel_i/tafel_ri/tafel_ti', BU, zustand.mp)
        name = 'zustand.mp.x/n/bu_rente/zins/zuschlag/tafel_aktiv/tafel_i/tafel_ri/tafel_ti'
        for groesse, funktion in (('Prämienbarwert', b.praemienbarwert),
                                  ('Leistungsbarwert', b.leistungsbarwert),
                                  ('Nettobeitragssatz', b.netto_rate)):
            _zahl(_kernpruefung(name+': '+groesse, funktion), name+': '+groesse, offen=True)
        # scalars bildet auch den absoluten Leistungsbarwert, Netto- und
        # Bruttobeitrag. Kein Status darf ihre Nichtdarstellbarkeit verdecken.
        for groesse, wert in _kernpruefung(name+': Tarifgrößen', b.scalars).items():
            _zahl(wert, name+': '+groesse)
        return b
    _klv_tarif(KLV(zustand.grund_mp), 'zustand.grund_mp')
    kerne = [(f'zustand.bausteine[{i}].kern', b.kern) for i, b in enumerate(zustand.bausteine)]
    if vorgang is not None and vorgang.erhoehung is not None:
        kerne.append(('vorgang.erhoehung', vorgang.erhoehung))
    # grund_mp ist eine Tarifreferenz, kein zusätzlicher Baustein.
    # Auch ein beigefügter ERH-Kern gehört zum vorgeschlagenen Gesamttarif.
    for name, kern in kerne:
        _klv_tarif(kern, name)
    # Die ursprünglichen Tarife bleiben geprüft, doch das Vertragssoll
    # trägt die fortgeführten Beiträge nach RED. Nach PEX bewahrt der
    # Baustein diesen Tarifpfad, auch wenn gerade keine Zahlung anfällt.
    beitraege = [_klv_tarif(b.beitragskern(), f'zustand.bausteine[{i}].beitragskern')
                for i, b in enumerate(zustand.bausteine)]
    if vorgang is not None and vorgang.erhoehung is not None:
        beitraege.append(_klv_tarif(vorgang.erhoehung, 'vorgang.erhoehung'))
    for i, groesse in enumerate(('Bruttobeitrag', 'jährliches Beitragssoll')):
        _zahl(sum(p[i] for p in beitraege),
              'zustand.bausteine/vorgang.erhoehung: gesamter '+groesse)
    return None


def _klv_tarif(kern, name):
    """Aufgeführte KLV-Tarifgrößen prüfen, ohne Vollzusage für Extremtarife."""
    mp = kern.mp
    bezug = name+'.mp.alpha/beta1/gamma1/gamma2/sum_insured/policy_fee/zw/zins/ratzu_zw2/ratzu_zw4/ratzu_zw12/t/n'
    for feld in ('n', 't', 'zillmer_dauer'):
        groesse = name+f'.mp.x/{feld}/zins: Rentenbarwert'
        _zahl(_kernpruefung(groesse, kern.bw.axn_k, mp.x, getattr(mp, feld), 1), groesse, offen=True)
    groesse = name+'.mp.x/n/zins: Leistungsbarwert'
    _zahl(_kernpruefung(groesse, kern.bw.endowment_benefit_pv, mp.x, mp.n), groesse)
    for groesse, funktion in (('Bruttobeitragssatz', kern.gross_premium_rate),
                              ('Nettobeitragssatz', kern.net_premium_rate),
                              ('Bruttobeitrag', kern.gross_annual_premium),
                              ('Zahlbeitrag', kern.gross_payable_premium)):
        wert = _kernpruefung(bezug+': '+groesse, funktion)
        _zahl(wert, bezug+': '+groesse)
        # Ein negatives Vorzeichen des Satzes bleibt bei Überlauf als
        # -0.0 erhalten. Die VS-Skalierung darf es nicht verstecken.
        # Echte Nullsummen, Nullbeiträge und beitragsfreie Zeiten bleiben.
        if groesse.endswith('satz') and copysign(1, wert) < 0:
            raise Zerlegungsfehler(bezug+': '+groesse+' mit negativem Vorzeichen')
    # Dieselbe Annualisierung wie in KLV-Jahreskomponenten: keine
    # neue Beitragsformel. Eine endliche Rate kann jährlich überlaufen.
    jahressoll = _kernpruefung(bezug+': jährliches Beitragssoll', kern.gross_payable_premium)*mp.zw
    _zahl(jahressoll, bezug+': jährliches Beitragssoll')
    return kern.gross_annual_premium(), jahressoll
