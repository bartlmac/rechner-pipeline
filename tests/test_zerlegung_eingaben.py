"""Eingangsvertrag vor jeder Rechnung, über die tatsächlichen Datenfelder.

Knoten: klv, bu
"""
from copy import copy
from dataclasses import fields, is_dataclass, replace
from typing import get_type_hints
import re

import pytest

from rechner_pipeline.kern import (
    BUStand, KLV_DEFAULT, Kernperiode, Kernvorgang, Rechenkern,
    Zerlegungsfehler, zerlege,
)
from rechner_pipeline.kern.produkte.bu import BU_BEISPIEL
from rechner_pipeline.kern.vorgangsfolge import vorgang
from tests.zerlegung_helfer import anfang


def _feldmuster(feld):
    # Insbesondere n, t und x dürfen nicht als Buchstabe eines beliebigen
    # Fehlerworts zählen. Punkt und Schrägstrich begrenzen Feldpfade.
    return rf'(?<!\w){re.escape(feld)}(?!\w)'


def _feldwege(obj, weg=()):
    """Keine zweite Feldliste: auch neue und verschachtelte Felder angreifen."""
    if is_dataclass(obj):
        for feld in fields(obj):
            pfad = (*weg, feld.name)
            yield pfad
            yield from _feldwege(getattr(obj, feld.name), pfad)
    elif isinstance(obj, Rechenkern):
        yield from _feldwege(obj.mp, (*weg, 'mp'))
    elif isinstance(obj, tuple):
        for i, wert in enumerate(obj):
            yield (*weg, i)
            yield from _feldwege(wert, (*weg, i))


def _ersetze(obj, weg, wert):
    """Fehler bis an die öffentliche Naht bringen, ohne Konstruktor-Vorprüfung.

    Fassade und Produkt behalten denselben Modellpunkt; keine fremden
    Daten und kein bestehender Zustand werden verändert.
    """
    if not weg:
        return wert
    key, *rest = weg
    if isinstance(obj, tuple):
        teile = list(obj)
        teile[key] = _ersetze(teile[key], rest, wert)
        return tuple(teile)
    neu = copy(obj)
    object.__setattr__(neu, key, _ersetze(getattr(obj, key), rest, wert))
    if isinstance(neu, Rechenkern) and key == 'mp':
        neu.produkt = copy(obj.produkt)
        neu.produkt.mp = neu.mp
    return neu


def _zustaende():
    s = anfang(KLV_DEFAULT)
    red, _ = s.nach_vorgang(vorgang(1, .8, 'prospektiv'))
    tku, _ = s.nach_vorgang(vorgang(1, .5, 'teilkuendigung'))
    return [
        ('klv', s, 24), ('klv_nach_beitragsende', s, 300),
        ('klv_pex', s.nach_pex(1), 24), ('klv_red', red, 24),
        ('klv_tku', tku, 24), ('klv_ablauf', s, 348),
        ('bu_aktiv', BUStand(BU_BEISPIEL, 'aktiv'), 24),
        ('bu_rente', BUStand(BU_BEISPIEL, 'bu', 12), 24),
        ('bu_tot', BUStand(BU_BEISPIEL, 'tot'), 24),
        ('bu_beendet', BUStand(BU_BEISPIEL, 'tot'), 348),
    ]


