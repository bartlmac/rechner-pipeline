"""Importgrenzen des leeren Rechnungswesengerüsts (ADR-033).

Die drei Schichten prüfen AST-Importe gegen die Erlaubnisliste und
verbieten benannte Ausführungsbuiltins.
Außerhalb begrenzt das Inventar ihren Bestand; statische Zielauflösung
prüft zusätzlich bekannte Importnamen und Laderargumente, keine beliebigen
Datenflüsse. Reine Pfadangaben sind erlaubt. Kurze bekannte Schichtnamen
bleiben intern. Fachliche Dateiprüfungen entstehen erst mit den Verträgen.

Knoten: system/architektur
"""

import ast
from pathlib import Path

import pytest

from rechner_pipeline.ontologie.code_karte import SCHICHT_ERLAUBT
from tests.schichtwache import ausfuehrungsbefunde, importbefunde, innerhalb, inventarbefunde, ladeanalyse, ladeziele

WURZEL = Path(__file__).resolve().parents[1]
# Unabhängige Sollvorgabe des Auftrags, nicht aus der Implementierung abgeleitet.
ERLAUBT = {
    "plv_soll": {"plv_soll", "kern", "bestand", "plv_finanzdaten"},
    "finanzen": {"finanzen", "plv_finanzdaten"},
    "plv_finanzdaten": {"plv_finanzdaten"},
}


def befunde_rechnungswesen(wurzel):
    befunde = list(inventarbefunde(wurzel))
    for teil in ("src", "werkzeuge", "system"):
        for datei in sorted((wurzel / teil).rglob("*.py")):
            rel = datei.relative_to(wurzel)
            teile = rel.parts
            schicht = teile[2] if teile[:2] == ("src", "rechner_pipeline") and len(teile) > 3 else None
            paket = ".".join(teile[1:-1] if teil == "src" else teile[:-1])
            quelle = datei.read_text(encoding="utf-8")
            if schicht in ERLAUBT:
                befunde.extend((str(rel), f"Zeile {zeile}: Lademechanismus {name}")
                               for zeile, _, name in ausfuehrungsbefunde(quelle))
                befunde.extend((str(rel), f"Zeile {zeile}: Import nicht erlaubt: {name}")
                               for zeile, name in importbefunde(quelle, schicht=schicht, paket=paket))
            ziele, ladefehler = ladeanalyse(quelle, paket=paket)
            befunde.extend((str(rel), f"Zeile {zeile}: {meldung}") for zeile, meldung in ladefehler)
            for ziel in ziele:
                # Vorhandene Schichtnamen bleiben auch ohne Paketpräfix intern.
                if ziel.split(".")[0] in SCHICHT_ERLAUBT:
                    ziel = "rechner_pipeline." + ziel
                if not innerhalb(ziel, "rechner_pipeline"):
                    continue
                zielschicht = ziel.split(".")[1] if "." in ziel else "__init__"
                if schicht in ERLAUBT and zielschicht not in ERLAUBT[schicht]:
                    befunde.append((str(rel), ziel))
                elif zielschicht in ERLAUBT and schicht not in ERLAUBT:
                    befunde.append((str(rel), ziel))
    return sorted(befunde)


@pytest.mark.parametrize("schicht", list(ERLAUBT))
def test_jede_rechnungswesen_schicht_haelt_ihre_importgrenze(schicht):
    assert (WURZEL / "src/rechner_pipeline" / schicht / "__init__.py").is_file()
    assert [b for b in befunde_rechnungswesen(WURZEL)
            if b[0].startswith("src/rechner_pipeline/" + schicht + "/")] == []


def test_kein_fremder_code_importiert_die_rechnungswesen_implementierung():
    assert befunde_rechnungswesen(WURZEL) == []


@pytest.mark.parametrize("schicht", list(ERLAUBT))
def test_rechnungswesen_ist_bisher_nur_dokumentiertes_geruest(schicht):
    ordner = WURZEL / "src/rechner_pipeline" / schicht
    assert sorted(p.name for p in ordner.glob("*.py")) == ["__init__.py"]
    baum = ast.parse((ordner / "__init__.py").read_text(encoding="utf-8"))
    assert len(baum.body) == 1 and isinstance(baum.body[0], ast.Expr)
    assert ast.get_docstring(baum) and "Knoten:" in ast.get_docstring(baum)


