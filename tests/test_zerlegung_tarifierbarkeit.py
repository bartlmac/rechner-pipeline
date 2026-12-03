"""Abgeleitete Tarifgrößen und Tafeldomänen vor jedem Zustandszweig.

Knoten: klv, bu
"""
from dataclasses import fields, replace
from math import copysign, isfinite, nextafter, inf
from pathlib import Path
import random
import re
import tomllib

import pytest

from rechner_pipeline.kern import (
    BUStand, KLV_DEFAULT, Kernperiode, Kernvorgang, Zerlegungsfehler, zerlege,
)
from rechner_pipeline.kern.produkte.bu import BU, BU_BEISPIEL
from tests.zerlegung_helfer import anfang


def _endlich(z):
    werte = [z.V0, z.V1, z.H, z.C_AK, z.J]
    for betrag in (z.betraege, *(g.betraege for g in z.jahresanker)):
        werte.extend(getattr(betrag, f.name) for f in fields(betrag))
    for g in z.jahresanker:
        werte.extend((g.anker.V0, g.anker.V1_vor_auszahlung, g.anker.V1_nach_auszahlung))
        for k in g.anker.komponenten:
            werte.extend((k.V0, k.V1_vor_auszahlung, k.V1_nach_auszahlung))
            werte.extend(getattr(k.betraege, f.name) for f in fields(k.betraege))
    for k in z.vorfallkomponenten:
        werte.extend((k.V_vor, k.V_nach, k.H, k.C_AK, k.J))
    assert all(isfinite(w) for w in werte)


@pytest.mark.parametrize('beta1', [1.1, 1e100, 1e308])
@pytest.mark.parametrize('art', ['intervall', 'beitragsende', 'PEX', 'ABL', 'ZUG'])
def test_klv_tarifbeitrag_einschliesslich_negativer_null_vor_jedem_zweig(beta1, art):
    gut = anfang(KLV_DEFAULT)
    schlecht = anfang(replace(KLV_DEFAULT, beta1=beta1))
    if beta1 == 1e308:
        assert schlecht.bausteine[0].kern.gross_premium_rate() == 0
        assert copysign(1, schlecht.bausteine[0].kern.gross_premium_rate()) < 0
    # Ein PEX-Zustand wird hier aus dem gültigen Producer erzeugt und nur
    # sein Tarif ersetzt, damit keine Bewertung vor der öffentlichen Naht liegt.
    if art == 'PEX':
        gut = gut.nach_pex(1)
        schlecht = replace(gut, grund_mp=schlecht.grund_mp,
                           bausteine=(replace(gut.bausteine[0], kern=schlecht.bausteine[0].kern),))
    monat = 360 if art == 'ABL' else 0 if art == 'ZUG' else 300 if art == 'beitragsende' else 24
    p = Kernperiode.vorfall(monat) if art in ('ABL', 'ZUG') else Kernperiode(monat, monat+12)
    v = Kernvorgang(art) if art in ('ABL', 'ZUG') else None
    _endlich(zerlege('gut', gut, p, vorgang=v))
    with pytest.raises(Zerlegungsfehler, match='beta1|Beitrag'):
        zerlege('nicht_tarifierbar', schlecht, p, vorgang=v)


@pytest.mark.parametrize('status', ['aktiv', 'bu', 'tot'])
@pytest.mark.parametrize('feld,wert', [('zuschlag', 1e308), ('bu_rente', 1e308)])
def test_bu_alle_tarifgroessen_vor_jedem_status(feld, wert, status):
    mp = replace(BU_BEISPIEL, **{feld: wert})
    # Der negative, feldgültige Zins vergrößert den Leistungsbarwert so,
    # dass die Multiplikation mit der Extremrente sicher überläuft.
    if feld == 'bu_rente':
        mp = replace(mp, zins=-.5)
    b = BU(mp)
    assert not all(isfinite(w) for w in b.scalars().values())
    for modell in (BU_BEISPIEL, mp):
        stand = BUStand(modell, status, 12 if status == 'bu' else None)
        for p, v in ((Kernperiode(24,36), None),
                     (Kernperiode(360,360, 'vor_vorgang', 'nach_vorgang'), Kernvorgang('ABL'))):
            if modell == BU_BEISPIEL:
                if status != 'tot' or v is None:
                    _endlich(zerlege('gut', stand, p, vorgang=v))
            else:
                with pytest.raises(Zerlegungsfehler, match='Beitrag|Barwert|bu_rente|zuschlag'):
                    zerlege('nicht_tarifierbar', stand, p, vorgang=v)


