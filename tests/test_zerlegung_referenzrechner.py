"""Öffentliche Zerlegung gegen eingefrorene LibreOffice-Rechenwerte.

Die Eingaben sind die bestehenden Abnahmefälle; deren Sollwerte werden
hier nicht als Vergleichswerte verwendet. Excel läuft in keinem Test.
Knoten: klv, bu
"""
import hashlib
import json
from math import isfinite
from pathlib import Path

import pytest

from rechner_pipeline.kern import Kernperiode, zerlege
from tests.zerlegung_helfer import FIXTURE, messfaelle, stand_aus, vorgang_aus


REPO = Path(__file__).resolve().parents[1]
REFERENZ = Path(__file__).parent / 'fixtures/kern_referenzwerte/zerlegung_referenzrechner.json'
DATEN = json.loads(REFERENZ.read_text(encoding='utf-8'))
FAELLE = DATEN['faelle']


def _eingaben():
    d = messfaelle()
    return {
        **{f"I{k:02d}-{f['id']}-j{f['jahr']}": f for k, f in enumerate(d['intervalle'])},
        **{f"V{k:02d}-{f['id']}-{f['vorgang']['art']}-m{f['monat']}": f
           for k, f in enumerate(d['vorfaelle'])},
    }


def _kernwerte(ref):
    f = _eingaben()[ref['fall']]
    s = stand_aus(f['stand'])
    if ref['art'] == 'intervall':
        a = f['jahr']
        z = zerlege(f['id'], s, Kernperiode(12*a, 12*(a+1)))
        j = z.jahresanker[0].anker
        return {'V0': j.V0, 'V1': j.V1_vor_auszahlung,
                **{g: getattr(j.betraege, g) for g in ('P', 'C', 'R', 'Z', 'Hv')}}
    z = zerlege(f['id'], s, Kernperiode.vorfall(f['monat']), vorgang=vorgang_aus(f['vorgang']))
    return {'V_vor': z.V0, 'V_nach': z.V1, 'H': z.H, 'C_ak': z.C_AK, 'J': z.J}


def test_referenzrechner_datei_und_eingaben_sind_gebunden():
    h = DATEN['herkunft']
    excel = REPO / 'plv/mathematik/referenzrechner' / h['excel_datei']
    assert hashlib.sha256(excel.read_bytes()).hexdigest() == h['excel_sha256']
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == h['eingaben_sha256']
    assert h['datum'] == '2026-12-03'
    assert h['neuberechnung'] == 'LibreOffice headless'
    assert h['wertfeld'] == 'faelle[].vergleich[groesse].referenz'
    assert DATEN['toleranz'] == {'absolut_eur': 1e-6, 'relativ': 1e-9}


def test_alle_abnahmefaelle_und_alle_referenzgroessen_sind_erfasst():
    assert len(FAELLE) == len({f['fall'] for f in FAELLE}) == 30
    assert {f['fall'] for f in FAELLE} == set(_eingaben())
    assert sum(f['abgedeckt'] for f in FAELLE) == 21
    assert sum(len(f.get('werte', {})) for f in FAELLE) == 127
    for f in FAELLE:
        if not f['abgedeckt']:
            assert f['grund'].strip() and 'werte' not in f
            continue
        erwartet = ({'V0', 'V1', 'P', 'C', 'R', 'Z', 'Hv'} if f['art'] == 'intervall'
                    else {'J'} if _eingaben()[f['fall']]['vorgang']['art'] == 'TOD'
                    else {'V_vor', 'V_nach', 'H', 'C_ak', 'J'})
        assert set(f['werte']) == erwartet, f['fall']
        assert all(type(v) in (int, float) and isfinite(v) for v in f['werte'].values())


@pytest.mark.parametrize('ref', [
    pytest.param(f, id=f['fall'], marks=[] if f['abgedeckt'] else
                 pytest.mark.skip(reason='Referenzrechner nicht abgedeckt: ' + f['grund']))
    for f in FAELLE
])
def test_zerlege_gegen_referenzrechner(ref):
    ist = _kernwerte(ref)
    for groesse, wert in ref['werte'].items():
        assert ist[groesse] == pytest.approx(wert, abs=1e-6, rel=1e-9), (ref['fall'], groesse)
