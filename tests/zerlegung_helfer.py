"""Synthetische Messzustände für die öffentliche Zerlegung.

Die Sollwerte stammen aus der unabhängigen Messung vor dem Inkrement.
Knoten: klv, bu
"""
import json
from pathlib import Path

from rechner_pipeline.kern import BUStand, KLVStand, ModelPoint, Rechenkern, Kernvorgang
from rechner_pipeline.kern.produkte.bu import BUModelPoint
from rechner_pipeline.kern.vorgangsfolge import Baustein, Vorgang

FIXTURE = Path(__file__).parent/'fixtures/kern_referenzwerte/zerlegung_abnahmefaelle.json'


def messfaelle():
    return json.loads(FIXTURE.read_text())


def stand_aus(d):
    if d['produkt'] == 'bu':
        return BUStand(BUModelPoint(**d['mp']),d['zustand'],d['bu_beginn_monat'])
    return KLVStand(ModelPoint(**d['grund_mp']),tuple(
        Baustein(b['erh_jahr'],Rechenkern(ModelPoint(**b['mp'])),b['vs'],
                 tuple(tuple(a) for a in b['abschnitte']),b['s_bfr'],b['zuschlag'])
        for b in d['bausteine']),d['stoab_je_baustein'],d['tku_umfang'],d['pex_jahr'])


def vorgang_aus(d):
    return Kernvorgang(d['art'],Vorgang(**d['reduktion']) if d['reduktion'] else None,
                       Rechenkern(ModelPoint(**d['erhoehung'])) if d['erhoehung'] else None)


def anfang(mp):
    return KLVStand.anfang(Rechenkern(mp),stoab_je_baustein=False,tku_umfang='alle_bausteine')
