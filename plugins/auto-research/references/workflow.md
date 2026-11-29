# Research workflow

INIT → HUMAN APPROVE → RESEARCH → REVIEW → CONSOLIDATE → HUMAN CLOSE. The native driver invokes one bounded step at a time. All CLI writes default to dry-run.

Fixed invariants + `contracts/research.yaml` + `contracts/domain.research.yaml`: permissions intersect, prohibitions/approval gates combine, same-unit ceilings narrow. `validate` checks actual static schemas and adapter-specific limits; approval binds semantic values and adapter revision. The global research-request/review/time allowance belongs to ARP; native execution consumption belongs to the Env.

`claim` records role, session, declared harness/model and generation; `renew` extends the same generation before expiry. A new owner obtains a higher generation after expiry. Role identity is self-declared in Mock and must be authenticated by real host integration. Hypothesis records have explicit parent and evidence; they do not grant new authority.

`submit` persists immutable research intent + prepared identity. `dispatch` authorizes under local transaction, calls native idempotent submit outside the write lock, and records observation. `reconcile` is read-only against native execution; it never launches. Unknown or lost native identity blocks unsafe retry. Pause/deadline blocks new dispatch permissions, not already-authorized work; terminal facts can still be reconciled after abort.

`request-review` binds current experiment and evidence snapshot, author identity; independent `review` records identity and verdict. A final challenge/blocked verdict with exhausted review budget blocks the campaign. Normal `close` requires final accept for current snapshot; human `abort` records an unaccepted terminal disposition, reason and outstanding jobs. Neither negative research nor abort implies production acceptance.

SQLite is ARP's append-only cognition record store. Native state/budget is observed from Env. Incremental JSON records and JSONL trace use an export lock and checkpoint outside DB write transactions. A broken append checkpoint rebuilds; explicit `export --execute` rebuilds all. `state.json` is derived; read `status` for authoritative ARP state and fresh native budget. Preserve raw evidence and negative results. CLI refusals are returned to caller; domain rejections/terminal failures are persisted; full generic refusal auditing is future work.
