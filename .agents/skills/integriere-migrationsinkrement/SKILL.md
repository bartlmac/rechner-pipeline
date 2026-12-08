---
name: integriere-migrationsinkrement
description: >-
  CI discipline for code changes to the target system during a running
  portfolio migration (ADR-007): small node-bound increments on short-lived
  branches, landing only with the full suite green including every open and closed case's frozen reference values, human merge/acceptance.
  Standard suite checks package bindings; replay and kernel regression run on request;
  A-K2 requires the tool's regression evidence. Trigger when a migration
  requires a code change (kernel, transformation catalog, valuation API)
  or when integrating any increment while one or more migration cases are
  open. Skip for: the content of the change itself
  (entwickle-im-zielsystem), the acceptance decision (human), pushing
  (always the human).
---

# Migrationsinkrement integrieren

## Rolle und Ziel

Du trägst die CI-Disziplin für Code-Änderungen am Zielsystem WÄHREND
laufender Migrationen. Grundlage ist ADR-007
(`docs/architektur/adr-007-parallele-migrationen-ein-kern.md`): ein
Kern, ein Trunk — die Trennung paralleler Migrationen leistet die
Ontologie, nicht Git. Eine Migration ist eine Folge kleiner,
knotengebundener Inkremente, nie ein langlebiger Branch.

## Nicht verhandelbar (aus ADR-007 und den Working Agreements)

- **Branch je INKREMENT** (Lebensdauer Tage), nie je Migration; keine
  Kern-Forks.
- **Knotenbindung**: jedes Inkrement trägt seine Ontologie-Knoten
  (Bausteine UND Tests); neuer knotengebundener Code ist für andere
  Fälle inert, bis eine Spez ihn parametriert.
- **Landung nur mit maschinellem Nicht-Berührungs-Beweis**: die
  GESAMT-Suite ist grün, einschließlich der Referenzwerte und P-K1-Läufe ALLER
  offenen und abgeschlossenen Fälle. "Betrifft die anderen nicht" wird
  bewiesen, nie behauptet.
- **Rückgrat-Änderungen** (Thiele-Rekursion, Tafelwerk, Bestand) sind
  ein Koordinationspunkt: menschliches Go vorab, grüne Gates aller
  Fälle danach.
- **Pro Generation-Knoten höchstens EIN offener Fall** — Kollision ist
  eine menschliche Serialisierungs-Entscheidung, kein Merge-Problem.
- **Don't ship without tests**; Commit erst NACH grüner Suite;
  benanntes Staging (nie `git add -A`); Merge nach menschlicher
  Abnahme; **Push macht der Mensch**.
- **Ein Inkrement am Rechenkern verschiebt den Kernstand** (Code unter
  `kern/`, Referenzwerte, Grundsatzdokumentation —
  `models.kernabnahme.KERNSTAND`), **eines an Tarifplänen oder an der
  Parametrierung der eigenen Generationen das Tarifwerk**
  (`models.tarifwerkabnahme.TARIFWERK`), **eines an der T-Box ihren
  Stand**. Eine Änderung in der Entwicklung (ohne Fall) zeichnet die
  zuständige Rolle im Linienbereich (`gate_entscheid --linie linie`,
  ADR-025): `mensch/rechenkern` A-K2 (Belege `gates.kernstand_belegen
  --linie linie --von <zuletzt abgenommener Stand>`), `mensch/aktuariat`
  A-T1 (`gates.tarifwerk_belegen --linie linie ...`),
  `mensch/architektur` A-O1 (`gates.stand_belegen tbox --linie linie
  ...`). Jeder offene Fall verweist danach neu (`stand_belegen verweisen
  --linie linie`); eine Änderung, die ein Fall erzwingt, zeichnet die
  Rolle im Fall. Vor dem Merge gehört die Abnahme des Inkrements zur
  menschlichen Abnahme; die Regression von A-K2 stammt aus dem echten Regressionsproduzenten
  und seinem erfolgreichen letzten Laufledger. Die frühere Werkzeugausnahme
  bleibt ausschließlich im gebundenen Code historischer Pakete.

## Ablauf je Inkrement

