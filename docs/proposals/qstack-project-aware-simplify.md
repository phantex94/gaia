# QStack: Project-Aware Simplification (proposal)

**Status:** revised from cross-repo evidence (private board reports and `GAIA-9`), ready for implementation approval. This document makes no skill, template, plugin, repository, or board changes.

## 1. Goal, scope, and non-goals

Make project-aware simplification a routine step before PR handover without weakening confirmed behavior, extension seams, or independent verification.

A simpler implementation removes unnecessary concepts, drifted duplicates, redundant work, and wrong-layer logic while keeping confirmed semantics, clear boundaries, independent oracles, and resource budgets. Shorter code is not automatically simpler.

- **Scope this round (Slice 1 — PR stage only):** PR-stage simplification protocol, compact `simplify:` receipt, minimal optional Policy Hook additions, and `herdr-projects` worker/reviewer instruction bindings.
- **Deferred to later slices:** Design-stage simplification in `/qstack:architect` (Gate 1B) and explicit standalone `/qstack:simplify` whole-repo audits.
- **Non-goals:** no LOC target, quality score, blanket DRY rule, new human gate, hard-blocking `check.command` gate, runtime service, third-party scanner dependency, project-specific rules inside Gaia (repo rules live in each repo's `AGENTS.md` Policy Hook; target repos are cited below only as generic evidence/examples), or hashes in any form (git commit SHAs are recorded values only, never IDs, names, or content-hash schemes; `docs/herdr-projects/README.md:9`). No implementation in this PR.

## 2. PR-stage protocol (and later slices)

### PR-stage workflow (Steps 0–4)

Run after final code or `/qstack:perf` edits and before handover (`mode` delivery boundary and Fast Path alike; Fast Path stays unscored):

0. **Applicability check:** Skip edits and emit a 1-line `not_applicable` receipt for docs/config-only PRs, pre-tagged release PRs, and authorized emergency hotfix windows (private board reports). Read-only/ops tasks gain no code-edit authority.
1. **Context:** Read `<base>...HEAD` plus local changes, confirmed intent/non-goals, and the repo's `AGENTS.md` Policy Hook (canonical implementations, protected paths, extension seams, contract boundaries, verification commands, and exclusions). Inspect actual callers and tests for any exposed symbol before changing or deleting it.
2. **Diff-size-tiered review:**
   - **Small / single-module diff** (below the size threshold, `OPEN` — e.g. ≤ ~50 changed lines or 1–2 files): run a **single-pass** review over the portable checklist below. Do not spawn 3–4 subagents for a 10-line fix (`GAIA-9 report.md:42,48`, private board reports; `~/.gemini/config/skills/simplify/SKILL.md:19-50`).
   - **Larger / cross-module diff:** either fan out read-only subagents over the checklist with single-owner aggregation, or (on Claude Code only) invoke constrained native `/simplify` (§3).
3. **Preserve-filtered apply:** Apply only demonstrably equivalent, in-scope edits that violate no preserve rule (§4). A clean `pass_no_change` result is success. Out-of-scope or ambiguous cleanups become `deferred` notes rather than scope creep.
4. **Re-verify & emit receipt:** If any file changed, re-run the repo's fast local verification commands against the final commit — including suites that incremental repo checks may skip when auxiliary directories change (e.g., a private quant repo where incremental checks skip ops/tooling test suites, private board reports), while avoiding shared remote locks that block concurrent work (e.g., a private optimizer repo where local checks are preferred over a shared-lock remote CI job during cleanup, private board reports). Any later code or `perf` edit invalidates the prior receipt and requires re-running Steps 1–4 on the affected portion. Write the compact `simplify:` receipt (§5) bound to the final verified `HEAD`.

### Portable checklist (main path)

Check the full PR diff against these five prioritized items:

1. **Duplicated code whose copies have drifted apart (check first):** Evidence reviews surfaced real behavioral bugs from diverged copies:
   - A private quant repo (private board reports): one copy of a duplicated CLI date-parsing helper leaked an unhandled parse error with the wrong exit code, while sibling subcommands mapped it to the structured refusal exit code.
   - `GAIA-9 §2`: `plugins/auto-research/scripts/mock_env.py:26-27` `canon()` duplicates `plugins/auto-research/scripts/researchctl.py:64-67` `canonical()` but omits `ensure_ascii=False`, causing `spec_ref` divergence on non-ASCII proposals.
   - A private optimizer repo (private board reports): a config loader and a contract validator disagreed on the refusal code emitted for the same invalid parameter.
2. **Reuse of canonical primitives:** Replace newly duplicated helpers, parameter tables, or hardcoded literals with the repo's authoritative definition when semantics and layer rules match (e.g., a private optimizer repo: a duplicated parameter table and a hardcoded literal duplicating a canonical enum type, private board reports; `GAIA-9 §2`: duplicate axis formatting across `plugins/compute-graph/scripts/compute_graph.py:421-427` and `plugins/compute-graph/hooks/register.tsx:98-102`).
3. **Layer & contract hygiene:** Catch wrong-layer special cases and overloaded tolerance parameters (a private optimizer repo, private board reports), leaky private imports across layers, and unused unapproved placeholder stubs exported on a public API (a private quant repo, private board reports).
4. **Local efficiency:** Eliminate redundant recomputation or repeated disk reads in changed code (e.g., a private optimizer repo: redundant recomputation of discretized allocations inside a post-trade audit, private board reports; `GAIA-9 §2`: uncached static schema reads in `plugins/auto-research/scripts/researchctl.py:60-61,215`) without sacrificing clarity or altering numerical paths.
5. **Project invariants & preserve check:** Verify every proposed edit against the repo's `AGENTS.md` Policy Hook and §4 preserve rules before touching any file.

### Later slices (out of scope for Slice 1)

- **Slice 2 — Design stage (`/qstack:architect`, Gate 1B):** Challenge unnecessary layers/dependencies on typed stubs and graph/state layouts before business code exists; zero business logic.
- **Slice 3 — Explicit cleanup (`/qstack:simplify`):** Scoped audit-only vs authorized apply for targeted debt reduction, ranked by blast radius, under normal QStack risk triage.

## 3. Harness model: portable main path, constrained native adapter

Empirical testing in `$TMPDIR` (`GAIA-9 §6`) and private board reports establish what each installed harness actually supports:

| Harness (tested version) | Built-in `/simplify`? | Observed behavior (`GAIA-9 §6`, private board reports) | PR-stage path |
| --- | --- | --- | --- |
| **Claude Code** (`2.1.333`) | Yes (`code-simplifier` plugin not installed) | `claude -p "/simplify review changes in git diff main...HEAD only"` spawns 4 read-only `Explore` subagents (87–100s, ~$1.10–$1.20 on a 14-line diff). `--permission-mode acceptEdits` edits files directly (self-check `Bash` denied); `--permission-mode plan` is read-only. Free-form Markdown output only. | Portable checklist on small diffs; optional constrained native `/simplify` on non-trivial diffs. |
| **Codex** (`0.172.0`) | No | `codex exec review --base main` is read-only, bug-focused (`"No actionable defects found"` on 3 redundancies), and `--base` is mutually exclusive with custom `[PROMPT]` (exit 2). | Portable checklist (`codex exec`, optional `--output-schema`). |
| **agy** (`1.5.21`) / Gemini | No (`gemini` not installed; absent from `agy` `builtin/skills/`) | `/simplify` expands a user-installed skill (`~/.gemini/config/skills/simplify/SKILL.md:19-56`) that always spawns 3 subagents, adds frontend `JSX` noise (`:38`), edits directly without reading `AGENTS.md` or re-running checks (`:51-56`), denies `Bash` in `--mode accept-edits`, and hits the 120s timeout (exit 3) with `--dangerously-skip-permissions`. | Portable checklist only (do not treat the user-installed skill as a native engine). |

**Design consequence:** The **portable QStack checklist (§2) is the canonical main path** across all harnesses. Native `/simplify` is an optional review engine on Claude Code for non-trivial diffs only, constrained by three rules:

1. **Prefer read-only two-phase execution:** Invoke `/simplify` read-only (`--permission-mode plan` in CLI, or audit-only instruction interactively), scoped to `git diff <base>...HEAD` with the repo's `AGENTS.md` protected paths injected. The worker filters the free-form Markdown findings, applies only accepted in-scope edits, and re-runs verification.
2. **Untrusted-draft fallback:** If interactive native `/simplify` edits files directly, treat its diff as an untrusted draft — audit `git diff` against preserve rules and confirmed intent, revert any violation, and re-verify before committing.
3. **Worker-owned receipt:** The worker — never `/simplify` — writes the structured `simplify:` receipt bound to the final verified `HEAD`, recording `harness: claude-native-simplify` or `portable-checklist`. Never claim native `/simplify` ran when it did not.

## 4. Policy Hook additions and explicit Preserve rules

### Minimal optional Policy Hook facts

Extend `plugins/qstack/templates/project-policy-hook.md` with a concise optional simplification block (reusing existing Hook sections; unknown items stay `OPEN`, never guessed). Target repos record only their own facts in their root `AGENTS.md`:

- **Canonical implementations & approved extension seams** (do not delete merely because only one caller exists today).
- **Protected independent paths & boundaries** (oracles, PIT/Batch==Step, authority/storage splits, frozen exemptions, dual-runtime files).
- **Public contract boundaries** (`api.py` exports, refusal/exit codes, serialization/schema stability).
- **Fast local verification commands** (including directories missed by incremental checks, excluding shared-lock remote runs during local cleanup).

Policy hooks may tighten scope or checks; they cannot waive QStack invariants.

### Explicit Preserve rules (from review counterexamples)

Simplification must **never** collapse, weaken, or delete any of the following classes — every rule below comes from a verified counterexample in the evidence reviews:

| Rule | Why naive cleanup breaks behavior | Cited counterexample |
| --- | --- | --- |
| **Preserve bit-exact numerical forms** | Algebraically equal expressions can differ in rounding/ULP or precision. | A private quant repo (private board reports): a bit-exact divisor column constructed via vector repeat; replacing it with direct scalar division triggered reciprocal multiplication and broke bit-exact golden parity. |
| **Preserve distinct-semantics & layer-separated helpers** | Same-named helpers may enforce different NaN/threshold contracts or sit in sibling layers that cannot share imports. | A private quant repo (private board reports): two similarly named rank-correlation helpers with distinct NaN/minimum-count filters (merging breaks legacy parity) and two forward-fill helpers sitting in sibling layers barred from importing each other. |
| **Preserve continuous vs discrete constraint boundaries** | Aligning continuous bounds to discrete lot truncation can silently drop fills or trigger infeasible/refused orders. | A private optimizer repo (private board reports): aligning a continuous constraint lower bound with discrete lot truncation caused interior-point rounding to drop lots on full positions. |
| **Preserve independent oracles, PIT probes & external audits** | Reusing production/solver code inside checks or dropping future-window perturbation turns verification into self-confirmation. | Private quant and optimizer repos (private board reports): subprocess-isolated cross-mode parity probes, independent reference oracles, future-window PIT perturbation generators, and solver-external feasibility/post-trade audits. |
| **Preserve public `api.py` contracts & refusal/exit codes** | Removing "redundant" validation behind a public entrypoint breaks direct callers; editing tests to fit cleanup hides regressions. | A private optimizer repo (private board reports): deleting a public loader's range check as an apparent duplicate of a downstream validator let invalid inputs through the exported loader, while editing existing refusal tests hid the regression. |
| **Preserve approved extension seams & composition roots** | Single-caller or stub modules often enforce dependency direction or reserve planned backends. | A private optimizer repo (private board reports): approved template, plugin, and solver-backend extension seams. `GAIA-9 §1–2`: `plugins/auto-research/scripts/adapter_registry.py:1-5` (`plugins/auto-research/references/domain-contract.md:3`). |
| **Preserve authority, transaction & advisory boundaries** | Merging separate DBs, transactions, or read-only modules breaks crash recovery, budget isolation, or advisory-only guarantees. | `GAIA-9 §1–2`: `plugins/auto-research/scripts/researchctl.py:165-176,689-703,822-846` vs `plugins/auto-research/scripts/mock_env.py:15-23,140-181` (`plugins/auto-research/tests/test_mvp.py:140-158,344-383,482-498`); critic isolation (`:103-106,520-527`); `plugins/qstack/skills/attention/scripts/schedule.mjs:93-106`. |
| **Preserve frozen exemptions, dual-runtime files & tracked deviations** | Static dead-code or policy sweeps can break production runtimes or expand scope into tracked later-slice fixes. | A private quant repo (private board reports): a policy-declared legacy hash allowlist and dual-runtime ops files executing against a frozen engine outside the repo's layer checker. `GAIA-9 §4`: `GAIA-8 O1` (`plugins/auto-research/scripts/researchctl.py:124-126`). |

**What simplify does not replace:** Simplification catches duplication, wrong-layer logic, and parameter overloading, but it does **not** catch subtle numerical, rounding, or boundary bugs (a private optimizer repo, private board reports: small diffs with rounding loss, overlapping constraint misses, or non-integer parameter edge cases where unit tests passed). Independent QStack verification (`/qstack:verify`, PIT, Batch==Step, tolerances, discrete decision equivalence) remains mandatory and unchanged.

## 5. Compact receipt and `herdr-projects` board binding

### Compact receipt format

Shrunk from 10 fields to **5 core fields** plus optional non-empty lists (private board reports and `GAIA-9 §5`):

```yaml
simplify:
  status: pass_no_change # pass_changed | pass_no_change | not_applicable | blocked
  reviewed_commit: <git short SHA> # recorded value only, never an ID/name
  base: <target base ref or merge-base SHA>
  harness: portable-checklist # or claude-native-simplify
  verification: <commands run on reviewed_commit>
  # Optional — omit when empty:
  applied: []    # file:line + 1-line summary
  preserved: []  # protected path/seam kept + reason
  deferred: []   # out-of-scope follow-up candidate
```

Non-code, pre-tagged release, or emergency-window shorthand (1 line):

```yaml
simplify: {status: not_applicable, reviewed_commit: <git short SHA>, reason: docs-only}
```

### Verified board lifecycle (`herdr-projects 1.2.27`)

- **Why not `check.command`:** The board creates the draft PR only **after** `check.command` passes (`GAIA-9 §6`, `how-work-gets-done.md:117`). Putting receipt checks in `check.command` runs before any PR exists and hard-blocks, violating the confirmed intent ("no hard-blocking check").
- **Producer (`worker.instructions`):** The worker writes the `simplify:` receipt in its **closing note** (which the board uses to populate the PR description when opening the PR) and mirrors it to the PR description if a PR already exists (e.g., on re-review rounds).
- **Verifier (`reviewer.instructions`):** On reviewed tasks, the board reviewer checks presence, freshness (exempting clean board `main`-sync merges that touch no PR files; `GAIA-9 §5–6`, `how-work-gets-done.md:293-310`), and preserve/anti-regression red lines (private board reports), returning `major` (`review.mustFix: major`) through normal `review.rounds`.
- **Handling `review.when = never` (verified global default across `gaia` and the reviewed private repos; `GAIA-9 §6`, `docs/herdr-projects/qstack-coordinator-instructions.txt:13`):**
  - *Reviewed tasks (`--review.when always` — L2/L3, Red-touching, major/risky):* checked automatically by the board reviewer under the explicit exception below.
  - *Unreviewed tasks (`review.when = never` — Fast Path / L1 small tasks):* the worker still runs the single-pass checklist and writes the `simplify:` receipt in the closing note (visible in the PR description). **No automated reviewer check runs** (we do not flip `review.when` globally to `always` or add a hard-blocking check). Enforcement relies on **human visibility at existing Gate 3 (`merge.by: you`)**; if scope expands into multi-module or Red paths, the coordinator applies `--review.when always` per existing rules.

### Proposed board instruction snippets (human-installed after implementation approval)

No board settings are changed by this proposal PR. After implementation approval, the human installs these two snippets (backing up current values first, per [qstack-coordinator.md](../herdr-projects/qstack-coordinator.md#L15-L24)):

**Append to `worker.instructions` (under `## Working rules`):**

> - Simplify before handover: on any code change, run the QStack PR-simplify pass (portable checklist by default; on Claude Code for non-trivial diffs, native `/simplify` may be used only with repo protected paths injected and its edits audited and re-verified) against the task's base ref after final code or perf edits, respecting protected paths in `AGENTS.md` and re-running applicable checks on the final commit. Include a compact `simplify:` receipt in the closing note (and mirror it to the PR description if a PR already exists): `status` (`pass_changed` | `pass_no_change` | `not_applicable` | `blocked`), `reviewed_commit` (git short SHA), `base`, `harness`, `verification`, plus `applied`/`preserved`/`deferred` when non-empty. For non-code, pre-tagged release, or emergency-window tasks, write `simplify: {status: not_applicable, reviewed_commit: <sha>, reason: <reason>}`.

**Append to `reviewer.instructions`:**

> Simplify receipt (explicit exception to the "process deviations" rule above): check the task's closing note (and PR description if present) for a `simplify:` receipt. Flag as a `major` finding if: (1) the receipt is missing or `status: blocked`; (2) `reviewed_commit` is stale relative to `HEAD`, except when all commits after `reviewed_commit` are clean board `main`-sync merges that do not touch any file changed by the PR; (3) `status: not_applicable` is claimed on a PR that modifies code without an authorized release-tag or emergency-window reason; or (4) simplification edits broke or weakened a public `api.py` contract, refusal/exit code, existing test assertion/tolerance, approved extension seam, or protected independent path listed in `AGENTS.md`. A valid `pass_no_change` or legitimate `not_applicable` receipt is not a finding.

## 6. Minimal implementation plan (next task, Gaia-only)

1. **Add `plugins/qstack/skills/simplify/SKILL.md`:** Define the Slice 1 PR-stage protocol (Steps 0–4, the 5-item portable checklist led by drifted duplicates, diff-size tiering, preserve rules, constrained Claude `/simplify` adapter, and compact receipt format).
2. **Update QStack templates and references:**
   - `plugins/qstack/templates/project-policy-hook.md` and `plugins/qstack/skills/setup/SKILL.md`: add the concise optional simplification block.
   - `plugins/qstack/skills/mode/SKILL.md`, `plugins/qstack/skills/mode/playbooks/ship-and-feed.md`, and `plugins/qstack/references/06-collaboration-and-hook.md`: wire the pre-handover PR-simplify step (including Fast Path and post-`perf` invalidation).
   - `docs/herdr-projects/qstack-coordinator.md`: document the human-installed `worker.instructions` / `reviewer.instructions` snippets and rollback commands.
3. **Offline verification & dry-runs:**
   - Add lightweight offline unit checks for receipt parsing, freshness (including clean `main`-sync merge exemption), N/A rules, and preserve-rule counterexamples.
   - Run all Gaia test suites (`auto-research`, `compute-graph` pytest + `claude plugin test`, `qstack/attention`, `dev-principles/scripts/check_links.py`).
   - Run two local dry-runs (tiny 1-file diff and cross-module diff) to verify single-pass tiering, preserve-rule compliance, and receipt emission.
4. **Pilot before making default:** Run the implemented PR-stage simplify pass on **5–10 real PRs across `gaia` and participating target repos** and measure **false positives, cost, and wall-clock time** before enabling the board instructions as the default.
5. **Separate follow-up tasks (not in Slice 1):** Per-repo `AGENTS.md` Policy Hook additions in `gaia` and participating target repos; Slice 2 (`architect` Gate 1B pass); Slice 3 (explicit `/qstack:simplify` whole-repo audit).

## 7. Evidence summary, acceptance criteria, and OPEN items

### Evidence base

- **Private quant repo review (private board reports):** validated PR-first scope and compact receipts; surfaced a drifted CLI helper with wrong exit codes, a bit-exact divisor column, layer- and semantics-separated helpers, dual-runtime ops files outside incremental checks, a frozen policy exemption list, and pre-tagged release / emergency-window exemptions.
- **Private optimizer repo review (private board reports):** showed simplification catches duplication, wrong-layer logic, and parameter overloading while independent verification remains required for numerical and rounding bugs; surfaced refusal-code drift between loader and validator, a public loader's range-check regression counterexample, a continuous-vs-discrete rounding counterexample, shared remote-lock contention, and an unconstrained local `agy` user skill (`~/.gemini/config/skills/simplify/SKILL.md:19-56`).
- **`GAIA-9`** (`gaia`, harness benchmarks & `herdr-projects 1.2.27`): measured Claude `2.1.333`, Codex `0.172.0`, and agy `1.5.21`; verified draft PR timing (`how-work-gets-done.md:117`), `main`-sync freshness exemption (`:293-310`), `review.when = never` default, `plugins/auto-research/scripts/mock_env.py:26-27` `canon()` drift, and ARP/attention protected boundaries.

### Implementation acceptance criteria (for the next task)

- Portable PR-stage checklist (starting with drifted duplicates) runs cleanly on Claude, Codex, and agy; small diffs stay single-pass; native Claude `/simplify` is strictly constrained and never falsely claimed.
- Every counterexample class in §4 survives without regression; `pass_no_change` and legitimate `not_applicable` pass cleanly; no forced edits or LOC objective.
- Compact `simplify:` receipt lands in the closing note (and PR description when present); reviewer instructions enforce presence, freshness (with clean `main`-sync exemption), and anti-regression red lines as `major` findings without a hard-blocking `check.command` or new human gate.
- Gaia stays repository-agnostic with no runtime service, permanent scanner dependency, or new hash scheme.
- Pilot metrics (false positives, cost, time across 5–10 real PRs) are collected before switching the board default.

### OPEN items

- **`review.when` for L1 code PRs:** Keep `review.when = never` for L1/Fast Path code PRs (recommended default — worker emits receipt, human checks at Gate 3) vs enabling `--review.when always` for all code PRs.
- **Diff-size threshold for single-pass vs fan-out / native `/simplify`:** Exact line/file cutoff (candidate starting point: ~50 changed lines or ≤ 2 files), to be tuned from the 5–10 PR pilot.
- **Simplify cost and time budget:** Max wall-clock time and token/cost cap per PR (given Claude `/simplify`'s ~90s / ~$1.15 baseline on a 14-line diff in `GAIA-9 §6`), to be set from pilot measurements.
- **Timing of Slices 2–3 and per-repo Policy Hook rollouts:** Scheduled after Slice 1 pilot results.

## References

- Evidence reviews: private board reports (private quant and optimizer repos), `GAIA-9` (`gaia` + harness tests).
- Existing Gaia: [Architect](../../plugins/qstack/skills/architect/SKILL.md), [Mode](../../plugins/qstack/skills/mode/SKILL.md), [Verify](../../plugins/qstack/skills/verify/SKILL.md), [Policy Hook](../../plugins/qstack/templates/project-policy-hook.md), [Coordinator](../herdr-projects/qstack-coordinator.md).
- External references: [Boris Cherny on `/simplify`](https://x.com/bcherny/status/2027534984534544489), [Anthropic `code-simplifier` agent](https://github.com/anthropics/claude-plugins-official/blob/main/plugins/code-simplifier/agents/code-simplifier.md), [Hermes `simplify-code`](https://github.com/NousResearch/hermes-agent/blob/main/skills/software-development/simplify-code/SKILL.md), [Behavior Lock Refactor](https://github.com/smnicoletti/behavior-lock-refactor-agent-skill).
