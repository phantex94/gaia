# Auto Research — ARP v0.2 MVP

Independent Gaia plugin. Research cognition and collaboration live in ARP; project-owned adapters own execution, permissions, trial history and evaluation. The shipped adapter is synthetic. Real execution requires authenticated host identity, OS isolation and a validated native adapter.

## End-to-end architecture

![Auto Research: human intent, dual contracts, cognition, domain execution and evidence feedback](assets/architecture.png)

The same adapter contract supports **factor and feature research**, **model and architecture research**, and **position and allocation research**. Each task environment owns its native execution, trial history, budgets and evaluation. ARP owns the research intent, coordination, review and decision trail. The diagram depicts the intended integration boundary; only the synthetic adapter is shipped in this MVP.

## Install and test

```sh
cd plugins/auto-research
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Claude Code: use its separate local marketplace or `--plugin-dir` for a local smoke test. Codex: use its independent manifest. Verify installed host capabilities before enabling native Goal/Loop/Herdr/Cron. No automatic host installation or configuration changes. See [collaboration](references/collaboration.md).

## Start a new Mock campaign

v0.2 uses a new contract schema and record semantics. Use a new workspace; preserve v0.1 and pre-stable-key v0.2 draft workspaces for inspection with their original version. Legacy experiment records or native table identities cannot be silently re-keyed. Each logical campaign has a unique campaign ID; identical campaign/contract/experiment IDs denote the same request, not a new run. CLI mutations default to dry-run. The human invokes approve, pause, resume, block, abort and close. Mock identity is self-declared, not authenticated.

```sh
P=.venv/bin/python
C=scripts/researchctl.py
W=$(mktemp -d)
$P $C init --workspace "$W"
$P $C init --workspace "$W" --execute
$P $C validate --workspace "$W"
# Human reviews both YAML files, then:
$P $C approve --workspace "$W" --execute
$P $C claim --workspace "$W" --params '{"role":"researcher","session":"r1","harness":"claude_code","model":"claude-mock","ttl":300}' --execute
# Substitute the actual returned session/generation.
$P $C submit --workspace "$W" --params '{"id":"EXP-1","hypothesis_id":"H-001","proposal":{"architecture":"full","seed":42},"session":"r1","generation":1}' --execute
$P $C dispatch --workspace "$W" --params '{"id":"EXP-1","session":"r1","generation":1}' --execute
$P $C reconcile --workspace "$W" --execute
$P $C status --workspace "$W"
```

`submit` registers an immutable research request; `dispatch` persists permission before calling the native adapter, which atomically binds the Core-composed canonical JSON `stable_key` (`[campaign_id, contract_id, experiment_id]`) and consumes its own execution budget. `reconcile` only queries previously authorized work. Reuse IDs, never infer absence from a timeout. `status` exposes ARP research-request consumption and a separate native budget view. Full JSON export: `export --execute`. If export fails after commit, inspect status and rebuild before retrying.

The `tests/test_mvp.py::MVP.test_complete_negative` test runs all four synthetic trials and two simulated reviews. Mean paired delta +0.0004, KEEP_BASELINE / INCONCLUSIVE; no real market observation. Tests also exercise shared native storage across campaigns, exact key replay/conflict, contract-revision budget retention, lost replies, legacy identity refusal, replacement adapters, leases, abort, reviews and incremental export.

## Reference map

- [INDEX](references/INDEX.md), [invariants](references/invariants.md), [workflow](references/workflow.md)
- [Domain contract](references/domain-contract.md), [remote execution contract](references/remote-execution.md)
- Four skills: init, run, review, status, including exact CLI parameters.
- [Notion Index](https://app.notion.com/p/427d5db57dae817babbfe4008d222e34)

Real domain adapters and remote execution, Herdr live dispatch/recovery, Claude/Codex installation, OS permissions and authenticated identities require target-host acceptance. Antigravity packaging is deferred. Offline tests do not certify those capabilities.