1. Zuschnitt: Was ist das kleinste abnehmbare Stück? Betroffene Knoten
   benennen; `ontologie.impact` für die Berührungsmenge (Tests, Fälle,
   Daten-/Doku-Bindungen) ziehen.
2. Rückgrat berührt oder fremder Fall-Knoten betroffen? STOPP —
   menschliche Koordination vor dem ersten Edit.
3. Implementieren unter `entwickle-im-zielsystem` (Schichtenkarte,
   Knoten-Annotation, Test-Pflicht), Doku-Bindungen nachziehen
   (Landkarte, Tarifplan, ADR wenn Architektur).
4. Gesamt-Suite ausführen; erst bei Grün committen (benanntes Staging,
   ehrliche Commit-Botschaft inkl. Suite-Stand).
5. Abnahme durch den Menschen, Merge, Push durch den Menschen.

## Ausbau (geplant, hier festgehalten)

- Automatisierte CI (z. B. GitHub Actions) mit derselben Regel:
  Landung nur mit Gesamt-Suite plus fallübergreifenden Gates — die
  Integration der O-Gates in die Team-Abnahme ist im Team
  abzustimmen (Rollen-Katalog: Release-/Merge-Vorbereitung).
- Knoten-Lebenszyklus (ADR-007 Regel 4): Status
  `in_migration`/`abgenommen` je Generation-Knoten, sobald in der
  T-Box umgesetzt.

## Abbruchkriterien (STOPP und Mensch fragen)

- Das Inkrement lässt sich nicht klein schneiden (verdeckter Umbau).
- Die Suite eines ANDEREN Falls wird rot — nie "mitfixen", erst
  Koordination.
- Ein Merge-Konflikt auf dem Trunk betrifft fremde Knoten.
- Zwei offene Fälle beanspruchen denselben Knoten.

## Kernregression und Paketbindung (ADR-027)

Die Standard-Suite prüft die schnellen Paketbindungen. Nachfahrt und
Kernregression laufen auf Anforderung: `PLV_TEST_NACHFAHRWELT` nennt eine
vollständig nachgefahrene Wegwerf-Welt, `PLV_TEST_VOLLNACHFAHRT=1` fordert
einen neuen vollständigen Aufbau an. Sonst bleibt der schwere Test sichtbar
mit Grund übersprungen. Der manuelle CI-Lauf heißt
`Paketnachfahrt auf Anforderung`. Die Kernabnahme A-K2 verlangt weiterhin
den Regressionsbeleg des Werkzeugs.

Vor A-K2 zwei saubere, ganze lokale Codebäume bereitstellen. ALT ist bei
einer Nachfahrwelt der NACH-Commit ihres Pakets. NEU ist der vorgeschlagene
Stand. Beide verwenden dieselbe Umgebung und dieselben eingefrorenen Daten.
Das Werkzeug zeichnet nichts; die Auswahl des maßgeblichen Bestands und jede
fachliche Grenze bleiben beim Menschen.

```bash
PYTHON=.venv/bin/python bash werkzeuge/welt/kernregression.sh \
  --alt-baum /tmp/welt/lauf/baum-nach --neu-baum "$PWD" \
  --welt /tmp/welt/lauf \
  --fallquelle /tmp/welt/lauf/baum-nach/faelle/baldrian-klv-tg2015-fall3 \
  --linie /tmp/kernvorlage --out /tmp/kernregression \
  --stichtag 2026-01-01 --stichtag 2026-06-30 \
  --konvention monatsgenau --begruendung "Vorgeschlagenes Kerninkrement"
```

Für ein geliefertes Bestandsabbild statt `--welt` und `--fallquelle` die
beiden Argumente `--bestand /tmp/lieferung` und `--config /tmp/bestand.toml`
angeben. Optional kann dieselbe ausdrücklich benannte Fallquelle zusätzlich
ihre vier historischen QA-Aufträge liefern. Ausgabeordner müssen neu sein.
Jede Abweichung und jeder Fehler hält den äußeren Lauf an. Ein Fehler vor
Ende des Producers hinterlässt einen roten Laufledger. Keine Datei unter
`eingang/` oder `entscheide/` wird geschrieben; der Vorschlag liegt unter
`abgeleitet/kern/` des genannten Fall- oder Linienbereichs.
