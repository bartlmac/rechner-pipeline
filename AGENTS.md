# AGENTS.md

Shared, CLI-neutral instructions for coding agents working in this
repository. Deep-dive: `ONBOARDING.md`, architecture and ADRs in
`docs/architektur/`, role catalog in
`docs/architektur/skill-architektur.md`.

## Working Agreements

- LLM agents propose (one pre-digested source each); deterministic code
  decides (merge, coverage, comparison, transformation, acceptance);
  humans decide contradictions between sources and every acceptance
  gate (A-Q1/A-O1/A-K2/A-M1 to A-M4). No LLM path inside any gate.
- The Python package is deterministic and SDK-free. Do not add OpenAI,
  Anthropic, LangGraph, provider, token, or hosted-agent runtime paths
  to `src/`; do not add network, subprocess, dynamic execution, or
  credential-reading paths to generated code.
- Do not use RPC calls. The portable baseline is local files plus plain
  shell commands; do not add MCP/RPC workflow paths.
  The sole exception under [ADR-034](docs/architektur/adr-034-herdr-orchestrierung.md#erlaubnis-für-lokale-herdr-rpc)
  allows only `agent/programmleitung` to use the local Herdr CLI and
  session socket within its own workspace. It may open panes and start
  specialist sessions, send task references and follow-up questions,
  read session status and handoffs. Once the work is complete, it may
  close only the specialist panes it opened. Access to other sessions, remote
  access and operating human approval dialogs are prohibited.
- Do not reinvent established mechanisms; prefer the existing toolbox,
  gate, and skill patterns.
- Tests before every commit (full suite), named staging (never
  `git add -A`), pushes are done by the human maintainer only.
- No real names of team members, clients, or suppliers in tracked files
  or commit messages — use roles instead. Enforced by
  `tests/test_klarnamen.py` (hash-based, so the check itself carries no
  names); authorship fields (`pyproject.toml`, `LICENSE`) are the
  documented exception — a role would be wrong there. Commit messages
  written before the check existed are a documented exception too: the
  maintainer decided against rewriting a pushed branch's history
  (2026-09-04, external review finding T19-06), because a rebase would
  break the merge plan's "additive only" rule for every branch built on
  it. New commits follow the rule.
- The five agent roles of the KI-Tool (ADR-018: `agent/aktuariat`,
  `agent/architektur`, `agent/rechenkern`, `agent/programmleitung`,
  `agent/betrieb`) are defined under `.claude/agents/` and mirrored in
  `.agents/agents/`
  (parity test-enforced). They prepare and hand over; they never sign a
  human gate.
- Use the repo-scoped skills in `.agents/skills/` when running Codex and
  `.claude/skills/` when running Claude. The two trees are mirrored and
  their parity is test-enforced (`tests/test_agent_workflow_docs.py`);
  do not move, rename, or weaken either side.

## Agent task and handoff contract (ADR-032)

The full contract in this section applies to mandated work of the five
KI-Tool agent roles and to case work. Operations-role work is role work
even without a migration case; development performed by a specialist
role remains role work. Independent development, general exploration,
and pure documentation outside such a role/case task follow the general
repository rules and the applicable skill, but do not obligatorily require
the full role/case task and handoff contract. This scope clarification
does not extend source access, gate authority, or mandate/write rights.

- Every task within this scope names its ID, working mode (`Fall`, `Entwicklung`, `Betrieb`),
  role, required skills and phase references, permitted procedural/schema
  documents, permitted registered factual inputs, allowed output paths,
  deterministic checks, human stop point and handoff recipient.
- Load the required skills before the first substantive step. If the host
  has no skill tool, read the explicit local skill file and report that
  fallback. A denied skill is a blocker, not permission to bypass a denial
  by reading its file. Missing instructions or contradictory mandates:
  stop and ask. Selection follows the work type in
  `docs/architektur/skill-architektur.md`, not the role name alone.
- Procedural/schema documents are separate from factual sources. Each
  extraction task sees EXACTLY ONE source's pre-digested data for one
  generation, never another extraction's result. The deterministic merge
  is a separate step. No implicit input channel is introduced.
- Return task ID, loaded skills/references and loading method, artifacts,
  executed checks and results, unexecuted checks, open questions and stop
  reason. Loading is not proof of application; self-report is not an
  execution record or an acceptance.
- Direct reading is limited to the permitted named procedural/schema
  documents and registered factual inputs of the mandate. Decision
  evidence under `entscheide/` is read only when the mandate names it
  explicitly; the single named case is the programme lead reading the
  tip of the case mandate A-M6 it is mandated with. There is no general
  read release for `entscheide/` or `eingang/`.
- No role mutates `eingang/` or `entscheide/` directly (ADR-002); the
  existing authorized system commands keep their provenance and
  authority checks. A read permission is not a write permission, and a
  named evidence does not open the rest of the case.
- Programme leadership runs the main session and assigns bounded role
  tasks. Native discovery/delegation must be verified per host/version.
  If unavailable, the human starts a role session with the same task and
  explicit local-file handoff. No nested delegation is required.
- `.codex/agents/` and `.opencode/agents/` carry thin native adapters that
  point to the shared `.agents/agents/` roles. Those pointers instruct
  reading; they do not technically preload a role. No model/provider or
  credential config is added. Existing mirror parity remains mandatory.
- During a running migration only `agent/rechenkern` may change the kernel,
  temporarily for check calculations or permanently as a proposal; a permanent
  change takes effect only with A-K2 by `mensch/rechenkern` (ADR-018,
  addendum 2026-11-18). The other agent roles present the change they need.
  A separate development session or developer mandate does NOT lift the
  agent write prohibition for the T-Box during a running migration.
  Migration-driven code work additionally follows
  `integriere-migrationsinkrement`. Gate authoring additionally follows
  `author-rechner-toolbox-gate`; it does not replace the general rules of
  `entwickle-im-zielsystem`. Humans still decide every human gate.

## Repo Map (what an agent needs to know first)

- **The tree is ordered by levels, and holds no infrastructure**
  (ADR-028, ADR-027). The system: the migration system in
  `src/rechner_pipeline` (`gates`, `ontologie`, `spez`, `quellen`, `qa`,
  `models`, `fall.py`), the agent roles under `.claude/` and `.agents/`,
  and `system/` (live-run tools, migration-concept template). The PLV
  object: `kern`, `bestand`, `betrieb`, `cashflow`, `plv_soll`,
  `plv_finanzdaten`, `finanzen` and `plv/` (signed documents,
  configs, runtime image, website sources). The
  Baldrian object, i.e. the migration: `migrationen/baldrian/`
  (deliveries, case file, reports). Simulation: `werkzeuge/` (world
  routines, source system, document engine, website tools) and the
  generator modules in `bestand` and `betrieb` that the layer map assigns
  to it. Runtime artefacts: `pakete/` only. `tests/`, `docs/` and
  `dev-docs/` cut across. A recorded case replays from a pre-case state
  in the same layout (tag `fall3-vor-ebenen`, ADR-028). Cut changes
  along these lines: changes to several levels go into one pull request
  only if `main` would be unexplained with just one part; the website
  never travels with the rest.
- **Accepted objects do not change silently.** The kernel state (the
  `kern` package, the frozen reference values, the
  Grundsatzdokumentation) and the Tarifwerk (`plv/tarifplaene`, the
  portfolio configs) are signed (A-K2, A-T1). A recorded case replays
  on its own recorded commit (`tests/test_pakete.py`, ADR-027 addendum
  2026-12-03). Touching one of them — even a docstring in `kern/` — is a
  change of the target system and needs acceptance in the line. Regression
  proves the recorded case's results unchanged on the current kernel;
  record the package again only when those results actually change and
  the human has decided the change. Do not do it as a side effect.
- **Layer map** (import allowlist enforced by
  `python -m rechner_pipeline.ontologie.code_karte`):
  `quellen -> ontologie -> spez -> kern -> bestand -> qa -> gates`.
- **Node annotation is mandatory:** every module and test file declares
  its ontology node in the docstring (`Knoten: klv/tg2015`); a building
  block without a node is a hard drift error
  (`python -m rechner_pipeline.ontologie.code_index --tests tests`).
- **Cases** live in `faelle/<name>/` (gitignored): `eingang/` holds
  registered sources under a SHA-256 register (never silently
  overwritten — the provenance chain starts here), `abgeleitet/` holds
  everything regenerable, `entscheide/` holds append-only human
  decisions. The system is demonstrated on the fictitious insurer
  Pfefferminzia LV (PLV); `plv/configs/` holds its portfolio configurations
  (TOML, suite-loaded), `tests/fixtures/` holds synthetic source
  workbooks for extraction tests, and `migrationen/baldrian/lieferungen/`
  ships the showcase deliveries of fictitious ceding insurers (freight to
  register into a case, possibly with deliberate errors — finding them is
  the demonstration). There is no implicit input channel: nothing reads
  `migrationen/baldrian/lieferungen/` automatically; sources enter a case
  only through explicit registration.
- **Docs have one home each:** architecture and ADRs in
  `docs/architektur/`; the normative maths and numerics of the kernel in
  `plv/mathematik/grundsatzdokumentation.md` — maintained here, with
  the kernel following it, including the migration entry and the
  correction layer in its section 9; Tarifplaene in
  `plv/tarifplaene/` carry the per-product elaboration and never
  repeat the shared backbone (guarded by
  `tests/test_tarifplan_struktur.py`); how the showcase portfolios are
  GENERATED — third-order experience assumptions, simulation tooling —
  in `docs/simulation/`, never in the actuarial documents, because in a
  real company reality drives the portfolio, not a model; the
  project-side migration procedure in `system/migrationskonzept/`
  (template; the filled instance lives in the case workspace); planned
  work that is recognised but not built in `dev-docs/`; team
  agent instructions here; private notes in `docs-local/` (never read
  those or `simulation/` unless the human explicitly points you there —
  they are the maintainer's staging areas). Commands and flags belong
  in the skills, not in the concept documents.
- **Parallel migrations share one kernel trunk** (ADR-007): code
  changes during a migration are small node-bound increments; landing
  requires the full suite green including every case's frozen reference values.

- The standard suite checks the fast package bindings. Full historical replay
  and kernel regression run on request: set `PLV_TEST_NACHFAHRWELT` to a prepared
  disposable world or `PLV_TEST_VOLLNACHFAHRT=1` to build one. Otherwise the heavy
  test is visibly skipped with its reason. The manual CI workflow is
  `Paketnachfahrt auf Anforderung`; A-K2 still requires the tool's regression
  evidence. The standard CI keeps full Git history for the fast bindings.

## Common Commands

- Install for development (the same pinned way CI uses; `pip install -e
  ".[dev]"` alone resolves the transitive set freshly and is NOT the
  documented way): `python -m pip install -r requirements-dev.txt`
  followed by `python -m pip install -e . --no-deps`. Reference
  environment is Linux + CPython 3.11; off Linux, run the suite in the
  development container (`deploy/dev/Dockerfile`, `.devcontainer/`) —
  the code is not hardened for other operating systems.
- Run tests: `python -m pytest -n 12 --dist loadfile` (ADR-019). The
  full suite is still the pre-commit condition, but it now takes about
  seven minutes instead of twenty; `-n 12 --dist loadfile` gives one
  test FILE to one worker, so the module-scoped fixtures stay intact.
  Plain `python -m pytest` still works and is what CI uses.
  Do not touch the working tree while a suite runs in it, and never let
  a test write inside the repository (use `tmp_path`): every run is
  watched (`tests/baumwaechter.py`), and a tree that changes during the
  run turns the run red even if every test passed — read the
  `Baumwaechter` line above the result line.
  Partial runs while building (never as a substitute for the full suite
  before a commit):
  `python -m pytest -m "not langsam"` — everything except the measured
  heavyweights; `python -m pytest -m system_betrieb` — one NODE line
  (markers are derived from the `Knoten:` annotations, so the vocabulary
  is klv, bu, system_betrieb, system_bestand, system_assurance,
  system_entscheid, system_architektur, system_gates, system_fall,
  system_skills, klv_tg2015, klv_tg2012 — a LAYER name such as `kern`
  selects nothing and says so only by running empty; see
  `tests/conftest.py`);
  `python -m pytest $(git diff --name-only | python -m
  rechner_pipeline.ontologie.impact | python -c "import json,sys;
  print(' '.join(json.load(sys.stdin)['pytest_args']))")` — exactly the
  test modules the changed files can reach.
  Only ONE suite per working tree at a time, and wrap concurrent runs in
  `flock /tmp/suite.lock` (bundle several modules into ONE call — many
  short calls starve a long one).
- Case workspace:
  `python -m rechner_pipeline.fall anlegen --fall faelle/<name>`,
  `... registrieren --fall faelle/<name> --datei <quelle>`,
  `... status --fall faelle/<name>`.
- Migration pipeline (ontology as the only stage interface; see
  `docs/architektur/migrations-pipeline-v01.md`):
  `python -m rechner_pipeline.gates.extract` (P-Q1, pre-digest a
  workbook), `python -m rechner_pipeline.quellen.bestand_profil`
  (column profile of a delivered portfolio extract — transformation
  agents read this, never the raw CSV),
  `python -m rechner_pipeline.gates.abox_validate` (P-Q3),
  `python -m rechner_pipeline.quellen.tafel_import`,
  `python -m rechner_pipeline.gates.generation_golden` (P-K1),
  `python -m rechner_pipeline.ontologie.entscheide` and
  `python -m rechner_pipeline.gates.gate_entscheid` (human gates, P9
  snapshots). Agents never resolve discrepancies as final; provisional
  resolutions carry `vorlaeufig=true` and block human acceptance. Who
  signs is determined from the key via the Zeichnungsordnung (ADR-018:
  roles `mensch/<funktion>` sign, `agent/<name>` roles only prepare and
  may reject; the key class `mensch`/`simulation`/`agent` is recorded
  in every snapshot).
- Migration controlling: the two-reporting-date suite engine
  (`rechner_pipeline.qa.migrationssuite`) runs only through
  `python -m rechner_pipeline.gates.migrationssuite_lauf`, which takes the
  tariff rules from the case's Spez (ADR-024 addendum; the engines of the
  suite and of the actuarial test carry no default for any tariff rule);
  the HTML acceptance report is `rechner_pipeline.gates.abnahmebericht`;
  both are driven by the `pruefe-migrationscontrolling` skill (gate A-M4).
- Actuarial test (precedes A-M4): THREE separately signed acceptances —
  `A-M1` Stichtagstest, `A-M2` Verlaufstest, `A-M3`
  Geschaeftsvorfalltest. Per contract a LIST of check points
  (`rechner_pipeline.qa.aktuarieller_test`), each with its own sample and
  criteria (`rechner_pipeline.qa.testprofil`); no interpolated
  comparison, no summation. Sub-annual points are admissible only with a
  business event as the occasion — there the mixing convention IS the
  subject of the check. Run by `rechner_pipeline.gates.aktuartest_lauf`
  (rules from the Spez), rendered by
  `python -m rechner_pipeline.gates.aktuartest --abnahme A-M1|A-M2|A-M3`,
  driven by the `aktuartest-durchfuehren` skill.
- Migration entry (ADR-012, Grundsatzdokumentation section 9): the
  correction layer computes in `rechner_pipeline.kern.korrekturschicht`.
  It is NOT a second engine — the collapse form arises from the existing
  Thiele recursion by dropping the value-continuous transitions, which is
  why lapse assumptions cannot influence the calibration factor.
- Portfolio module: `python -m rechner_pipeline.bestand.cli_fortschreibung`
  (GeVo stream to Parquet), `python -m rechner_pipeline.bestand.cli_report`
  (self-contained HTML report; `--bis` is the simulation horizon,
  `--stichtag` splits history from projection — default:
  `meta.referenzstichtag` from the config),
  `python -m rechner_pipeline.gates.bestand_validate` (P-B1).
- Daily operations of the showcase insurer (concept
  `docs/simulation/tagesbetrieb.md`; package `rechner_pipeline.betrieb`,
  layer `betrieb/`): `python -m rechner_pipeline.betrieb.tageslauf --stand
  <daten> [--heute <ISO>] --schluessel <key> --zeichnungsordnung <ordnung>`
  runs one day (catch-up of missed days, daily new business, roll-forward,
  day journal, P-B1 guard via the engine, month-end close, protocol line
  signed with the operations key, role `betrieb/tageslauf`, key class
  `betrieb`, ADR-018 addendum 2026-09-30); `python -m
  rechner_pipeline.betrieb.uebernahme --stand <daten> --fall <faelle/name>
  --stichtag <ISO> --freigabe-schluessel <vorstand-key>
  --freigabe-schluessel <aktuariat-key> --freigabe-schluessel <betrieb-key>
  --betriebsschluessel <key> --zeichnungsordnung <ordnung> --linie <linie>`
  registers a migrated portfolio as a
  dated, signed intake — only with an accepted intake acceptance A-B2
  (ADR-022; the key ring holds the board's key for the links of the line,
  that of `mensch/aktuariat` for A-M1/A-M4 and that of `mensch/betrieb` for
  A-B2): the intake has three steps, `python -m
  rechner_pipeline.betrieb.zugangsprobe --stand <daten> --fall
  <faelle/name> --stichtag <ISO> [--bis <ISO>] --schluessel <key>
  --zeichnungsordnung <ordnung> --freigabe-schluessel <vorstand-key>
  --freigabe-schluessel <aktuariat-key> --linie <linie>` (two
  deterministic runs on a copy of the store, with and without the intake;
  their difference against the accepted portfolio is the evidence
  `abgeleitet/berichte/zugangsprobe.json`), then `gates.gate_entscheid
  --gate A-B2` (signed by `mensch/betrieb`; `agent/betrieb` can only
  reject), then the registration; the day run checks the acceptance
  against the store state when the intake is taken up, and config, kernel
  and code state when it actually enters; `python -m rechner_pipeline.betrieb.seite --stand
  <daten> [--paket <dir> --anker <dir> --betriebsschluessel <key>
  --zeichnungsordnung <ordnung>]` renders "Bestand heute" and exports the
  stand package that `werkzeuge/falldaten.py --stands-paket` consumes.
  Tests get the operations key via the session seam
  `tageslauf._STANDARD_BETRIEBSZEICHNUNG` and an intake acceptance via
  `uebernahme._STANDARD_ZUGANGSABNAHME` (tests/conftest.py,
  tests/zugangsabnahme_testhelfer.py). Runtime environment and image:
  `plv/betrieb/`. Setting up a world (store, line, first acceptances,
  optionally its own keys) and starting a case in it: `werkzeuge/welt/`.
  Recorded cases for deterministic replay live in `pakete/`; they carry
  the resolution of their case, so a session that runs one of these
  cases live does not read there.
- Navigate and scope changes via the ontology index (ADR-005;
  fundstellen are derived, not searched):
  `python -m rechner_pipeline.ontologie.code_index --tests tests`,
  `python -m rechner_pipeline.ontologie.code_karte`,
  `git diff --name-only | python -m rechner_pipeline.ontologie.impact`
  (informational — CI and the pre-commit rule still run the FULL
  suite), `python -m rechner_pipeline.ontologie.landkarte
  --format mermaid|dot|graphml --umfang schichten|knoten|modul --out <datei>`.

## Codex Entry Points

- Interactive repo work: start Codex from the repository root so this
  `AGENTS.md` and `.agents/skills/` are discovered.
- Headless repo work:
  `codex exec --cd . --sandbox workspace-write --ask-for-approval on-request "..."`.
- For a full migration case through the ontology pipeline, invoke
  `$migrationsfall-durchfuehren`; its Stage-1 extraction agents follow
  `$extrahiere-quellfragment`; portfolio-extract mappings follow
  `$transformiere-quellbestand`.
- Fachliche Konflikte are PREPARED with `$bereite-fachkonflikt-auf` and
  DECIDED by humans; the actuarial test is prepared with
  `$aktuartest-durchfuehren` (decision: human gate A-M1) and migration
  controlling with `$pruefe-migrationscontrolling` (decision: human
  gate A-M4; A-M1 precedes A-M4). A-M4 also requires that the state the
  case runs on is accepted: kernel state A-K2 (presented by
  `agent/rechenkern` with `gates.kernstand_belegen`, signed by
  `mensch/rechenkern`), T-Box state A-O1 (presented by
  `agent/architektur` with `gates.stand_belegen tbox`, signed by
  `mensch/architektur`) and the PLV tariff work A-T1 (presented by
  `agent/aktuariat` with `gates.tarifwerk_belegen`, signed by
  `mensch/aktuariat`). Each is accepted ONCE outside any case in the
  line area (`linie/`, gitignored; `gate_entscheid --linie`, ADR-025);
  a case signs only what it changes and otherwise refers to the current
  acceptance via `gates.stand_belegen verweisen --linie` ("keine
  Aenderung"). The opening portfolio of a store (A-B3, presented by
  `agent/betrieb` with `betrieb.anfangsbestand belegen`, signed by
  `mensch/betrieb`, bound with `betrieb.anfangsbestand binden`) is
  required by the daily run after the build run. The line is MANDATORY
  (ADR-025, addendum 2026-10-01): every decision names `--linie`, signing
  happens only under the tip of the signing-order version line, and every
  reader that relies on an acceptance holds it against the order it was
  signed under, and against every later link of ITS line that reduces the
  signing role: such a link carries the board's signed declaration per
  reduced role (`stand_belegen ordnung --fruehere-zeichnungen
  <role>=gueltig|verfallen`, mandatory, no default) — `verfallen` voids
  every earlier signature in the LINE of that role (its earlier names and
  keys, continued over the same name or the same key, also after an earlier
  `gueltig`), whenever it was made (for the board: every case mandate A-M6
  and everything resting on it), `gueltig` keeps those signed before the
  link; read the consequence of both answers first with `stand_belegen
  ordnung ... --vorschau` (writes and signs nothing, ADR-025 addendum
  Pruefrunde I). Every `--repo-root` must be the tree of
  the package that is executing, and is refused if a bytecode file the
  interpreter would load under that package is not the code of its source
  (remedy: delete the package's `__pycache__`). Without a line nothing is
  signed and nothing relied on
  (the nightly run, which relies on no snapshot, excepted)
  (`models.ordnungslinie`; its root role is the board, `mensch/vorstand`,
  which signs order changes A-Z1 and case mandates A-M6, never a
  technical acceptance). A case starts with the signed CASE MANDATE
  A-M6 (presented with `gates.fall_belegen auftrag`, signed by the
  board): it binds the delivery (`eingang.json`), names the case's
  programme lead (`mensch/programmleitung`, role and key fingerprint)
  and the mandates of simulated roles; every other acceptance in the
  case requires it, and `agent/programmleitung` does not start a case
  without it. A failing case ends with the signed CASE ABORT A-M5
  (presented with `gates.fall_belegen abbruch`, signed by the programme
  lead with the right the mandate gives it); afterwards nothing in the
  case can be signed (ADR-026). Since 2026-12-03, the A-K2 regression record is
  produced by `gates.kernregression_lauf`
  from two complete package exports and an independently reconstructed
  portfolio inventory. New acceptances require that record and the last
  successful run ledger. The historical exception remains readable in its
  pinned code state; it is not produced for new acceptances.
  During a running migration (from the signed case order A-M6 to the
  migration acceptance A-M4 or the case abort A-M5) `agent/rechenkern` may
  change the kernel: temporarily for check calculations or permanently as
  a proposal to extend it. A permanent change lands as an increment under
  ADR-007 (`$integriere-migrationsinkrement`) and takes effect only when
  `mensch/rechenkern` signs A-K2. The other agent roles do not change the
  kernel; they present the change they need. No agent writes to the T-Box
  during a running migration: it presents the change, `mensch/architektur`
  reviews the diffs and signs A-O1 (ADR-018, addenda 2026-10-01 and
  2026-11-18).
- For implementation work in `src/`/`tests/`, follow
  `$entwickle-im-zielsystem` (the architecture rules there are
  non-negotiable); code changes during a running migration additionally
  follow `$integriere-migrationsinkrement` (ADR-007). Quality-assure
  finished blocks with `$teste-adversarial`. Every external review round
  runs its full pattern: calibrate the attacker blind on the pre-fix
  state, a red test before each fix, a ratchet and a mutation probe per
  fix, a blind attack on the fixed state; "closed" is said only after a
  round without a confirmed finding, never under a deadline. Documentation follows
  `$dokumentiere-system`; new toolbox gates follow
  `$author-rechner-toolbox-gate`. Role catalog:
  `docs/architektur/skill-architektur.md`.
