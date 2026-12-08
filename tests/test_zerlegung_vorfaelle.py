"""Lokale Vorfälle gegen unveränderte Messwerte und geordnete Zustände.

Knoten: klv, bu
"""
from dataclasses import replace
import pytest
from rechner_pipeline.kern import (zerlege, Kernperiode, Kernvorgang, KLV_DEFAULT,
                                  Rechenkern, erhoehungs_scheibe)
from rechner_pipeline.kern.vorgangsfolge import vorgang
from tests.zerlegung_helfer import anfang, messfaelle, stand_aus, vorgang_aus


def test_abnahmefaelle_lokale_reserven_und_leistungen():
    arten=set()
    for f in messfaelle()['vorfaelle']:
        z=zerlege(f['id'],stand_aus(f['stand']),Kernperiode.vorfall(f['monat']),
                  vorgang=vorgang_aus(f['vorgang']))
        arten.add((z.produkt,z.vorgang))
        for key,ist in {'V_vor':z.V0,'V_nach':z.V1,'H':z.H,'C_ak':z.C_AK,'J':z.J}.items():
            assert ist == pytest.approx(f['soll'][key],abs=1e-6,rel=0),(f['id'],key)
        assert z.betraege.P==z.betraege.R==0
        assert z.J == pytest.approx(z.V1-z.V0+z.H+z.C_AK,abs=1e-6,rel=0)
    assert {('klv',a) for a in ('ABL','TOD','STO','PEX','ERH','RED','TKU')} <= arten
    assert {('bu',a) for a in ('INV','REA','TOD','ABL')} <= arten


def test_mehrfache_vorgaenge_folgekosten_und_bausteine():
    s=anfang(KLV_DEFAULT)
    sk=Rechenkern(erhoehungs_scheibe(KLV_DEFAULT,2,5000,gamma1_uebernehmen=False))
    z=zerlege('kette',s,Kernperiode.vorfall(24),vorgang=Kernvorgang('ERH',erhoehung=sk))
    s=z.zustand_nach
    assert {k.baustein for k in z.vorfallkomponenten if k.baustein>=0}=={0,2}
    for a,art,f in [(5,'RED',.8),(7,'TKU',.7),(10,'RED',.9)]:
        v=vorgang(a,f,'teilkuendigung' if art=='TKU' else 'prospektiv')
        z=zerlege('kette',s,Kernperiode.vorfall(12*a),vorgang=Kernvorgang(art,reduktion=v))
        s=z.zustand_nach
        assert sum(k.V_vor for k in z.vorfallkomponenten)==pytest.approx(z.V0,abs=1e-6,rel=0)
    for a in (10,19,20,29):
        z=zerlege('kette',s,Kernperiode(12*a,12*(a+1)))
        q=z.betraege
        assert z.V1-z.V0==pytest.approx(q.S+q.Z,abs=1e-6,rel=0)
        if a>=KLV_DEFAULT.t:
            assert q.P==0 and q.C>0
    s=s.nach_pex(12)
    z=zerlege('pex',s,Kernperiode.vorfall(252),vorgang=Kernvorgang('TKU',reduktion=vorgang(21,.5,'teilkuendigung')))
    assert z.zustand_nach.beitragsfrei and z.H>0
    z=zerlege('pex',z.zustand_nach,Kernperiode(252,264))
    assert z.betraege.P==0 and z.betraege.C>0


def test_statuswechsel_vor_neuer_rate_und_eigener_ablaufabschnitt():
    s=anfang(KLV_DEFAULT)
    v=zerlege('pex',s,Kernperiode.vorfall(120),vorgang=Kernvorgang('PEX'))
    q=zerlege('pex',v.zustand_nach,Kernperiode(120,132))
    assert q.betraege.P==0
    q=zerlege('ablauf',s,Kernperiode(348,360))
    v=zerlege('ablauf',q.zustand_nach,Kernperiode.vorfall(360),vorgang=Kernvorgang('ABL'))
    assert q.betraege.Hn==0 and q.V1==v.V0 and v.H==100000


