---
name: review
description: Independently review a persisted evidence snapshot across model sessions.
---

Read `references/collaboration.md`. Use trusted Python `P`, script `C`, workspace `W`. Researcher persists a request and sends REQ ID via verified Herdr. Example:

```sh
$P $C request-review --workspace "$W" --params '{"id":"REQ-1","purpose":"interim","question":"Check selection bias","session":"r1","generation":1}' --execute
```

Critic reads contract, request, evidence, code/spec refs; independently challenge identification, alignment, selection and missing controls. Claim a separate session; use actual returned generation and original request ID:

```sh
$P $C claim --workspace "$W" --params '{"role":"critic","session":"c1","harness":"codex","model":"codex-mock","ttl":300}' --execute
$P $C review --workspace "$W" --params '{"id":"REV-1","request_id":"REQ-1","verdict":"challenge","finding":"Replicate on another seed","session":"c1","generation":1}' --execute
```

Verdicts: challenge/accept/blocked. Final review uses `purpose: final` and current snapshot. Mock identity is self-declared. Never alter evidence, evaluation or budget. Notify by result ID; exhausted unresolved final review requires human disposition, never fabricate acceptance.
