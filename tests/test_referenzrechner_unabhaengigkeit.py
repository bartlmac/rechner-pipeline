"""Statische Wache gegen das Laden des Rechenkerns im Referenzrechner.

Geprüft sind Importe und statisch gebundene importlib-/__import__-Ladefunktionen
mit literalen Zielen, einschließlich Namenszuweisungen und Tupelentpackung. Für beliebig
berechnete Ladefunktionen und Ziele wird kein Codeflussbeweis beansprucht.
importlib-Sternimporte werden wegen ihrer unbenannten Ladefunktionen verweigert.
Die Wache lädt und berechnet die Excel-Datei nicht.
Knoten: system/architektur
"""
import ast
from pathlib import Path

import pytest


RECHNER = Path(__file__).resolve().parents[1] / 'werkzeuge/referenzrechner'


def _pipeline(name):
    return (name == 'rechner_pipeline' or name.startswith('rechner_pipeline.')
            or 'rechner_pipeline' in name.replace('\\', '/').split('/'))


def _ladebefunde(text):
    baum = ast.parse(text)
    bindungen = {}
    befunde = []
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            for alias in knoten.names:
                if _pipeline(alias.name):
                    befunde.append((knoten.lineno, alias.name))
                if alias.name == 'importlib' or alias.name.startswith('importlib.'):
                    bindungen[alias.asname or alias.name.split('.')[0]] = (
                        alias.name if alias.asname else 'importlib')
        elif isinstance(knoten, ast.ImportFrom):
            modul = knoten.module or ''
            if _pipeline(modul):
                befunde.append((knoten.lineno, modul))
            for alias in knoten.names:
                if not modul and _pipeline(alias.name):
                    befunde.append((knoten.lineno, alias.name))
                if modul == 'importlib' or modul.startswith('importlib.'):
                    if alias.name == '*':
                        befunde.append((knoten.lineno, modul + '.*: Ladefunktionen nicht explizit'))
                    bindungen[alias.asname or alias.name] = modul + '.' + alias.name
                if modul == 'builtins' and alias.name == '__import__':
                    bindungen[alias.asname or alias.name] = '__import__'

    def qualifiziert(knoten):
        if isinstance(knoten, ast.NamedExpr):
            return qualifiziert(knoten.value)
        if isinstance(knoten, ast.Name):
            return bindungen.get(knoten.id, knoten.id)
        if isinstance(knoten, ast.Attribute):
            return qualifiziert(knoten.value) + '.' + knoten.attr
        return ''

    # Statische Zuweisungsaliase bleiben Ladewege mit literalem Ziel.
    # Rückwärts angeordnete Aliasketten benötigen mehrere Durchgänge;
    # jede Bindung wird konservativ höchstens einmal aufgenommen.
    def literalfolge(quelle):
        for wert in quelle.elts:
            if isinstance(wert, ast.Starred) and isinstance(wert.value, (ast.Tuple, ast.List)):
                yield from literalfolge(wert.value)
            else:
                yield wert

    def paare(ziel, quelle):
        if isinstance(ziel, (ast.Tuple, ast.List)) and isinstance(quelle, (ast.Tuple, ast.List)):
            quelle = ast.Tuple(elts=list(literalfolge(quelle)))
            sterne = [i for i, z in enumerate(ziel.elts) if isinstance(z, ast.Starred)]
            if not sterne and len(ziel.elts) == len(quelle.elts):
                for z, q in zip(ziel.elts, quelle.elts):
                    yield from paare(z, q)
            elif len(sterne) == 1 and len(quelle.elts) >= len(ziel.elts)-1:
                i = sterne[0]
                ende = len(quelle.elts) - (len(ziel.elts)-i-1)
                for z, q in zip(ziel.elts[:i], quelle.elts[:i]):
                    yield from paare(z, q)
                yield from paare(ziel.elts[i].value, ast.Tuple(elts=quelle.elts[i:ende]))
                for z, q in zip(ziel.elts[i+1:], quelle.elts[ende:]):
                    yield from paare(z, q)
        elif isinstance(ziel, ast.Name):
            yield ziel.id, qualifiziert(quelle)

    zuweisungen = [k for k in ast.walk(baum)
                  if isinstance(k, (ast.Assign, ast.AnnAssign, ast.NamedExpr))]
    for _ in range(len(zuweisungen) + 1):
        neu = False
        for knoten in zuweisungen:
            ziele = knoten.targets if isinstance(knoten, ast.Assign) else [knoten.target]
            for ziel in ziele:
                for name, quelle in paare(ziel, knoten.value):
                    if (quelle == 'importlib' or quelle.startswith('importlib.')
                            or quelle == '__import__' or quelle.endswith('.__import__')):
                        if name not in bindungen:
                            bindungen[name] = quelle
                            neu = True
        if not neu:
            break

    for knoten in ast.walk(baum):
        if not isinstance(knoten, ast.Call):
            continue
        funktion = qualifiziert(knoten.func)
        if (funktion not in {'__import__', 'importlib'} and not funktion.endswith('.__import__')
                and not funktion.startswith('importlib.')):
            continue
        for wert in [*knoten.args, *(k.value for k in knoten.keywords)]:
            # Literale Ziele bleiben auch in *Tupeln und **Wörterbüchern
            # sichtbar; es werden keine Ausdrücke ausgeführt.
            for literal in ast.walk(wert):
                if isinstance(literal, ast.Constant) and isinstance(literal.value, str) and _pipeline(literal.value):
                    befunde.append((knoten.lineno, literal.value))
    return befunde


