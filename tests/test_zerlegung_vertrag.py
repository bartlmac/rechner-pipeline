"""Phasen, Additivität und harte Fehler der öffentlichen Zerlegung.

Knoten: klv, bu
"""
from dataclasses import asdict, replace
import json
import pytest
from rechner_pipeline.kern import (zerlege, Kernperiode, Kernvorgang, KLV_DEFAULT,
                                  BUStand, KLVStand, Zerlegungsfehler)
from rechner_pipeline.kern.produkte.bu import BU_BEISPIEL
from rechner_pipeline.kern.zerlegung_typen import NACH_ABLAUFLEISTUNG
from tests.zerlegung_helfer import anfang


@pytest.mark.parametrize('bu',[False,True])
def test_teilperioden_additiv_und_deterministisch(bu):
    s=BUStand(BU_BEISPIEL,'bu',12) if bu else anfang(KLV_DEFAULT)
    ganze=zerlege('s',s,Kernperiode(241,267))
    teile=[zerlege('s',s,Kernperiode(a,b)) for a,b in [(241,245),(245,252),(252,264),(264,267)]]
    for key in ('P','S','R','C','Z','Hv','Hn'):
        assert sum(getattr(t.betraege,key) for t in teile)==pytest.approx(getattr(ganze.betraege,key),abs=1e-6,rel=0)
    assert sum(t.V1-t.V0 for t in teile)==pytest.approx(ganze.V1-ganze.V0,abs=1e-6,rel=0)
    assert json.dumps(asdict(ganze.betraege),sort_keys=True)==json.dumps(asdict(zerlege('s',s,Kernperiode(241,267)).betraege),sort_keys=True)
    if bu:
        assert teile[0].V0==teile[0].V1
        assert teile[0].betraege.Hv==0
        assert teile[1].betraege.Hv==12000


def test_ablauf_punktzahlung_und_komponenten():
    s=anfang(KLV_DEFAULT)
    a=zerlege('s',s,Kernperiode(348,355))
    b=zerlege('s',s,Kernperiode(355,360,phase_bis=NACH_ABLAUFLEISTUNG))
    g=zerlege('s',s,Kernperiode(348,360,phase_bis=NACH_ABLAUFLEISTUNG))
    assert a.betraege.Hn==0 and b.betraege.Hn==g.betraege.Hn==100000
    for key in ('P','S','R','C','Z','Hv','Hn'):
        assert getattr(a.betraege,key)+getattr(b.betraege,key)==pytest.approx(getattr(g.betraege,key),abs=1e-6,rel=0)
    assert b.zustand_nach is None
    assert a.V1==b.V0
    assert a.V1-a.V0==pytest.approx(a.betraege.S+a.betraege.Z,abs=1e-6,rel=0)


@pytest.mark.parametrize('args,match',[
    ((1,0),'rückwärts'),((-1,12),'ganzer'),((0.5,12),'ganzer'),((False,12),'ganzer'),
    ((0,0),'Randphasen'),((0,12,'unbekannt'),'Randphasen'),
])
def test_periode_scheitert(args,match):
    with pytest.raises(Zerlegungsfehler,match=match): Kernperiode(*args)


@pytest.mark.parametrize('zustand,beginn,match',[
    ('fremd',None,'Unbekannter'),('bu',None,'ganzer'),('bu',0,'BU-Beginn'),
    ('bu',13,'BU-Beginn'),('aktiv',12,'nur im Zustand'),('tot',12,'nur im Zustand')])
def test_bu_zustand_scheitert(zustand,beginn,match):
    with pytest.raises(Zerlegungsfehler,match=match): BUStand(BU_BEISPIEL,zustand,beginn)


def test_fehlende_und_unterstuetzte_vorfaelle():
    s=anfang(KLV_DEFAULT)
    for art in ('INV','REA','RENTE','MIG','fremd'):
        with pytest.raises(Zerlegungsfehler,match='Nicht unterstützt'):
            zerlege('s',s,Kernperiode.vorfall(120),vorgang=Kernvorgang(art))
    with pytest.raises(Zerlegungsfehler,match='einen Kernvorgang'):
        zerlege('s',s,Kernperiode.vorfall(120))
    with pytest.raises(Zerlegungsfehler,match='eigenen Abschnitt'):
        zerlege('s',s,Kernperiode(120,132),vorgang=Kernvorgang('TOD'))
    with pytest.raises(Zerlegungsfehler,match='Jahrestagsgitter'):
        zerlege('s',s,Kernperiode.vorfall(121),vorgang=Kernvorgang('TOD'))
    with pytest.raises(Zerlegungsfehler,match='Erhöhungskern'):
        zerlege('s',s,Kernperiode.vorfall(120),vorgang=Kernvorgang('ERH'))
    with pytest.raises(Zerlegungsfehler,match='Reduktionsvorgang'):
        zerlege('s',s,Kernperiode.vorfall(120),vorgang=Kernvorgang('RED'))
    with pytest.raises(Zerlegungsfehler,match='Ablaufzeitpunkt'):
        zerlege('s',s,Kernperiode.vorfall(120),vorgang=Kernvorgang('ABL'))


