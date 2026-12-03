"""Versionierungsregel der Gates (ADR-012, Nachtrag 2026-09-05).

Die Regel selbst (Major bei geaenderter Akzeptanzmenge) kann kein Test
pruefen — er sieht die Akzeptanzmenge nicht. Was er halten kann: dass
Version und dokumentierte Zeile nicht auseinanderlaufen (T21-09: P-B1 trug
in Code und README 2.1.0, waehrend die Akzeptanzmenge laengst eine andere
war — die Zeile muss den Sprung erzaehlen, und dazu muss sie stimmen),
und dass die Regel dort steht, wo Gate-Autoren lesen. Die Zeilen stehen
seit ADR-027 nicht mehr im README, sondern im Gate-Dokument
(``docs/architektur/gate-vertrag-und-versionen.md``).

Knoten: system/gates
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GATE_DOKUMENT = REPO_ROOT / "docs/architektur/gate-vertrag-und-versionen.md"
ZEILE = re.compile(r"^\| ((?:[PA]-[A-Z0-9]+|P9)(?:-Vorlage|-Regression)?) \(Version `([^`]+)`\) \| `gates\.([a-z_]+)` \|")


def _dokumentierte_versionen():
    treffer = []
    for zeile in GATE_DOKUMENT.read_text(encoding="utf-8").splitlines():
        m = ZEILE.match(zeile)
        if m:
            treffer.append(m.groups())
    return treffer


def test_dokumentierte_zeile_und_gate_version_stimmen_ueberein():
    treffer = _dokumentierte_versionen()
    assert treffer, "keine versionierte Gate-Zeile im Gate-Dokument gefunden — Muster geaendert?"
    for gate, version, modul in treffer:
        m = importlib.import_module(f"rechner_pipeline.gates.{modul}")
        assert m.GATE_VERSION == version, (gate, modul, m.GATE_VERSION, version)


def test_jede_gate_version_ist_semver():
    for pfad in (REPO_ROOT / "src" / "rechner_pipeline" / "gates").glob("*.py"):
        for m in re.finditer(r'^GATE_VERSION = "([^"]+)"', pfad.read_text(encoding="utf-8"), re.M):
            assert re.fullmatch(r"\d+\.\d+\.\d+", m.group(1)), (pfad.name, m.group(1))


def test_schichtpflicht_hebt_die_abnahmevorlagen_aber_nicht_p9():
    """A-058 aendert die Akzeptanzmenge der Vorlagen, nicht die Form des
    menschlichen Entscheids. Die Dokumenttabelle bleibt die zweite Quelle."""
    from rechner_pipeline.gates import abnahmebericht, aktuartest, gate_entscheid

    assert aktuartest.GATE_VERSION == "6.0.0"
    assert abnahmebericht.GATE_VERSION == "14.0.0"
    from rechner_pipeline.models.schemas import P9_GATE_VERSION_JE_SCHEMA

    assert P9_GATE_VERSION_JE_SCHEMA[10] == "5.0.0"
    dokument = GATE_DOKUMENT.read_text(encoding="utf-8")
    assert "`6.0.0`: Im Bestands-Scope verweigert der Lauf eine vorhandene Verankerung" in dokument
    assert "`14.0.0`: Im Bestands-Scope verlangen Migrationssuite und Führungsprobe" in dokument


def test_echter_regressionsvertrag_hebt_p9_und_kernstandvorlage_an():
    from rechner_pipeline.gates import gate_entscheid, kernstand_belegen, kernregression_lauf
    from rechner_pipeline.models import kernabnahme, schemas

    assert kernabnahme.REGRESSION_AUSNAHME_ERLAUBT is False
    assert kernstand_belegen.GATE_VERSION == "3.0.0"
    assert kernregression_lauf.GATE_VERSION == "1.0.0"
    assert gate_entscheid.GATE_VERSION == "6.0.0"
    assert schemas.P9_SNAPSHOT_SCHEMA_VERSION == 11


def test_die_regel_steht_bei_adr_skill_und_gate_dokument():
    adr = (REPO_ROOT / "docs/architektur/adr-012-gate-namensordnung.md").read_text(encoding="utf-8")
    skill = (REPO_ROOT / ".claude/skills/author-rechner-toolbox-gate/SKILL.md").read_text(encoding="utf-8")
    gate_dokument = GATE_DOKUMENT.read_text(encoding="utf-8")
    for text in (adr, skill, gate_dokument):
        assert "Akzeptanzmenge" in text and "Major" in text
