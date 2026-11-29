# Mac / rdev / ubuntu-ws execution boundary

Design for the reported workspace topology; requires real repository and host verification. ARP SQLite/JSON lives on Mac. The domain adapter runs execution coordination on ubuntu-ws using existing rdev synchronization, run.lock and detached-job mechanisms; domain E19/E24 remain authoritative. Do not copy SQLite across hosts.

## Durable identity

1. Mac registers immutable intent and commits dispatch authorization. Core persists the canonical JSON tuple `[campaign_id, contract_id, experiment_id]` as `stable_key` and transmits it unchanged; prepared refs include code/spec/data/evaluator/preflight. No expensive native operation while holding ARP SQLite write lock.
2. Remote adapter atomically creates/looks up a manifest under the stable key, rejects conflicting spec. Manifest binds authorized native session/family, worktree/lock, intended partition and execution identity before launching. Native submit must atomically correlate E19 trial and E24 run identity with stable key (or support an equally reliable lookup). If current native APIs cannot do this, request a narrow domain capability; do not guess a run from timestamps, process names or logs.
3. Remote execution uses approved native CLI/job launcher and domain budget checks. Manifest retains job/run/trial IDs, host/boot/process identity, artifacts and terminal status. A crash between run creation and manifest update is resolved via native correlation. A prelaunch manifest alone cannot prove that no run started.
4. Mac reconciles by key and commits native facts. Lost SSH response is UNKNOWN; lookup read-only. Native RUNNING can outlive Agent lease. Only authoritative absence and current ARP authorization allow an idempotent re-dispatch; identity disappearance after binding stays UNKNOWN.

## Recovery matrix

| Observation | Action |
|---|---|
| No authoritative answer / inconsistent mapping | Hold; reconcile; no new launch |
| Native record + verified alive job | Observe; do not abort |
| Native terminal result | Record once; collect native evidence |
| Native running but verified dead process | Domain operator/adapter follows native abort policy, records reason and actual trial/GPU consumption |
| Native NOT_FOUND, no known run | Stable-key submit only with current authorization and native atomic idempotence |
| Human abort while native job active | Stop ARP; retain unresolved native references, reconcile until settled; cancel separately if authorized |

Acceptance: crash before remote launch, after native reservation, after run creation but before acknowledgement, after terminal result; SSH loss; host reboot; stale PID; repeated wakeups; external trial budget changes; rolling multiple runs per trial. Prove exactly one logical native reservation/run identity per submitted spec, no lost native history, no blind abort. The offline lost-reply test demonstrates protocol semantics only; no live rdev execution is included.