def test_unbekanntes_und_migration_scheitern():
    s=anfang(KLV_DEFAULT)
    with pytest.raises(Zerlegungsfehler,match='Unbekanntes Produkt'):
        zerlege('s',object(),Kernperiode(0,12))
    with pytest.raises(Zerlegungsfehler,match='vertrag_id'):
        zerlege('',s,Kernperiode(0,12))
    with pytest.raises(Zerlegungsfehler,match='Kernperiode'):
        zerlege('s',s,None)
    with pytest.raises(Zerlegungsfehler,match='Korrekturschichtvertrag'):
        zerlege('s',replace(s,schicht=(object(),0)),Kernperiode(0,12))
    with pytest.raises(Zerlegungsfehler,match='Korrekturschichtvertrag'):
        zerlege('s',replace(s,bausteine=(replace(s.bausteine[0],zuschlag=1),)),Kernperiode(0,12))
    with pytest.raises(Zerlegungsfehler,match='spätere Beitragsfreistellung'):
        zerlege('s',s.nach_pex(5),Kernperiode(0,12))
    with pytest.raises(Zerlegungsfehler,match='Vertragslaufzeit'):
        zerlege('s',s,Kernperiode(348,361))
    with pytest.raises(Zerlegungsfehler,match='vor dem BU-Beginn'):
        zerlege('s',BUStand(BU_BEISPIEL,'bu',120),Kernperiode(108,120))
    with pytest.raises(Zerlegungsfehler,match='nur am KLV-Ablauf'):
        zerlege('s',BUStand(BU_BEISPIEL,'aktiv'),Kernperiode(348,360,phase_bis=NACH_ABLAUFLEISTUNG))


def test_bu_vorfaelle_behalten_und_beenden_phase():
    s=BUStand(BU_BEISPIEL,'aktiv')
    z=zerlege('s',s,Kernperiode.vorfall(120),vorgang=Kernvorgang('INV'))
    assert z.H==0 and z.zustand_nach.bu_beginn_monat==120
    q=zerlege('s',z.zustand_nach,Kernperiode(120,132))
    assert q.betraege.P==0 and q.betraege.Hv==12000
    r=zerlege('s',z.zustand_nach,Kernperiode.vorfall(132),vorgang=Kernvorgang('REA'))
    assert r.zustand_nach.bu_beginn_monat is None and r.H==0
    q=zerlege('s',r.zustand_nach,Kernperiode(132,144))
    assert q.betraege.P>0 and q.betraege.Hv==0
    with pytest.raises(Zerlegungsfehler,match='Nicht unterstützt'):
        zerlege('s',s,Kernperiode.vorfall(120),vorgang=Kernvorgang('REA'))


@pytest.mark.parametrize('bu',[False,True])
@pytest.mark.parametrize('wert',[float('nan'),float('inf')])
@pytest.mark.parametrize('monat,art',[(0,'ZUG'),(12,'TOD')])
def test_nichtendliche_vorfaelle_scheitern(bu,wert,monat,art):
    gut=BUStand(BU_BEISPIEL,'aktiv') if bu else anfang(KLV_DEFAULT)
    kontrolle=zerlege('gut',gut,Kernperiode.vorfall(monat),vorgang=Kernvorgang(art))
    from math import isfinite
    assert all(isfinite(x) for x in (kontrolle.V0,kontrolle.V1,kontrolle.H,kontrolle.C_AK,kontrolle.J))
    schlecht=(BUStand(replace(BU_BEISPIEL,bu_rente=wert),'aktiv') if bu
               else anfang(replace(KLV_DEFAULT,sum_insured=wert)))
    with pytest.raises(Zerlegungsfehler,match='Nicht endlicher'):
        zerlege('schlecht',schlecht,Kernperiode.vorfall(monat),vorgang=Kernvorgang(art))