def test_tarifierbarkeit_ist_unabhaengig_von_summe_und_aktuellem_zahlbeitrag():
    k = anfang(KLV_DEFAULT).bausteine[0].kern
    alpha_grenze = (1-KLV_DEFAULT.beta1)*k.axn_k(KLV_DEFAULT.x, KLV_DEFAULT.t)/KLV_DEFAULT.t
    for vs in (0., 1., KLV_DEFAULT.sum_insured):
        gut = anfang(replace(KLV_DEFAULT, sum_insured=vs, alpha=nextafter(alpha_grenze, -inf)))
        _endlich(zerlege('gut', gut, Kernperiode(24,36)))
        schlecht = anfang(replace(KLV_DEFAULT, sum_insured=vs, alpha=nextafter(alpha_grenze, inf)))
        assert schlecht.bausteine[0].kern.gross_premium_rate() < 0
        with pytest.raises(Zerlegungsfehler, match='alpha|Beitrag'):
            zerlege('negativer_satz', schlecht, Kernperiode.vorfall(0), vorgang=Kernvorgang('ZUG'))
    s = anfang(replace(KLV_DEFAULT, ratzu_zw12=1e308)).nach_pex(1)
    assert not isfinite(s.bausteine[0].kern.gross_payable_premium())
    with pytest.raises(Zerlegungsfehler, match='Beitrag|BZB|ratzu'):
        zerlege('nicht_darstellbarer_zahlbeitrag', s, Kernperiode(24,36))


@pytest.mark.parametrize('beitragsfrei', [False, True])
def test_auch_die_jaehrliche_summe_endlicher_raten_muss_tarifierbar_sein(beitragsfrei):
    for fee in (1e303, 1e308, 1.79e308):
        s = anfang(replace(KLV_DEFAULT, policy_fee=fee))
        assert isfinite(s.bausteine[0].kern.gross_payable_premium())
        stand = s.nach_pex(1) if beitragsfrei else s
        if fee != 1.79e308:
            _endlich(zerlege('hohe_gueltige_stueckkosten', stand, Kernperiode(24,36)))
        else:
            with pytest.raises(Zerlegungsfehler, match='Zahlbeitrag|Beitragssoll|policy_fee'):
                zerlege('jaehrliches_soll_ueberlaeuft', stand, Kernperiode(24,36))


@pytest.mark.parametrize('pfad', ['intervall', 'PEX', 'ABL', 'ERH'])
def test_vertragsweites_beitragssoll_ist_vor_jedem_zweig_endlich(pfad):
    from rechner_pipeline.kern import Rechenkern, erhoehungs_scheibe
    for fee in (1e303, 8e307, 1e308):
        mp = replace(KLV_DEFAULT, policy_fee=fee)
        s = anfang(mp)
        k = Rechenkern(erhoehungs_scheibe(mp, 5, 5000, gamma1_uebernehmen=False))
        assert isfinite(s.bausteine[0].kern.gross_payable_premium()*mp.zw)
        assert isfinite(k.gross_payable_premium()*k.mp.zw)
        if pfad == 'ERH':
            p, v = Kernperiode.vorfall(60), Kernvorgang('ERH', erhoehung=k)
        else:
            s = s.nach_erhoehung(5, k)
            if pfad == 'PEX':
                s = s.nach_pex(7)
            p = Kernperiode.vorfall(360) if pfad == 'ABL' else Kernperiode(84,96)
            v = Kernvorgang('ABL') if pfad == 'ABL' else None
        if fee != 1e308:
            _endlich(zerlege('hohes_gueltiges_gesamtbeitragssoll', s, p, vorgang=v))
        else:
            with pytest.raises(Zerlegungsfehler, match='Beitragssoll|Zahlbeitrag|policy_fee'):
                zerlege('ueberlaufendes_gesamtbeitragssoll', s, p, vorgang=v)


