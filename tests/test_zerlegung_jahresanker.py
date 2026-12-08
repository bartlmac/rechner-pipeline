"""Unabhängige Zahlenanker, Tarifgrößen und 30/465 Jahresidentitäten.

Knoten: klv, bu
"""
from dataclasses import replace

import pytest
from rechner_pipeline.kern import zerlege, Kernperiode, Kernvorgang, KLV_DEFAULT, BUStand
from rechner_pipeline.kern.produkte.bu import BU, BU_BEISPIEL
from rechner_pipeline.kern.zerlegung_typen import NACH_ABLAUFLEISTUNG
from tests.zerlegung_helfer import anfang, messfaelle, stand_aus

TOL=1e-6


def identitaet(v0,v1,q):
    assert v1-v0 == pytest.approx(q.S+q.Z-q.Hv-q.Hn,abs=TOL,rel=0)


def test_30_klv_perioden_und_zugang():
    s=anfang(KLV_DEFAULT)
    z=zerlege('zugang',s,Kernperiode.vorfall(0),vorgang=Kernvorgang('ZUG'))
    ak=KLV_DEFAULT.alpha*KLV_DEFAULT.t*s.bausteine[0].kern.gross_annual_premium()
    assert z.C_AK == pytest.approx(ak,abs=TOL,rel=0)
    assert z.V1 == pytest.approx(-ak,abs=TOL,rel=0)
    assert z.J == pytest.approx(0,abs=TOL,rel=0)
    for a in range(30):
        z=zerlege('klv',s,Kernperiode(12*a,12*(a+1)))
        j=z.jahresanker[0].anker
        identitaet(j.V0,j.V1_nach_auszahlung,j.betraege)
        identitaet(z.V0,z.V1,z.betraege)
        m=KLV_DEFAULT;k=s.bausteine[0].kern
        p=k.gross_payable_premium()*m.zw if a<m.t else 0
        c=(p-k.gross_annual_premium()+m.beta1*k.gross_annual_premium()+m.gamma1*m.sum_insured
           if a<m.t else m.gamma2*m.sum_insured)
        r=k.basis.qx_at(m.x+a)*(m.sum_insured-j.V1_vor_auszahlung)
        for key,soll in {'P':p,'C':c,'R':r,'S':p-c-r,'Z':m.zins*(j.V0+p-c)}.items():
            assert getattr(j.betraege,key) == pytest.approx(soll,abs=TOL,rel=0)


def test_465_bu_perioden_unabhaengige_uebergaenge():
    b=BU(BU_BEISPIEL);anzahl=0
    for a in range(30):
        for beginn in [None]+list(range(1,a+1)):
            s=BUStand(BU_BEISPIEL,'aktiv' if beginn is None else 'bu',
                      None if beginn is None else 12*beginn)
            z=zerlege('bu',s,Kernperiode(12*a,12*(a+1)))
            q=z.betraege;identitaet(z.V0,z.V1,q);anzahl+=1
            d=0 if beginn is None else a-beginn
            if s.zustand=='aktiv':
                r=(b._uebergang('aktiv','bu',b.mp.x+a,0)*(b.reserve_bu(a+1,0)-z.V1)
                   + b._uebergang('aktiv','tot',b.mp.x+a,0)*(0-z.V1))
                p=b.bruttobeitrag();c=b.nettobeitrag()*b.mp.zuschlag;hv=0
            else:
                r=(b._uebergang('bu','aktiv',b.mp.x+a,min(d,b.modell.max_dauer))*(b.reserve_aktiv(a+1)-z.V1)
                   + b._uebergang('bu','tot',b.mp.x+a,min(d,b.modell.max_dauer))*(0-z.V1))
                p=c=0;hv=b.mp.bu_rente
            for key,soll in {'P':p,'C':c,'R':r,'Hv':hv,'Z':b.mp.zins*(z.V0+p-c-hv)}.items():
                assert getattr(q,key) == pytest.approx(soll,abs=TOL,rel=0)
    assert anzahl==465


