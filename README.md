# gaia — Quant Development Knowledge & `qstack` Plugin

This repository manages **`qstack` (`v0.5.0`)**, a `pstack`-inspired, strict 3-Round Claude Code plugin and cross-harness skill stack for human-agent quantitative framework and strategy development.

- Active plugin source: [`plugins/qstack/`](plugins/qstack/)
- Compute-graph view plugin: [`plugins/compute-graph/`](plugins/compute-graph/) (pane `/graph AMC-56`, page `/compute-graph:graph-page`)
- Marketplace manifest: [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json)
- Legacy v1 monolithic guide: [`dev-principles/`](dev-principles/) (kept intact for history)

## Strict 3-Round Workflow (`qstack`)

1. **Round 1 — Triage & Interview (`/qstack:why <one-sentence need>`)**, run by the **intake owner** (a work board's coordinator before the task exists, or the agent itself):
   - Triage by semantic risk, not size: an unconfirmed Red item, a public contract, a production/authority boundary, a new component or cross-package work makes a task **medium+**; everything else takes the **Fast Path** (plan -> execute -> test; intentionally no ambiguity score, ledger or interview). Explicit fast never bypasses mandatory Red prerequisites, authority or gates.
   - Read-Before-Asking: the repo `AGENTS.md` + Project Policy Hook, earlier intent files, and the design sources the Hook names; then one bounded interview (recommended option first).
2. **Round 2 — Interrogate & Confirm (Gate 1)**:
   - Medium+ only: return Ambiguity Score A (0–100 or interval; provisional/uncalibrated), residual risk R and hard blockers H at every clarification checkpoint ([protocol §6](plugins/qstack/references/02-anti-ambiguity-yaml.md#6-measure-ambiguity-quantified-intent-clarification-medium-only)). Budget exhaustion without closure means BLOCKED, not dispatch.
   - Draft the intent from `templates/intent-envelope.yaml` + the matching body; every `/qstack:interrogate` finding is an objection the human closes as `answer` or `non_goal` (at most 2 question batches + 1 confirmation).
   - The confirmed intent is committed as **`docs/intent/<task>.yaml`** (the Hook may name another folder); its `roadmap` section tracks phase progress. The builder works from it and the reviewer judges against it.
3. **Round 3 — `/qstack:architect` (Skeleton First, ZERO Business Logic, Gate 1B)**: the builder's plan.
   - **Greenfield**: Layout mapping core CLIs to graph sub-paths + exact typed stub files, written right after approval.
   - **Brownfield**: existing Layout (or a delta on the repo's design sources) annotated **① Add / ② Rewire / ③ Polish**.
   - **Graph slice**: the intent's `graph_slice` names the nodes, edges and CLIs the task touches in the repo's `docs/intent/graph.yaml` (`templates/graph.yaml`, bootstrapped from `/qstack:how`'s draft); Add and Rewire tasks update `graph.yaml` in their own PR.
   - **Ops**: production/authority-boundary requests and read-only audits of production systems or shared hosts go to `skills/mode/playbooks/ops-change.md` (runbook + rehearsal at Gate 1B, separate go/no-go before the production step).
   - Then sub-path delivery with `/qstack:verify` (Gate 2) and optional `/qstack:perf` (Gate 3).

On the herdr-projects board the Coordinator does Rounds 1–2 and the task's plan gate is Gate 1B: see [`docs/herdr-projects/qstack-coordinator.md`](docs/herdr-projects/qstack-coordinator.md).

## Slash Commands (`/qstack:<verb>`)

| Command | Role | Hard Guardrail |
| :--- | :--- | :--- |
| `/qstack:why` | Primary entry (Round 1 + Round 2): triage, Read-Before-Asking, bounded interview, confirmed `docs/intent/<task>.yaml` with `roadmap` | Fast-paths low-risk work; **zero business code**; every objection closed by the human |
| `/qstack:architect` | Round 3 skeleton: Data Models, compute-graph routing, Greenfield fill-in-the-blank stubs / Brownfield 3-way Layout delta | **Zero concrete business logic**; stops at Gate 1B for human review |
| `/qstack:mode` | Full-lifecycle orchestrator marching through Rounds 1 -> 2 -> 3 -> sub-path delivery & Harness selection | Stops at every Gate; loads only 1 matching playbook |
| `/qstack:how` | Strictly read-only walkthrough producing existing Layout, compute graph & blast radius | Zero file edits |
| `/qstack:interrogate` | Round 2 adversarial review: squeezes vague intent, exposes contradictions & future-flexibility hazards | Evidence-backed findings only |
| `/qstack:verify` | Independent verification: PIT perturbation, `Batch == Step`, `n`-day label-window Purge/Embargo, dual equivalence | Never generates ground truth from code under test |
| `/qstack:perf` | Profiling + explicit Speedup-vs-Readability human approval + dual-equivalence optimization | Stops immediately if Reference already meets budgets |
| `/qstack:setup` | Standalone repo onboarding (`Project Policy Hook` in `AGENTS.md`) | Never weakens core quant invariants |
| `/qstack:pause` | Cold-start safe handoff checkpoint | Zero hidden context |
| `/qstack:attention` | Existing Coordinator: collect, deduplicate and rank human decisions, check answer bindings | Advisory only; no automatic dispatch/approval; Fast remains unscored |

## Install in Claude Code

```bash
# Local checkout
claude plugin marketplace add /Users/frank/workspace/gaia
claude plugin install qstack@qstack

# Or via GitHub once pushed
claude plugin marketplace add phantex94/gaia
claude plugin install qstack@qstack
claude plugin install compute-graph@qstack   # optional: the compute-graph pane and page

# Helper script (also supports .agents/skills/ and agy)
bash scripts/install-qstack.sh [claude|agents|agy]
```

## Install in Antigravity (agy)

agy loads native plugins from `~/.gemini/config/plugins/<name>/`; qstack carries
an agy manifest (`plugins/qstack/.antigravity-plugin/plugin.json`) next to the
Claude one, so a symlink is enough and edits in this checkout flow through.

```bash
bash scripts/install-qstack.sh agy          # ~/.gemini/config/plugins/qstack -> plugins/qstack
# pstack: link the Codex vendor copy through ~/.agents/skills/pstack, so pstack updates follow
ln -sfn "$HOME/.agents/skills/pstack/.." ~/.gemini/config/plugins/pstack
agy plugin list                             # qstack (10 skills) and pstack (58 skills)
```

Type skills with their plugin prefix: `/qstack:why`, `/qstack:mode`, `/pstack:why`
(a bare `/why` expands nothing). Most pstack skills set `disable-model-invocation`,
so agy runs them only when typed. Start a new agy session to pick the plugins up.
Under agy, `plugins/qstack/rules/AGENTS.md` maps the Claude-only parts:
`AskUserQuestion` becomes numbered choices, `dynamic workflow` runs Direct,
`subagent`/`swarm`/`goal` map to agy's own; it also maps pstack's Cursor names
(`Task`, `AskQuestion`, model slugs), since pstack ships only a Claude Code adapter.
agy loads this rule in every session while the plugin is enabled; Claude Code
ignores that folder.

## Human attention scheduling

Use `/qstack:attention` inside the current Coordinator, or ask it to show pending human decisions. See [collaboration protocol §6](plugins/qstack/references/06-collaboration-and-hook.md#6-human-attention-scheduler-coordinator-skill) and [offline helper / evaluation](plugins/qstack/skills/attention/scripts/README.md). No new runtime service or Herdr source patch; human gates remain native.