@pytest.mark.parametrize("schicht, ziel", [
    ("plv_soll", "finanzen"), ("plv_soll", "models"),
    ("finanzen", "kern"), ("finanzen", "bestand"),
    ("plv_finanzdaten", "plv_soll"), ("plv_finanzdaten", "models"),
])
@pytest.mark.parametrize("form", ["direkt", "relativ", "datei"])
def test_rechnungswesen_wache_sieht_verbotene_ladeformen(tmp_path, schicht, ziel, form):
    ort = tmp_path / "src/rechner_pipeline" / schicht
    ort.mkdir(parents=True)
    quelle = {
        "direkt": f"from rechner_pipeline import {ziel}\n",
        "relativ": f"from importlib import import_module as lade\nlade('.{ziel}', 'rechner_pipeline')\n",
        "datei": f"from importlib.util import spec_from_file_location\nspec_from_file_location('x', 'src/rechner_pipeline/{ziel}/__init__.py')\n",
    }[form]
    (ort / "modul.py").write_text(quelle, encoding="utf-8")
    assert befunde_rechnungswesen(tmp_path)


@pytest.mark.parametrize("teil", ["src", "werkzeuge", "system"])
@pytest.mark.parametrize("ziel", ["plv_soll", "finanzen", "plv_finanzdaten"])
def test_fremde_implementierung_bleibt_auch_fuer_werkzeuge_gesperrt(tmp_path, teil, ziel):
    ort = tmp_path / teil
    ort.mkdir()
    (ort / "modul.py").write_text(
        f"from importlib import import_module\nimport_module('.{ziel}', 'rechner_pipeline')\n", encoding="utf-8")
    assert befunde_rechnungswesen(tmp_path)


@pytest.mark.parametrize("schicht", list(ERLAUBT))
def test_nur_die_beschlossenen_lesekanten_bleiben_erlaubt(tmp_path, schicht):
    ort = tmp_path / "src/rechner_pipeline" / schicht
    ort.mkdir(parents=True)
    (ort / "modul.py").write_text(
        "\n".join(f"from rechner_pipeline import {ziel}" for ziel in sorted(ERLAUBT[schicht])),
        encoding="utf-8")
    assert befunde_rechnungswesen(tmp_path) == []


def test_schichtenkarte_hat_genau_die_beschlossenen_finanzkanten():
    from rechner_pipeline.ontologie.code_karte import EBENE_JE_SCHICHT, SCHICHT_ERLAUBT

    for schicht, erlaubt in ERLAUBT.items():
        assert SCHICHT_ERLAUBT[schicht] == erlaubt
        assert EBENE_JE_SCHICHT[schicht] == "vorzeige"


def _kurzer_import(wurzel, ziel):
    """Die alternative Suchwurzel muss denselben Initialisierer laden."""
    import subprocess
    import sys

    for name in set(ERLAUBT) | {"kern", "bestand", "models"}:
        ort = wurzel / "src/rechner_pipeline" / name
        ort.mkdir(parents=True, exist_ok=True)
        (ort / "__init__.py").write_text('"""Synthetisches Paket."""\n', encoding="utf-8")
    quelle = (f'import sys\nsys.path.insert(0, {str(wurzel / "src/rechner_pipeline")!r})\n'
              f'import {ziel} as geladen\n')
    lauf = subprocess.run([sys.executable, "-I", "-B", "-c", quelle + '\nprint(geladen.__file__)\n'],
                          capture_output=True, text=True, check=True)
    assert Path(lauf.stdout.strip()).resolve() == (wurzel / "src/rechner_pipeline" / ziel / "__init__.py").resolve()
    return f"import {ziel} as geladen\n"


@pytest.mark.parametrize("teil", ["kern", "werkzeuge", "system"])
@pytest.mark.parametrize("ziel", list(ERLAUBT))
def test_kurze_importnamen_erreichen_dieselbe_geschuetzte_finanzschicht(tmp_path, teil, ziel):
    quelle = _kurzer_import(tmp_path, ziel)
    ort = tmp_path / ("src/rechner_pipeline/kern" if teil == "kern" else teil)
    ort.mkdir(parents=True, exist_ok=True)
    (ort / "angriff.py").write_text(quelle, encoding="utf-8")
    assert befunde_rechnungswesen(tmp_path)


@pytest.mark.parametrize("schicht, ziel", [(s, z) for s in ERLAUBT for z in sorted(ERLAUBT[s])])
def test_kurze_namen_erlaubter_lesekanten_bleiben_erlaubt(tmp_path, schicht, ziel):
    quelle = _kurzer_import(tmp_path, ziel)
    ort = tmp_path / "src/rechner_pipeline" / schicht
    (ort / "leser.py").write_text(quelle, encoding="utf-8")
    assert befunde_rechnungswesen(tmp_path) == []


@pytest.mark.parametrize("schicht, ziel", [("plv_soll", "finanzen"), ("plv_soll", "models"),
                                          ("finanzen", "kern"), ("plv_finanzdaten", "bestand")])
def test_kurze_namen_verbotener_lesekanten_bleiben_gesperrt(tmp_path, schicht, ziel):
    quelle = _kurzer_import(tmp_path, ziel)
    ort = tmp_path / "src/rechner_pipeline" / schicht
    (ort / "angriff.py").write_text(quelle, encoding="utf-8")
    assert befunde_rechnungswesen(tmp_path)