def test_messwerte_jede_jahresgroesse():
    faelle=messfaelle()['intervalle']
    assert len(faelle)==19
    assert {'112000351','62000004'} <= {f['id'] for f in faelle}
    for fall in faelle:
        a=fall['jahr'];z=zerlege(fall['id'],stand_aus(fall['stand']),Kernperiode(12*a,12*(a+1)))
        j=z.jahresanker[0].anker
        for key,soll in fall['soll'].items():
            ist=j.V0 if key=='V0' else j.V1_vor_auszahlung if key=='V1' else getattr(j.betraege,key)
            assert ist == pytest.approx(soll,abs=TOL,rel=0),(fall['id'],a,key)


def test_ablauf_nachschuessig_1750_euro_gegenprobe():
    s=anfang(KLV_DEFAULT)
    z=zerlege('ablauf',s,Kernperiode(348,360,phase_bis=NACH_ABLAUFLEISTUNG))
    assert z.V0 == pytest.approx(98405.09828009829,abs=TOL,rel=0)
    assert z.V1==0
    assert z.betraege.P==z.betraege.R==0
    assert z.betraege.C==125
    assert z.betraege.Z == pytest.approx(1719.9017199017202,abs=TOL,rel=0)
    assert z.betraege.Hn==100000
    identitaet(z.V0,z.V1,z.betraege)
    falscher_zins=KLV_DEFAULT.zins*(z.V0-z.betraege.C-z.betraege.Hn)
    rest=z.V1-z.V0-(z.betraege.S+falscher_zins-z.betraege.Hn)
    assert rest == pytest.approx(1750,abs=TOL,rel=0)
    assert z.zustand_nach is None


def test_bu_rente_dauer_und_select_kappung():
    s=BUStand(BU_BEISPIEL,'bu',12)
    z=zerlege('lang',s,Kernperiode(240,252))
    assert z.zustand_nach.bu_beginn_monat==12
    assert z.zustand_nach.dauer(252)==20
    assert z.betraege.Hv==12000
    # Die exakte Dauer darf nur beim Tafelzugriff gekappt werden.
    b=BU(BU_BEISPIEL)
    assert z.V0 == pytest.approx(b.reserve_bu(20,19),abs=TOL,rel=0)
    assert z.betraege.Z == pytest.approx(b.mp.zins*(z.V0-12000),abs=TOL,rel=0)


def test_klv_risiko_und_kosten_werden_nicht_aus_dem_rest_bestimmt(monkeypatch):
    """Gestörte Anfangsreserve darf R und C nicht als Ausgleich verändern."""
    from rechner_pipeline.kern.vorgangsfolge import Baustein
    s=anfang(KLV_DEFAULT)
    gut=zerlege('s',s,Kernperiode(96,108))
    original=Baustein.monatsreserve
    def gestoert(self,monat):
        r=original(self,monat)
        return replace(r,drx_bpfl=r.drx_bpfl+100) if monat==96 else r
    monkeypatch.setattr(Baustein,'monatsreserve',gestoert)
    kaputt=zerlege('s',s,Kernperiode(96,108))
    assert kaputt.betraege.R==gut.betraege.R
    assert kaputt.betraege.C==gut.betraege.C
    assert kaputt.betraege.Z-gut.betraege.Z==pytest.approx(1.75,abs=TOL,rel=0)
    rest=kaputt.V1-kaputt.V0-(kaputt.betraege.S+kaputt.betraege.Z)
    assert rest==pytest.approx(-101.75,abs=TOL,rel=0)


def test_bu_risiko_und_kosten_werden_nicht_aus_dem_rest_bestimmt(monkeypatch):
    s=BUStand(BU_BEISPIEL,'bu',12)
    gut=zerlege('s',s,Kernperiode(240,252))
    original=BU.reserve_bu
    def gestoert(self,jahr,dauer=0):
        return original(self,jahr,dauer)+(100 if jahr==20 else 0)
    monkeypatch.setattr(BU,'reserve_bu',gestoert)
    kaputt=zerlege('s',s,Kernperiode(240,252))
    assert kaputt.betraege.R==gut.betraege.R
    assert kaputt.betraege.C==gut.betraege.C
    assert kaputt.betraege.Z-gut.betraege.Z==pytest.approx(1.75,abs=TOL,rel=0)
    rest=kaputt.V1-kaputt.V0-(kaputt.betraege.S+kaputt.betraege.Z-kaputt.betraege.Hv)
    assert rest==pytest.approx(-101.75,abs=TOL,rel=0)
