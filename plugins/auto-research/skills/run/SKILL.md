---
name: run
description: Advance one bounded research action using authorized domain feedback.
---

Read `references/INDEX.md` and workflow. Let `P` be trusted Python, `C` the plugin's `scripts/researchctl.py`, `W` the approved absolute workspace. Mock only; use actual session and model declaration, generation returned by claim; examples below are placeholders.

```sh
$P $C status --workspace "$W"
$P $C reconcile --workspace "$W" --execute
$P $C claim --workspace "$W" --params '{"role":"researcher","session":"r1","harness":"claude_code","model":"claude-mock","ttl":300}' --execute
$P $C renew --workspace "$W" --params '{"role":"researcher","session":"r1","harness":"claude_code","model":"claude-mock","ttl":300,"generation":1}' --execute
$P $C submit --workspace "$W" --params '{"id":"EXP-1","hypothesis_id":"H-001","proposal":{"architecture":"full","seed":42},"session":"r1","generation":1}' --execute
$P $C dispatch --workspace "$W" --params '{"id":"EXP-1","session":"r1","generation":1}' --execute
$P $C decision --workspace "$W" --params '{"id":"DEC-1","rationale":"Need replication","next_action":"replicate","session":"r1","generation":1}' --execute
```

Choose one action, not the whole block blindly. Derived hypothesis command `hypothesis` requires `id,parent_id,claim,falsification,evidence_id,session,generation`. Persist review request before notifying Critic; see review skill. Read fresh state/native budget, reconcile prior dispatch, refuse unknown native status or exhausted authority. Pending work → WAIT; do not poll LLM unnecessarily. Negative outcomes are legitimate. Human alone approves, pauses, resumes, blocks, aborts or closes.