@pytest.mark.parametrize('gamma1,mit_red', [(1e307, True), (1e306, True), (1e307, False)])
def test_gesamtbeitrag_kommt_aus_fortgefuehrten_beitragskernen(gamma1, mit_red):
    """Tarif-/Endlichkeitskontrolle, keine Genauigkeitsabnahme extremer Kosten."""
    from rechner_pipeline.kern import Rechenkern, erhoehungs_scheibe
    from rechner_pipeline.kern.vorgangsfolge import Vorgangsfolge, vorgang
    mp = replace(KLV_DEFAULT, x=35, n=12, t=12, zillmer_dauer=1,
                 sum_insured=5, policy_fee=0, alpha=0, beta1=0,
                 gamma1=gamma1, gamma2=0, gamma3=0, zins=0, zw=1)
    grund = Rechenkern(mp)
    scheiben = [(e, Rechenkern(erhoehungs_scheibe(mp, e, 5, gamma1_uebernehmen=True)))
                for e in range(1,4)]
    folge = Vorgangsfolge(grund, scheiben,
                         [vorgang(e,.5,'prospektiv') for e in range(1,4)] if mit_red else [],
                         stoab_je_baustein=False, tku_umfang='alle_bausteine')
    stand = folge.stand_am(36)
    actual = sum(k.gross_payable_premium()*k.mp.zw for _,k in stand.beitragskerne(36))
    proben = [(stand, Kernperiode(36,48), None),
              (folge.stand_vor(3,'ERH'), Kernperiode.vorfall(36),
               Kernvorgang('ERH', erhoehung=scheiben[-1][1]))]
    if not mit_red:
        assert not isfinite(actual)
        for s,p,v in proben:
            with pytest.raises(Zerlegungsfehler, match='Beitragssoll|Bruttobeitrag'):
                zerlege('wirklich_zu_gross', s, p, vorgang=v)
        return
    assert [b.beitragsfaktor for b in stand.bausteine] == [.125,.25,.5,1.]
    assert actual == pytest.approx((.125+.25+.5+1)*5*gamma1, rel=1e-14)
    for a in range(12):
        s = folge.stand_am(12*a)
        assert isfinite(sum(k.gross_annual_premium() for _,k in s.beitragskerne(12*a)))
        _endlich(zerlege('endliche_producerfolge', s, Kernperiode(12*a,12*(a+1))))
    for s,p,v in proben:
        _endlich(zerlege('fortgefuehrte_beitraege', s, p, vorgang=v))


@pytest.mark.parametrize('dauer', ['n', 't', 'zillmer_dauer'])
def test_tafelendalter_jeder_benutzten_dauer_vor_bewertung(dauer, monkeypatch):
    # Aus KLV._gross_premium_rate, _net_premium_rate, verlaufszeile und
    # Zahlungspfad.paesse: Endalter n, t, zd, auch am Renten-Endanker.
    from rechner_pipeline.kern.produkte import klv_zerlegung
    gut = replace(KLV_DEFAULT, n=5, t=4, zillmer_dauer=5)
    werte = {dauer: 78}
    if dauer == 't':
        werte['n'] = 78
    _endlich(zerlege('letztes_alter', anfang(replace(gut, **werte)), Kernperiode(0,12)))
    werte[dauer] = 79
    if dauer == 't':
        werte['n'] = 79
    def keine_bewertung(*args):
        pytest.fail('Tafeldomäne wurde erst nach Beginn der Bewertung geprüft')
    monkeypatch.setattr(klv_zerlegung, 'jahreskomponenten', keine_bewertung)
    with pytest.raises(Zerlegungsfehler, match=dauer):
        zerlege('erstes_ungueltiges_alter', anfang(replace(gut, **werte)), Kernperiode(0,12))


def test_lebende_anker_sind_lokal_und_umfassen_den_rechten_jahrestag(monkeypatch):
    from rechner_pipeline.kern.produkte import klv_zerlegung
    # DAV1994_T ist ab Alter 101 erschöpft. Ein Endalter darüber
    # verbietet keinen frühen lebenden Anker eines Zahlungsreihenbarwerts.
    stand = anfang(replace(KLV_DEFAULT, x=90, n=12, t=8))
    _endlich(zerlege('frueher_anker', stand, Kernperiode(0,12)))
    _endlich(zerlege('letzter_lebender_anker', stand, Kernperiode(108,120)))
    def keine_bewertung(*args):
        pytest.fail('Erschöpfter rechter Anker erst in der Bewertung erkannt')
    monkeypatch.setattr(klv_zerlegung, 'jahreskomponenten', keine_bewertung)
    with pytest.raises(Zerlegungsfehler, match='tafel|Alter'):
        zerlege('angebrochenes_jahr', stand, Kernperiode(120,121))


def test_scheiben_und_erhoehung_haben_eigene_zillmergrenzen():
    from rechner_pipeline.kern import Rechenkern, erhoehungs_scheibe
    grund = replace(KLV_DEFAULT, n=5, t=4, zillmer_dauer=5)
    s = anfang(grund)
    # x'=47, zd=76 erreicht 123; 77 erreicht 124. Nicht mit x=45 prüfen.
    gut = Rechenkern(replace(erhoehungs_scheibe(grund, 2, 5000, gamma1_uebernehmen=False), zillmer_dauer=76))
    schlecht = Rechenkern(replace(gut.mp, zillmer_dauer=77))
    _endlich(zerlege('gut', s, Kernperiode.vorfall(24), vorgang=Kernvorgang('ERH', erhoehung=gut)))
    for stand, v, p in ((s, Kernvorgang('ERH', erhoehung=schlecht), Kernperiode.vorfall(24)),
                        (s.nach_erhoehung(2, schlecht), None, Kernperiode(24,36))):
        with pytest.raises(Zerlegungsfehler, match='zillmer_dauer'):
            zerlege('scheibenalter', stand, p, vorgang=v)