@pytest.mark.parametrize('name,stand,monat', _zustaende(), ids=lambda x: str(x) if isinstance(x, str) else None)
def test_jedes_datenfeld_wird_vor_jedem_zweig_geprueft(name, stand, monat, monkeypatch):
    """Verhaltensratsche: Felder der Datenklassen mal alle Produktzustände.

    Jeder Feldpfad wird einzeln nichtendlich oder typfremd. Eine neue
    ungeprüfte Eingabe macht diesen Test ohne Ergänzung einer Liste rot.
    Intervall und lokaler Vorfall dürfen nicht vorher rechnen/abkürzen.
    """
    fehler = []
    proben = [(Kernperiode(monat, monat+12), None),
              (Kernperiode.vorfall(monat), Kernvorgang('TOD'))]
    for periode, ereignis in proben:
        # Der tote Zustand hat keinen zulässigen weiteren TOD, aber seine
        # Eingaben müssen vor dieser Verweigerung feldgenau geprüft werden.
        if ereignis is None or 'tot' not in name and 'beendet' not in name:
            zerlege(name, stand, periode, vorgang=ereignis)
    def keine_rechnung(*args, **kwargs):
        pytest.fail('Die Rechnung wurde vor der vollständigen Eingangsprüfung erreicht')
    from rechner_pipeline.kern.produkte import klv_zerlegung, bu_zerlegung
    from rechner_pipeline.kern import KLVStand
    monkeypatch.setattr(KLVStand, 'werte', keine_rechnung)
    for modul in (klv_zerlegung, bu_zerlegung):
        monkeypatch.setattr(modul, 'jahreskomponenten', keine_rechnung)
        monkeypatch.setattr(modul, 'vorfall', keine_rechnung)
    for periode, ereignis in proben:
        eingabe = (stand, periode, ereignis)
        for wurzel, obj in enumerate(eingabe):
            for weg in _feldwege(obj):
                for wert in (float('nan'), float('inf'), float('-inf'), object()):
                    args = list(eingabe)
                    args[wurzel] = _ersetze(obj, weg, wert)
                    feld = next(k for k in reversed(weg) if isinstance(k, str))
                    try:
                        zerlege(name, args[0], args[1], vorgang=args[2])
                    except Zerlegungsfehler as exc:
                        if not re.search(_feldmuster(feld), str(exc)):
                            fehler.append((weg, type(wert).__name__, str(exc)))
                    except Exception as exc:
                        fehler.append((weg, type(wert).__name__, type(exc).__name__))
                    else:
                        fehler.append((weg, type(wert).__name__, 'angenommen'))
    assert not fehler, (name, fehler)


@pytest.mark.parametrize('name,stand,monat', _zustaende())
def test_modellfelder_haben_wertebereiche_in_jedem_zustand(name, stand, monat):
    from rechner_pipeline.kern.model_point import ModelPoint
    from rechner_pipeline.kern.produkte.bu import BUModelPoint
    for weg in _feldwege(stand):
        mp = stand
        for key in weg:
            mp = mp[key] if isinstance(key, int) else getattr(mp, key)
        if not isinstance(mp, (ModelPoint, BUModelPoint)):
            continue
        for feld in fields(mp):
            typ = get_type_hints(type(mp))[feld.name]
            werte = (-1_000_000, True, 1.5) if typ is int else (
                (-1_000_000.0, True) if typ is float else ('', 'unbekannt'))
            for wert in werte:
                s = _ersetze(stand, (*weg, feld.name), wert)
                with pytest.raises(Zerlegungsfehler, match=_feldmuster(feld.name)):
                    zerlege(name, s, Kernperiode(monat, monat+12))


@pytest.mark.parametrize('feld,wert', [('t', 31), ('stoab_min', 151), ('zins', -1)])
def test_zusammenhaenge_im_modellpunkt(feld, wert):
    s = _ersetze(anfang(KLV_DEFAULT), ('grund_mp', feld), wert)
    with pytest.raises(Zerlegungsfehler, match=_feldmuster(feld)):
        zerlege('grenze', s, Kernperiode(24, 36))


def test_auch_zusatzdaten_des_vorgangs_werden_vor_der_rechnung_geprueft():
    s = anfang(KLV_DEFAULT)
    ereignisse = [Kernvorgang('RED', reduktion=vorgang(2, .8, 'prospektiv')),
                  Kernvorgang('ERH', erhoehung=Rechenkern(replace(
                      KLV_DEFAULT, x=47, n=28, t=18, sum_insured=5000)))]
    for v in ereignisse:
        zerlege('gut', s, Kernperiode.vorfall(24), vorgang=v)
        for weg in _feldwege(v):
            feld = next(k for k in reversed(weg) if isinstance(k, str))
            with pytest.raises(Zerlegungsfehler, match=_feldmuster(feld)):
                zerlege('schlecht', s, Kernperiode.vorfall(24),
                        vorgang=_ersetze(v, weg, float('nan')))


