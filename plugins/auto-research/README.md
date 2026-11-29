# Auto Research (ARP) v0.1.0 - independent Mock MVP

An independent plugin in Gaia, NOT part of QStack. No QStack references, dependency, marketplace modifications, hooks or scheduler daemon. Domain-specific production adapters belong in their respective project repositories. This pilot has no real-data execution, authentication, actual host process integration or production deployment capability.

## Install and test the local core

```sh
cd plugins/auto-research
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

The tests use synthetic AAL feedback only; no credentials or external service. Python 3.13 was used for local tests. Installation of dependencies on another host is a separate step.

## Native plugin discovery (requires host smoke test)

Claude Code: add this **plugin directory** as its own local marketplace (not the Gaia root), then install `auto-research@auto-research` using the native CLI. In an already-running Claude session, the official `--plugin-dir /absolute/path/to/plugins/auto-research` startup option is a local testing alternative. Check the installed host's help before use. Codex: use root portable `plugin.json` or compatibility `.codex-plugin/plugin.json`; register this directory in a separately named local marketplace using the installed host's supported plugin tools. Do not overwrite existing personal or repo marketplace/config files. If native registration is unsupported, manually read the four bundled skills by path. Both manifests are packaging candidates, not proof of successful host installation. See official [OpenAI packaging](https://developers.openai.com/plugins/build/plugins) and [Claude plugins](https://code.claude.com/docs/en/plugins).

Four skills: init, run, review, status. Each resolves scripts/researchctl.py and references relative to its own plugin folder. Use a trusted explicit Python executable with dependencies installed. `references/INDEX.md` is the pinned local design reference. No live Notion dependency.

## Manual Mock pilot

All mutations default to dry-run and require explicit `--execute`. **The human, not an agent, invokes approve/pause/resume/close.** These are logical mock gates only; no authentication is provided. Choose a new temporary workspace (never a real research workspace).

```sh
P=.venv/bin/python
C=scripts/researchctl.py
W=$(mktemp -d)
$P $C init --workspace "$W"                     # preview
$P $C init --workspace "$W" --execute           # two YAML drafts
$P $C validate --workspace "$W"
# human inspects and approves Mock only
$P $C approve --workspace "$W" --execute
$P $C claim --workspace "$W" --params '{"role":"researcher","session":"r1","ttl":300}' --execute
$P $C submit --workspace "$W" --params '{"id":"EXP-1","hypothesis_id":"H-001","architecture":"full","seed":42,"session":"r1","generation":1}' --execute
$P $C reconcile --workspace "$W" --execute
$P $C status --workspace "$W"
```

Repeat for carve_b3/42, and full/carve_b3/17 after interim review. Inspect actual returned lease generation, don't guess it. `tests/test_mvp.py::MVP.test_complete_negative_research_and_review` (unittest method) is the complete scripted reference trace, including separate critic lease, review request/result, replication, and closure. Fixture mean delta +0.0004 < +0.0006, KEEP_BASELINE / INCONCLUSIVE. There is no accepted candidate. These are fabricated test results, not market observations.

The CLI `schemas` prints executable schema definitions, `status` reports transaction state, `export --execute` rebuilds JSON/JSONL from SQLite. `claim` leases role/session; lease expiration permits a new session; stale generation is rejected. `request-review` and `review` persist evidence-linked tasks. `reconcile` uses the local fixture; actual external native jobs are not integrated. To use Herdr manually, follow `references/collaboration.md`; do not assume a particular unverified command. No self-launching code, auto cron setup, or QStack invocation.

## Limits and next gate

Mock-only: the CLI rejects real, Val and Sealed. The user approved the architecture for controlled real Val, not current data access. The CLI does not protect against an agent with unrestricted filesystem/process access, cannot authenticate the human/agent identity, and does not enforce a real wall-clock budget on external model calls. JSON exports are rebuildable; SQLite is authoritative. If a command returns an export error after transaction commit, check status and export again before any retry. Production release, native CLI installation, Herdr live notification/restart, OS isolation and real Endless adapter tests remain blocked pending the target environment. Do not claim the offline tests validate those capabilities.