def _aufgezaehlte_vorfallmengen(funktion):
    """Statische Ratsche nur für die Mitgliedschaftswachen an v.art.

    Die Vergleichsmengen kommen aus ausgeführten Produktfällen, nicht aus
    einer zweiten Liste von Ereigniscodes im Test.
    """
    import ast
    import inspect

    baum=ast.parse(inspect.getsource(funktion))
    stellen=sorted((n for n in ast.walk(baum)
                    if isinstance(n,ast.Compare)
                    and isinstance(n.left,ast.Attribute)
                    and isinstance(n.left.value,ast.Name)
                    and n.left.value.id in ('v','vorgang') and n.left.attr=='art'
                    and isinstance(n.ops[0],(ast.In,ast.NotIn))
                    and isinstance(n.comparators[0],(ast.Tuple,ast.List,ast.Set))),
                   key=lambda n:n.lineno)
    return [set(ast.literal_eval(n.comparators[0])) for n in stellen]


@pytest.fixture(scope='module')
def gemessene_vorfallmengen():
    """Das vorhandene Ereignisvokabular wird gegen echte Dispatches geprüft.

    Fehlende Zusatzdaten dürfen eine Art nicht versehentlich als unbekannt
    klassifizieren: Die eingefrorenen positiven Messfälle liefern diese Daten.
    """
    from rechner_pipeline.kern import BUStand
    from rechner_pipeline.kern.produkte import klv_zerlegung, bu_zerlegung
    from rechner_pipeline.kern.produkte.bu import BU, BU_BEISPIEL
    from rechner_pipeline.models.bestand import EREIGNIS_VALUES

    proben={'klv':[],'bu':[]}
    soll={'klv':set(),'bu':set()}
    for f in messfaelle()['vorfaelle']:
        p=f['stand']['produkt'];s=stand_aus(f['stand']);v=vorgang_aus(f['vorgang'])
        soll[p].add(v.art)
        proben[p].append((s,f['monat'],v))
        proben[p].extend((s,f['monat'],Kernvorgang(art)) for art in EREIGNIS_VALUES)
        if p=='bu':
            proben[p].extend((s,12*s.mp.n,Kernvorgang(art)) for art in EREIGNIS_VALUES)
    # Der Zugang ist ein eigener, bereits numerisch abgenommener Abschnitt.
    proben['klv'].append((anfang(KLV_DEFAULT),0,Kernvorgang('ZUG')))
    proben['bu'].append((BUStand(BU_BEISPIEL,'aktiv'),0,Kernvorgang('ZUG')))
    erfolgreich={'klv':[],'bu':[]}
    for p,faelle in proben.items():
        for s,m,v in faelle:
            try:
                if p=='klv':
                    _,nach,komponenten=klv_zerlegung.vorfall(s,m,v)
                else:
                    _,nach,k=bu_zerlegung.vorfall(s,m,v,BU(s.mp))
                    komponenten=(k,)
            except ValueError:
                continue
            erfolgreich[p].append((s,m,v,nach,komponenten))
        assert soll[p] <= {v.art for _,_,v,_,_ in erfolgreich[p]}
    return erfolgreich


def test_klv_vorfallaufzaehlungen_folgen_dem_produktverhalten(gemessene_vorfallmengen):
    from rechner_pipeline.kern.produkte import klv_zerlegung

    faelle=gemessene_vorfallmengen['klv']
    erwartet=[
        {v.art for _,_,v,nach,_ in faelle if nach is None},
        {v.art for _,_,v,_,_ in faelle if v.reduktion is not None},
        {v.art for _,_,v,_,kk in faelle if any(k.baustein>=0 and k.H>0 for k in kk)},
        {v.art for _,_,v,_,kk in faelle if any(k.baustein<0 for k in kk)},
    ]
    assert all(erwartet), 'Jede Verhaltensklasse braucht eine Positivkontrolle'
    assert _aufgezaehlte_vorfallmengen(klv_zerlegung.vorfall)==erwartet


