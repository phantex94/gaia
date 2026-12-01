# gaia

Rules for every plugin in this repo: `plugins/qstack/`, `plugins/compute-graph/`, `plugins/auto-research/`.

## Project Policy Hook (qstack)

Facts observed at commit `624d4fa`, plus the human's decisions in `docs/intent/GAIA-8-hook-intent-folder.yaml`.
**OPEN** means no evidence yet: ask the human, never guess.

1. **Stack & Reference Style**
   - Languages: Python (`auto-research`, `compute-graph`), Node `.mjs` (qstack attention helper), TSX (`compute-graph` hooks); skills and references are Markdown, contracts are YAML and JSON Schema.
   - Third-party Python imports: PyYAML (`auto-research`, `compute-graph`) and jsonschema (`auto-research`, see its `requirements.txt`). Python is run with `uv run --no-project` in the check; there is no root `pyproject.toml`.
   - Reference exemplar modules: **OPEN**.
   - Forbidden dependencies: **OPEN**.

2. **Package Layers & CLI**
   - Allowed-import table and layer checker: none in the repo. `plugins/auto-research/references/domain-contract.md`: the Core imports the adapter registry, not domain metrics.
   - No repo-wide CLI. Entry points:
     - `python plugins/auto-research/scripts/researchctl.py <command> --workspace <dir> [--params <json>] [--execute]`; dry-run by default.
     - `uv run -q --script plugins/compute-graph/scripts/compute_graph.py <json|check|html> <target>`
     - `node plugins/qstack/skills/attention/scripts/cli.mjs schedule <file.json>`; advisory only.

3. **Intent & Design Sources**
   - Intent folder: `docs/intent/`; file name: `GAIA-<n>-<slug>.yaml`
   - Auto Research design sources; on conflict the earlier one wins:
     1. gaia/7 closing-note follow-ups: `/Users/frank/.herdr-projects/data/tasks/gaia/7/closing-note.md`
     2. gaia/7 report: `/Users/frank/.herdr-projects/reports/gaia/7/report.md`
     3. Repo references: `plugins/auto-research/README.md` and `plugins/auto-research/references/`. They describe the current state, not the target design.
     4. Notion: background only.
   - Sources 1 and 2 are outside git, on the human's machine. If one cannot be read, stop and ask.
   - Design-source order for qstack and compute-graph: **OPEN**.
   - Round 3 for the Auto Research Core shows the data model, state machine and permissions, not a trading `graph.yaml`.
   - Repo-specific medium+ triggers: **OPEN**. qstack's default triggers apply.
   - Docs language for intent values: English (keys stay English).

4. **Storage, Identity & Project-Specific Policies**
   - Auto Research Core: use the equivalent check in the table. Domain packs that compute on data: PIT and Batch == Step apply unchanged. Plans and verification name both checks and how each applies; never silently skip either.

     | qstack check | Equivalent check for the Core |
     | :--- | :--- |
     | PIT (`Zero-Lookahead`) | Only data inside the authorized window is visible; sealed data cannot be read. |
     | Batch == Step | Replaying the same record log rebuilds the same state. |

     These are requirements for later slices. Passing today's tests does not prove either one.
   - Identity: no hashes in any form (no content hashes or hash checks, no hash-like ids). Use readable sequence ids.
   - Known deviation (GAIA-8 O1): `configs()` in `plugins/auto-research/scripts/researchctl.py` puts a SHA-256 fragment in `contract_id`, which is also part of `stable_key`. Do not copy or extend it; a later slice fixes it.
   - Data roots: no research or production data root in the repo. `researchctl.py` writes to the folder given by `--workspace`; `plugins/auto-research/.gitignore` ignores `.research/`.
   - Retention and lineage: the Auto Research `records` table is append-only (update and delete triggers). Repo-wide retention rules: **OPEN**.

5. **Ops Static Facts**
   - gaia has no production. "None" below means it does not exist here; it never grants permission.
   - Real execution hosts belong to each project's territory, not to this Hook. Work on one needs that project's own ops facts; if they are missing, ask.
   - `ops.hosts`: none
   - `ops.scheduler`: none
   - `ops.live_roots`: none
   - `ops.production_location_rule`: none
   - `ops.windows`: none
   - `ops.alerts`: none
   - `ops.owners`: none
   - `ops.standing_authority`: none
   - `ops.privileged_steps`: none
   - `ops.scan_budget`: none

6. **External Channels & Compute Guardrails**
   - The three check suites use synthetic data and run locally. gaia's code implements no remote execution.
   - `plugins/auto-research/references/remote-execution.md` describes a remote design. It is a current reference, not the target (section 3). The target remote design is required but not written yet; a later slice defines it with its own confirmed intent. Real hosts stay in each project's territory (section 5).
   - Auto Research ships only the mock adapter; `researchctl.py` refuses any mode except `mock`.
   - Broker or sink connections: none in the repo, so there are no reconciliation limits and no live-write path.

7. **Harness & Workflow Bindings**
   - Host: the herdr-projects board; role and gate map in `docs/herdr-projects/qstack-coordinator.md`. Gate 1B is plan approval.
   - Observed on GAIA-8: branch `work/<n>-<slug>` from `main`, squash-merged PR, human merge approval (`merge.by you`).
   - PR and commit convention: `plugins/qstack/references/pr-convention.md`; no local scopes or extra sections.
   - Gate 2: the task's board `check.command`. GAIA-8's runs these three suites from the repo root, then checks its deliverables:
     ```bash
     (cd plugins/auto-research && uv run -q --no-project --with 'PyYAML>=6,<7' --with 'jsonschema>=4.20,<5' python -m unittest discover -s tests)
     uv run -q --no-project --with pytest --with pyyaml python -m pytest -q plugins/compute-graph/scripts/test_compute_graph.py
     node plugins/qstack/skills/attention/scripts/test_attention.mjs
     ```
