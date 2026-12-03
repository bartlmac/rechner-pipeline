"""Rollenmodell mit Schluesselklassen (ADR-018).

Die Reviews T20 und U1 fanden: Aus keinem Beleg war ablesbar, ob ein
Mensch oder eine KI-Session gezeichnet hatte; ein Alt-Weg liess eine
behauptete Rolle 'mensch' ohne Ordnung annehmen; Agentenschluessel waren
von Menschenschluesseln nicht unterscheidbar. Jeder Test hier waere vor
der Korrektur gruen gewesen.

Knoten: system/entscheid
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from rechner_pipeline.gates import gate_entscheid
from rechner_pipeline.gates.abox_validate import main as pq3
from rechner_pipeline.models.schemas import P9_SNAPSHOT_SCHEMA_VERSION, P9Snapshot, p9_snapshot_sha256
from rechner_pipeline.models.zeichnung import lade_zeichnungsordnung

from tests.e2e_fixture import bereite_pk1_fall
from tests.zeichnung_fixture import linie_args, AGENT, VA, auftrag_args, ordnung_schreiben, schluessel_anlegen
from tests.zeichnung_fixture import VORSTAND_SCHLUESSEL_DATEI

from tests.kernregression_testhelfer import pruefbaum

REPO_ROOT = pruefbaum(Path(__file__).resolve().parents[1])


@pytest.fixture()
def fall(tmp_path: Path) -> Path:
    f = bereite_pk1_fall(tmp_path, ("klv/tg2012",), scope="tarif")
    assert pq3(["--fall", str(f), "--repo-root", str(REPO_ROOT)]).exit_code == 0
    return f


def _annahme(fall: Path, schluessel: Path, ordnung: Path, *extra: str):
    return gate_entscheid.main([
        "--fall", str(fall), "--gate", "A-Q1", "--entscheid", "angenommen",
        "--entscheider", "fachrolle", "--begruendung", "geprueft",
        "--repo-root", str(REPO_ROOT),
        # Der Fall ist beauftragt, unter der Ordnung des Tests (ADR-026).
        *auftrag_args(fall, ordnung),
        "--freigabe-schluessel", str(schluessel), "--zeichnungsordnung", str(ordnung),
        *extra,
    ])


def test_agentenschluessel_zeichnet_nicht(fall, tmp_path):
    """Eine Ordnung, die einer Agentenrolle Gates gibt, ist ungueltig; ein
    Agentenschluessel in einer gueltigen Ordnung zeichnet nichts."""
    agent_key = tmp_path / "agent.key"
    fp = schluessel_anlegen(agent_key, b"agent-schluessel-der-vorbereitung!" * 2)
    mit_gates = ordnung_schreiben(tmp_path / "falsch.json", {
        AGENT: {"schluessel_sha256": fp, "schluesselklasse": "agent", "gates": ["A-Q1"]},
    })
    _, _, fehler = lade_zeichnungsordnung(str(mit_gates), fall)
    assert any("zeichnen nie" in f for f in fehler), fehler

    ordnung = ordnung_schreiben(tmp_path / "ordnung.json", {
        AGENT: {"schluessel_sha256": fp, "schluesselklasse": "agent", "gates": []},
    })
    ergebnis = _annahme(fall, agent_key, ordnung)
    assert ergebnis.exit_code == 20
    assert "nicht zeichnungsberechtigt" in ergebnis.errors[0]["message"]
    assert list((fall / "entscheide").glob("A-Q1-*.json")) == []


def test_simulierte_rolle_traegt_ihre_klasse_und_ihr_mandat(fall, tmp_path):
    key = tmp_path / "va.key"
    fp = schluessel_anlegen(key)
    ordnung = ordnung_schreiben(tmp_path / "ordnung.json", {
        VA: {"schluessel_sha256": fp, "schluesselklasse": "simulation", "gates": ["A-Q1", "A-M1", "A-M2", "A-M3", "A-M4"]},
    })
    mandat = tmp_path / "mandat.md"
    mandat.write_text("Mandat: A-Q1 vorbereiten und zeichnen.", encoding="utf-8")

    ergebnis = _annahme(fall, key, ordnung, "--mandat", str(mandat))
    assert ergebnis.exit_code == 0
    snapshot = json.loads(Path(ergebnis.paths["snapshot"]).read_text(encoding="utf-8"))
    assert snapshot["schema_version"] == P9_SNAPSHOT_SCHEMA_VERSION
    assert snapshot["rolle"] == VA
    from rechner_pipeline.models.ordnungslinie import lade_linie_strukturell_zur_anzeige

    assert snapshot["zeichnung"] == {
        "rolle": VA,
        "ordnung_sha256": hashlib.sha256(ordnung.read_bytes()).hexdigest(),
        "schluesselklasse": "simulation",
        "mandat_sha256": hashlib.sha256(mandat.read_bytes()).hexdigest(),
        # das Glied der Linie, unter dem gezeichnet wurde (ADR-025: Pflicht)
        "ordnungsglied_sha256": lade_linie_strukturell_zur_anzeige(
            fall.parent / "linie")[0][-1]["glied_sha256"],
    }
    # Der Renderer liest die Besetzung aus dem Snapshot.
    import sys
    sys.path.insert(0, str(REPO_ROOT / "werkzeuge"))
    import falldaten
    # Neben A-Q1 steht der Fallauftrag in der Kette (ADR-026).
    [eintrag] = [e for e in falldaten.kette(fall)["entscheide"] if e.get("gate") == "A-Q1"]
    assert eintrag["schluesselklasse"] == "simulation"
    assert eintrag["rolle"] == VA


def test_alte_rollenwerte_ohne_ebene_gelten_nicht_mehr(fall, tmp_path):
    key = tmp_path / "va.key"
    fp = schluessel_anlegen(key)
    ordnung = ordnung_schreiben(tmp_path / "ordnung.json", {
        VA: {"schluessel_sha256": fp, "schluesselklasse": "simulation", "gates": ["A-Q1", "A-M1", "A-M2", "A-M3", "A-M4"]},
    })
    ergebnis = _annahme(fall, key, ordnung, "--rolle", "mensch")
    assert ergebnis.exit_code == 2
    assert "keine Rollenkennung mit Ebene" in ergebnis.errors[0]["message"]


def test_schema_1_ordnung_wird_mit_hinweis_abgewiesen(fall, tmp_path):
    alt = tmp_path / "alt.json"
    alt.write_text(json.dumps({"schema_version": 1, "rollen": {
        "plv-va": {"schluessel_sha256": "0" * 64, "gates": ["*"]}}}), encoding="utf-8")
    _, _, fehler = lade_zeichnungsordnung(str(alt), fall)
    assert fehler and "ADR-018" in fehler[0]


def test_altsnapshot_schema_6_bleibt_lesbar():
    """Die sechzehn Snapshots des zweiten Baldrian-Laufs sind eine
    ausgewiesene Ausnahme: gueltig, gepinnt, nicht nachsigniert."""
    daten = {
        "schema_version": 6, "command": "gate_entscheid", "gate_version": "0.6.0",
        "gate": "A-M1", "entscheid": "angenommen", "entscheider": "plv-aktuar",
        "rolle": "mensch", "begruendung": "x", "fall": "f",
        "artefakt_hashes": {"eingang.json": "ab" * 32, "abgeleitet/abox/abox.json": "cd" * 32},
        "system": {"branch": "b", "commit": "c", "dirty": "nein", "quellcode_sha256": "ef" * 32},
        "vorgaenger": [], "entschieden_am": "2026-09-01T10:00:00+00:00",
        "fall_scope": "bestand", "pflichtbelege": {"aktuartest": ["ab" * 32]},
        "freigabe": {"schluessel_sha256": "cd" * 32, "signatur": "ef" * 32,
                     "verfahren": "hmac-sha256-v1"},
    }
    daten["snapshot_sha256"] = p9_snapshot_sha256(daten)
    assert P9Snapshot.validate_payload(daten) == []

    # Derselbe Inhalt als Schema 7 ohne Zeichnung ist keine Annahme.
    neu = dict(daten, schema_version=7, gate_version="1.0.0", rolle=VA)
    neu.pop("snapshot_sha256")
    neu["snapshot_sha256"] = p9_snapshot_sha256(neu)
    fehler = P9Snapshot.validate_payload(neu)
    assert any("requires zeichnung" in f for f in fehler), fehler
    # Und eine Rolle ohne Ebene faellt in Schema 7.
    neu["rolle"] = "mensch"
    assert any("role id with its level" in f for f in P9Snapshot.validate_payload(neu))


def test_entscheide_ohne_ordnung_entscheidet_nichts(fall, capsys):
    from rechner_pipeline.ontologie import entscheide

    rc = entscheide.main(["--fall", str(fall), "--diskrepanz", "x#y", "--wert", "1",
                          "--entscheider", "X", "--begruendung", "y", "--rolle", VA])
    assert rc == 2
    assert "Alt-Weg" in capsys.readouterr().err


def test_behauptete_rolle_mit_schluessel_ohne_ordnung_nimmt_nicht_an(fall, tmp_path):
    """Der Alt-Weg des Vier-Rollen-Modells: Schluessel da, Rolle behauptet,
    keine Ordnung — vorher eine gueltige Annahme, jetzt die Sperre."""
    key = tmp_path / "va.key"
    schluessel_anlegen(key)
    ergebnis = gate_entscheid.main([
        "--fall", str(fall), *linie_args(fall), "--gate", "A-Q1", "--entscheid", "angenommen",
        "--rolle", VA, "--entscheider", "fachrolle", "--begruendung", "geprueft",
        "--repo-root", str(REPO_ROOT),
        # Der Vorstand im Ring: die Linie hat zwei Glieder (Pruefrunde G, G09).
        "--freigabe-schluessel", str(fall.parent / VORSTAND_SCHLUESSEL_DATEI),
        "--freigabe-schluessel", str(key),
    ])
    assert ergebnis.exit_code == 20
    assert ergebnis.errors[0]["code"] == "zeichnung"
    assert "ADR-018" in ergebnis.errors[0]["message"]
    assert list((fall / "entscheide").glob("A-Q1-*.json")) == []


# --------------------------------------------------------------------------- #
# Review T22-07: Simulation ohne Mandat ist keine Besetzung
# --------------------------------------------------------------------------- #

def test_simulierte_rolle_ohne_mandat_wird_gesperrt(fall, tmp_path):
    """Nachweis des Reviews: accept_exit 0, key_class simulation,
    mandate_present False — die zentrale Aussage von ADR-018 war nicht
    durchgesetzt. Mutationsprobe: die Sperre im Gate entfernen -> rot."""
    key = tmp_path / "va.key"
    fp = schluessel_anlegen(key)
    ordnung = ordnung_schreiben(tmp_path / "ordnung.json", {
        VA: {"schluessel_sha256": fp, "schluesselklasse": "simulation", "gates": ["A-Q1", "A-M1", "A-M2", "A-M3", "A-M4"]},
    })
    ergebnis = _annahme(fall, key, ordnung)
    assert ergebnis.exit_code == 20
    assert ergebnis.errors[0]["code"] == "mandat"
    assert "Mandat" in ergebnis.errors[0]["message"]
    assert list((fall / "entscheide").glob("A-Q1-*.json")) == []


def test_menschliche_rolle_braucht_kein_mandat(fall, tmp_path):
    key = tmp_path / "va.key"
    fp = schluessel_anlegen(key)
    ordnung = ordnung_schreiben(tmp_path / "ordnung.json", {
        VA: {"schluessel_sha256": fp, "schluesselklasse": "mensch", "gates": ["A-Q1", "A-M1", "A-M2", "A-M3", "A-M4"]},
    })
    ergebnis = _annahme(fall, key, ordnung)
    assert ergebnis.exit_code == 0
    snapshot = json.loads(Path(ergebnis.paths["snapshot"]).read_text(encoding="utf-8"))
    assert "mandat_sha256" not in snapshot["zeichnung"]


def test_schema_verweigert_simulation_ohne_mandat_im_lesepfad():
    """Auch ein fremd erzeugter Snapshot kommt nicht durch: Das Schema
    selbst verlangt das Mandat bei Schluesselklasse simulation.
    Mutationsprobe: die Schema-Regel entfernen -> rot."""
    from rechner_pipeline.models.schemas import P9Snapshot

    basis = {
        "schema_version": 7, "gate": "A-Q1", "entscheid": "angenommen",
        "rolle": VA, "entscheider": "x", "begruendung": "y",
        "fall": "f", "entschieden_am": "2026-09-06T00:00:00+00:00",
        "artefakt_hashes": {}, "vorbedingungen": {}, "pflichtbelege": {},
        "systemstand": {}, "gate_version": "1.0.0",
        "zeichnung": {"rolle": VA, "ordnung_sha256": "ab" * 32,
                      "schluesselklasse": "simulation"},
    }
    fehler = P9Snapshot.validate_payload(basis)
    assert any("mandat_sha256" in f for f in fehler), fehler
    mit_mandat = {**basis, "zeichnung": {**basis["zeichnung"], "mandat_sha256": "cd" * 32}}
    assert not any("mandat" in f for f in P9Snapshot.validate_payload(mit_mandat))


def test_entscheide_verweigert_simulation_ohne_mandat(fall, tmp_path, capsys):
    from rechner_pipeline.ontologie import entscheide as entscheide_cli

    key = tmp_path / "va.key"
    fp = schluessel_anlegen(key)
    ordnung = ordnung_schreiben(tmp_path / "ordnung.json", {
        VA: {"schluessel_sha256": fp, "schluesselklasse": "simulation", "gates": ["A-Q1", "A-M1", "A-M2", "A-M3", "A-M4"]},
    })
    code = entscheide_cli.main([
        "--fall", str(fall), "--diskrepanz", "D-gibt-es-nicht", "--wert", "1",
        "--entscheider", "x", "--begruendung", "y",
        "--zeichnungsordnung", str(ordnung), "--freigabe-schluessel", str(key),
    ])
    assert code == 2
    assert "Mandat" in capsys.readouterr().err