def test_bu_terminalaufzaehlung_folgt_dem_produktverhalten(gemessene_vorfallmengen):
    from rechner_pipeline.kern.produkte import bu_zerlegung
    from rechner_pipeline.kern.produkte.bu import TOT

    faelle=gemessene_vorfallmengen['bu']
    # Ein terminaler Code gilt für jeden lebenden Ausgangszustand. Eine
    # versehentlich terminale REA nur im aktiven Zustand darf nicht in einer
    # Vereinigungsmenge verschwinden. Der Ablauf wird in beiden Zuständen
    # am tatsächlichen Endmonat positiv ausgeführt.
    je_zustand={s.zustand:{v.art for ss,_,v,nach,_ in faelle
                          if ss.zustand==s.zustand and nach.zustand==TOT}
                for s,_,_,_,_ in faelle}
    assert all(je_zustand.values())
    erwartet=set.intersection(*je_zustand.values())
    assert erwartet
    assert all(menge==erwartet for menge in je_zustand.values())
    assert _aufgezaehlte_vorfallmengen(bu_zerlegung.vorfall)==[erwartet]


def test_zusatzdatenwache_deckt_die_gemessenen_produktvorgaenge(gemessene_vorfallmengen):
    erwartet={v.art for _,_,v,_,_ in gemessene_vorfallmengen['klv'] if v.reduktion is not None}
    assert erwartet
    assert _aufgezaehlte_vorfallmengen(zerlege)==[erwartet]
    # Auch die öffentliche Naht muss jeden erfolgreichen Produktfall tragen.
    for faelle in gemessene_vorfallmengen.values():
        for s,m,v,nach,kk in faelle:
            z=zerlege('ratsche',s,Kernperiode.vorfall(m),vorgang=v)
            assert z.H==sum(k.H for k in kk)
            assert (z.zustand_nach is None)==(nach is None)


@pytest.mark.parametrize('rest', range(1, 12))
def test_jede_vorfallart_verweigert_jeden_unterjaehrigen_monatsrest(rest, gemessene_vorfallmengen):
    """Arten aus positiv ausgeführten Fällen, einschließlich Zugang und Ablauf.

    Am nächsten Jahrestag des gleichen Zustands rechnen die Positivfälle.
    Die Probe selbst bleibt innerhalb der Laufzeit, damit weder Ablauf-
    noch Anfangsgrenze einen fehlenden Gittertest verdecken kann.
    """
    from rechner_pipeline.kern import Zerlegungsfehler

    for faelle in gemessene_vorfallmengen.values():
        for s, m, v, _, _ in faelle:
            monat = min(m, 12*(s.grund_mp.n if hasattr(s, 'grund_mp') else s.mp.n)-12)+rest
            with pytest.raises(Zerlegungsfehler, match='Jahrestagsgitter'):
                zerlege('gitter', s, Kernperiode.vorfall(monat), vorgang=v)


def test_die_vorhandene_vorgangsfolge_prueft_doppelte_herabsetzungen():
    """Folgenregeln bleiben in der vorhandenen Vorgangsfolge.

    Ein lokaler Zustand enthält keine vollständige Ereignishistorie.
    Der öffentliche Vertrag muss diese Zuständigkeit sichtbar nennen.
    """
    from rechner_pipeline.kern.vorgangsfolge import Vorgangsfolge, VorgangsfolgeFehler

    red = vorgang(5, .8, 'mit_abzug')
    kern = Rechenkern(replace(KLV_DEFAULT, x=31, sex='F', n=21, t=14,
                             sum_insured=76543, zw=2))
    folge = Vorgangsfolge(kern, [], [red], stoab_je_baustein=False,
                         tku_umfang='alle_bausteine')
    assert folge.stand_am(60).bausteine[0].beitragsfaktor == pytest.approx(.8)
    with pytest.raises(VorgangsfolgeFehler, match='zwei Vorgaenge RED am Jahrestag'):
        Vorgangsfolge(kern, [], [red, red], stoab_je_baustein=False,
                      tku_umfang='alle_bausteine')
    assert 'Vorgangsfolge' in zerlege.__doc__
    assert 'Aufrufer' in zerlege.__doc__


def test_eingangsarten_sind_genau_die_erfolgreich_ausgefuehrten_vorfallarten(gemessene_vorfallmengen):
    """Die frühe Artprüfung darf weder einen Code verschlucken noch erfinden."""
    from rechner_pipeline.kern.zerlegung_eingaben import _KLV_ARTEN, _BU_ARTEN

    for produkt, erlaubt in [('klv', _KLV_ARTEN), ('bu', _BU_ARTEN)]:
        ausgefuehrt = {v.art for _, _, v, _, _ in gemessene_vorfallmengen[produkt]}
        assert erlaubt == ausgefuehrt