@pytest.mark.parametrize('fehler', [IndexError, OverflowError, ZeroDivisionError])
@pytest.mark.parametrize('produkt', ['klv', 'bu'])
def test_bewertungsfehler_verlassen_die_oeffentliche_naht_nur_benannt(fehler, produkt, monkeypatch):
    from rechner_pipeline.kern.produkte import klv_zerlegung, bu_zerlegung
    modul = klv_zerlegung if produkt == 'klv' else bu_zerlegung
    stand = anfang(KLV_DEFAULT) if produkt == 'klv' else BUStand(BU_BEISPIEL, 'aktiv')
    _endlich(zerlege('gut', stand, Kernperiode(24,36)))
    def ausfall(*args):
        raise fehler('synthetischer Bewertungsausfall')
    monkeypatch.setattr(modul, 'jahreskomponenten', ausfall)
    with pytest.raises(Zerlegungsfehler, match='Bewertung|Jahreskomponenten|Tarif'):
        zerlege('ausfall', stand, Kernperiode(24,36))


def test_endliche_zufallseingaben_ergeben_nur_endliche_betraege_oder_benannte_fehler():
    """Reproduzierbare Mehrfeldangriffe, keine Vollständigkeitsbehauptung."""
    rng = random.Random(128_003)
    fehler, angenommen, verweigert = [], 0, 0
    for i in range(900):
        bu = i % 3 == 0
        basis = BU_BEISPIEL if bu else KLV_DEFAULT
        aenderung = {}
        for feld in rng.sample(list(fields(basis)), rng.randint(1, 4)):
            w = getattr(basis, feld.name)
            if type(w) is int:
                aenderung[feld.name] = rng.choice([-1, 0, 1, 4, 5, 30, 78, 79, 123, 124, 10**20])
            elif type(w) is float:
                aenderung[feld.name] = rng.choice([-10., -0., 0., 1e-300, .5, 1.1, 1e100, 1e308])
        # Konstruktion ist bewusst keine zu prüfende öffentliche Funktion.
        # zins=-1 wird nicht erzeugt; auch die ungültigen Werte sind endlich.
        mp = replace(basis, **aenderung)
        status = rng.choice(['aktiv', 'bu', 'tot'])
        stand = BUStand(mp, status, 12 if status == 'bu' else None) if bu else anfang(mp)
        monat = rng.choice([12, 24, 36])
        v = Kernvorgang('TOD') if i % 4 == 0 else None
        p = Kernperiode.vorfall(monat) if v else Kernperiode(monat, monat+12)
        try:
            z = zerlege(str(i), stand, p, vorgang=v)
            _endlich(z)
            angenommen += 1
        except Zerlegungsfehler as exc:
            if not re.search(r'zustand|periode|vorgang|Beitrag|Barwert|Tarif|Zerlegungs(?:betrag|wert)', str(exc)):
                fehler.append((i, aenderung, str(exc)))
            verweigert += 1
        except Exception as exc:
            fehler.append((i, aenderung, type(exc).__name__, str(exc)))
    assert angenommen > 0 and verweigert > 0
    assert not fehler, fehler


def test_generationen_beider_bestandskonfigurationen_und_echte_nullbeitraege():
    root = Path(__file__).resolve().parents[1]
    anzahl = 0
    for datei, beispiel in [('bestand_klv.toml', KLV_DEFAULT), ('bestand_bu.toml', BU_BEISPIEL)]:
        for g in tomllib.loads((root/'plv/configs'/datei).read_text())['generation']:
            daten = {f.name: g[f.name] for f in fields(beispiel) if f.name in g}
            for sex in ('M', 'F'):
                mp = replace(beispiel, sex=sex, **daten)
                if datei == 'bestand_bu.toml':
                    staende = [BUStand(mp, s, 12 if s == 'bu' else None) for s in ('aktiv','bu','tot')]
                else:
                    staende = [anfang(replace(mp, zw=zw)) for zw in (1,2,4,12)]
                    staende += [anfang(mp).nach_pex(1), anfang(replace(mp, sum_insured=0., policy_fee=0.))]
                for stand in staende:
                    _endlich(zerlege(g['name'], stand, Kernperiode(24,36)))
                    anzahl += 1
    assert anzahl == 120
    assert zerlege('beitragsende', anfang(KLV_DEFAULT), Kernperiode(300,312)).betraege.P == 0
    assert zerlege('beitragsfrei', anfang(KLV_DEFAULT).nach_pex(1), Kernperiode(24,36)).betraege.P == 0