def test_wertebereichsgrenzen_und_bestehende_kernwachen():
    # Die bestehende Folge verlangt einen positiven fortgeführten Anteil;
    # ein sehr kleiner gültiger Anteil darf nicht pauschal verworfen werden.
    s = anfang(KLV_DEFAULT)
    klein, _ = s.nach_vorgang(vorgang(2, .0001, 'teilkuendigung'))
    assert zerlege('klein', klein, Kernperiode(24,36)).V1 > 0
    for feld, wert in [('t', 0), ('n', 0), ('zillmer_dauer', 0), ('sum_insured', -1)]:
        with pytest.raises(Zerlegungsfehler, match=_feldmuster(feld)):
            zerlege('grenze', _ersetze(s, ('grund_mp', feld), wert), Kernperiode(24,36))
    for status in ('aktiv', 'bu', 'tot'):
        b = BUStand(replace(BU_BEISPIEL, n=1), status, 12 if status=='bu' else None)
        with pytest.raises(Zerlegungsfehler, match='n'):
            zerlege('nicht_tarifierbar', b, Kernperiode(0,12) if status!='bu' else Kernperiode.vorfall(12),
                    vorgang=Kernvorgang('ABL') if status=='bu' else None)
    red = Kernvorgang('RED', reduktion=vorgang(2, 1.01, 'prospektiv'))
    with pytest.raises(Zerlegungsfehler, match='anteil'):
        zerlege('anteil', s, Kernperiode.vorfall(24), vorgang=red)
    for art in ('RED', 'TKU'):
        v = Kernvorgang(art, reduktion=vorgang(2, .8, 'teilkuendigung' if art=='RED' else 'prospektiv'))
        with pytest.raises(Zerlegungsfehler, match='art'):
            zerlege('zuordnung', s, Kernperiode.vorfall(24), vorgang=v)


@pytest.mark.parametrize('name,stand,monat', _zustaende())
def test_auch_zu_grosse_ganzzahlen_scheitern_mit_feldname(name, stand, monat):
    """Python-int darf nicht als unbenannter Konvertierungsfehler entweichen."""
    zerlege(name, stand, Kernperiode(monat, monat+12))
    for weg in _feldwege(stand):
        wert = stand
        for key in weg:
            wert = wert[key] if isinstance(key, int) else getattr(wert, key)
        if type(wert) not in (int, float):
            continue
        feld = next(k for k in reversed(weg) if isinstance(k, str))
        with pytest.raises(Zerlegungsfehler, match=_feldmuster(feld)):
            zerlege(name, _ersetze(stand, weg, 10**400), Kernperiode(monat, monat+12))


def test_beschaedigte_rechenkernfassaden_scheitern_am_eingang():
    """Zusätzliche Härtung der inspizierten Fassade, keine Historienprüfung."""
    s = anfang(KLV_DEFAULT)
    kern = s.bausteine[0].kern
    zerlege('gut', s, Kernperiode(24,36))
    for feld in vars(kern):
        kaputt = copy(kern)
        setattr(kaputt, feld, None)
        schlecht = replace(s, bausteine=(replace(s.bausteine[0], kern=kaputt),))
        with pytest.raises(Zerlegungsfehler, match=_feldmuster(feld)):
            zerlege('kaputt', schlecht, Kernperiode(24,36))


def test_auch_fachliche_eingangswachen_benennen_das_betroffene_feld():
    """Semantische Verweigerungen brauchen ebenso einen benannten Eingang."""
    from rechner_pipeline.kern import erhoehungs_scheibe
    from rechner_pipeline.kern.vorgangsfolge import Baustein
    s = anfang(KLV_DEFAULT)
    red, _ = s.nach_vorgang(vorgang(5, .8, 'mit_abzug'))
    scheibe = Baustein.aus_kern(2, Rechenkern(erhoehungs_scheibe(
        KLV_DEFAULT, 2, 5000, gamma1_uebernehmen=False)))
    faelle = [
        ('zuschlag', replace(s, bausteine=(replace(s.bausteine[0], zuschlag=1),)), Kernperiode(24,36)),
        ('bis_monat', s, Kernperiode(348,361)),
        ('von_monat', s, Kernperiode(361,372)),
        ('pex_jahr', s.nach_pex(1), Kernperiode(0,12)),
        ('abschnitte', red, Kernperiode(24,36)),
        ('erh_jahr', replace(s, bausteine=(s.bausteine[0], scheibe, scheibe)), Kernperiode(24,36)),
        ('n', replace(s, grund_mp=replace(KLV_DEFAULT, n=29)), Kernperiode(24,36)),
        ('bu_beginn_monat', BUStand(BU_BEISPIEL, 'bu', 24), Kernperiode(12,24)),
        ('bis_monat', BUStand(BU_BEISPIEL, 'tot'), Kernperiode(348,361)),
    ]
    zerlege('gut', s, Kernperiode(24,36))
    fehler = []
    for feld, stand, periode in faelle:
        try:
            zerlege('feldname', stand, periode)
        except Zerlegungsfehler as exc:
            if not re.search(_feldmuster(feld), str(exc)):
                fehler.append((feld, str(exc)))
        except Exception as exc:
            fehler.append((feld, type(exc).__name__))
        else:
            fehler.append((feld, 'angenommen'))
    assert not fehler, fehler
