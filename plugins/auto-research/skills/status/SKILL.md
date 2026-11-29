---
name: status
description: Inspect, reconcile and hand off a research campaign safely.
---

Read `references/workflow.md` and use trusted `P`, `C`, `W`.

```sh
$P $C status --workspace "$W"
$P $C reconcile --workspace "$W" --execute
$P $C export --workspace "$W" --execute
```

Status combines ARP research requests/reviews and native budget view. Reconcile only reads existing authorized native work; unknown is not absence. Export rebuilds derived JSON, not native state. Handoff uses workspace and IDs. The human may run:

```sh
$P $C pause --workspace "$W" --params '{"id":"CTL-pause"}' --execute
$P $C resume --workspace "$W" --params '{"id":"CTL-resume"}' --execute
$P $C close --workspace "$W" --params '{"id":"CTL-close"}' --execute
$P $C abort --workspace "$W" --params '{"id":"CTL-abort","reason":"Unresolved final review"}' --execute
```

Normal close requires accepted current final review; abort preserves unaccepted evidence and pending native references. Neither implies cancellation of native compute. Do not execute human controls for them. Return WAIT/IDLE if no actionable work.