def test_referenzrechner_laedt_keinen_rechenkern():
    dateien = sorted(RECHNER.rglob('*.py'))
    assert dateien, 'Die Wache muss mindestens das Bauskript prüfen'
    befunde = {str(p.relative_to(RECHNER)): fehler for p in dateien
               if (fehler := _ladebefunde(p.read_text(encoding='utf-8')))}
    assert not befunde, befunde


@pytest.mark.parametrize('text', [
    'import rechner_pipeline',
    'import rechner_pipeline.kern as k',
    'from rechner_pipeline.kern import zerlege',
    'from . import rechner_pipeline',
    '__import__("rechner_pipeline.kern")',
    '__import__(name="rechner_pipeline")',
    'import builtins as b; b.__import__("rechner_pipeline.kern")',
    'from builtins import __import__ as lade; lade("rechner_pipeline")',
    'laden = __import__; laden("rechner_pipeline.kern")',
    'import importlib as laden; laden = __import__; laden("rechner_pipeline.kern")',
    'import importlib as laden; laden = laden.import_module; laden("rechner_pipeline.kern")',
    'import importlib as i; laden = i.import_module; laden("rechner_pipeline.kern")',
    'import importlib as i; j = i; j.import_module("rechner_pipeline.kern")',
    'laden, = (__import__,); laden("rechner_pipeline.kern")',
    'laden, = (*(__import__,),); laden("rechner_pipeline.kern")',
    'laden, *anderes = (__import__, 1, 2); laden("rechner_pipeline.kern")',
    '*anderes, laden = (1, 2, __import__); laden("rechner_pipeline.kern")',
    '(laden := __import__)("rechner_pipeline.kern")',
    'from importlib import *; import_module("rechner_pipeline.kern")',
    'import importlib as i; i.import_module(*("rechner_pipeline.kern",))',
    '__import__(**{"name": "rechner_pipeline.kern"})',
    'import importlib; importlib.import_module("rechner_pipeline.kern")',
    'import importlib as i; i.import_module(name="rechner_pipeline")',
    'from importlib import import_module as lade; lade("rechner_pipeline.kern")',
    'from importlib.util import spec_from_file_location as spec; spec("fremd", "/probe/rechner_pipeline/kern.py")',
])
def test_literale_ladewege_werden_erkannt(text):
    """Verhaltensratsche für die ausdrücklich zugesagten AST-Ladewege."""
    assert _ladebefunde(text), text


def test_xml_lesen_ist_keine_python_modulladung():
    assert not _ladebefunde('import xml.etree.ElementTree as ET\nET.parse("src/rechner_pipeline/kern/tafeln.xml")')
