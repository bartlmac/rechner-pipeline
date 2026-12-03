"""Die schwere Paketnachfahrt braucht eine ausdrückliche Anforderung.

Die Eingangswege werden vor jeder Rechnung geprüft; diese Proben bauen
keine Welt und starten keine Paketprozesse.
Knoten: klv
"""
import pytest

from tests import test_pakete as pakete


GRUND = ('Nachfahrt und Kernregression auf Anforderung: PLV_TEST_NACHFAHRWELT '
         'oder PLV_TEST_VOLLNACHFAHRT=1 setzen; CI-Lauf: Paketnachfahrt auf Anforderung')


@pytest.mark.parametrize('schalter', [None, '', '0'])
def test_ohne_anforderung_ist_die_nachfahrt_sichtbar_uebersprungen(monkeypatch, tmp_path, schalter):
    monkeypatch.delenv('PLV_TEST_NACHFAHRWELT', raising=False)
    monkeypatch.delenv('PLV_TEST_VOLLNACHFAHRT', raising=False)
    if schalter is not None:
        monkeypatch.setenv('PLV_TEST_VOLLNACHFAHRT', schalter)

    def niemals_starten(*args, **kwargs):
        raise AssertionError('Ohne Anforderung darf kein Weltaufbau starten')

    monkeypatch.setattr(pakete.subprocess, 'run', niemals_starten)
    with pytest.raises(pytest.skip.Exception) as ausnahme:
        pakete.test_vollnachfahrt_und_einzelvertragliche_kernregression(tmp_path)
    assert str(ausnahme.value) == GRUND


@pytest.mark.parametrize('vorgebaut', [False, True])
def test_beide_ausdruecklichen_anforderungen_erreichen_den_rechenweg(monkeypatch, tmp_path, vorgebaut):
    monkeypatch.delenv('PLV_TEST_NACHFAHRWELT', raising=False)
    monkeypatch.delenv('PLV_TEST_VOLLNACHFAHRT', raising=False)
    if vorgebaut:
        monkeypatch.setenv('PLV_TEST_NACHFAHRWELT', str(tmp_path))
    else:
        monkeypatch.setenv('PLV_TEST_VOLLNACHFAHRT', '1')

    class Angefordert(Exception):
        pass

    def erreicht(*args, **kwargs):
        raise Angefordert

    monkeypatch.setattr(pakete, '_pruefe_nachfahrwelt', erreicht)
    monkeypatch.setattr(pakete.subprocess, 'run', erreicht)
    with pytest.raises(Angefordert):
        pakete.test_vollnachfahrt_und_einzelvertragliche_kernregression(tmp_path)
