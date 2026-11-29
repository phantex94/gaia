# Domain Adapter contract

The Universal Core imports the adapter registry, not domain metrics. The shipped registry enables Mock only. Domain code, schema, preflight and real execution live in project repositories. Each adapter supplies strict schemas and a template via `describe()`; the global/record schema files are loaded directly. No duplicated runtime definitions.

| Method | Contract |
|---|---|
| describe() | Versioned domain/proposal schema and capability identity |
| validate_contract(global, domain) | Validate native limits and authority; resolve narrowing (pure, deterministic) |
| prepare(proposal, contract) | Validate proposal and compile immutable native refs; no native experiment side effect |
| budget(contract) | Read native authority, units and remaining budget; informative, not reservation |
| submit(stable_key, prepared, contract) | Atomically bind stable campaign-scoped identity, authorize partition, reserve native budget and launch or return existing job |
| lookup(stable_key, prepared, contract) | Read-only reconcile/status/result; authoritative NOT_FOUND, UNKNOWN, RUNNING, or terminal SUCCEEDED/FAILED/ABORTED/REJECTED |
| outcome(evidence, contract) | Pure domain evaluation of evidence; independent of campaign final disposition |

Core composes `stable_key` as the canonical JSON array `[campaign_id, contract_id, experiment_id]` and persists it in the experiment intent. Dispatch, lookup, observation and evidence retain this exact opaque key. Native adapters use it unchanged as their unique key; identical key and prepared payload return the prior job, conflicting payload refuses. Campaign/contract identities do not reset native family/session history. The synthetic native ledger counts successful fixture executions per campaign, including across contract revisions in the same native database. NOT_FOUND means native authority proves no job/reservation exists. Timeout, SSH failure, missing manifest or inconsistent known native reference is UNKNOWN. Never launch a new native run for an unresolved identity. Native terminal observations carry run identity and immutable evidence/artifact references; never regress.

ARP stores requests and evidence references. Its `research_requests` limits proposals, not native trial count; `domain_limits` are user ceilings passed to the adapter. Native atomic accounting includes family/session history and actual resources. Reject missing native capabilities rather than simulating them. A multi-run request must report all native trials, not count one request as one trial.

## Research implementation identity

`prepare` supplies `code_ref`, `spec_ref`, `data_ref`, `evaluation_ref`, `gate_ref`, `partition`. Production adapter must validate immutable revision, environment locks, spec identity, data/split references and actual preflight result, not arbitrary agent strings. Begin with frozen-code Spec/parameter search. E29 experiment code mutation follows as a separate capability: isolated worktree/plugin, fixed evaluator/split, native contract tests, code lock, preserve rejected patch identity and evidence before cleanup. Core modifications become external development requests.

## Endless integration

E18 owns data/split authority, E19 trials/family/session budgets/GPU/history, E24 run and code/environment identity, E22 training, E17 ExperimentSpec, E29 plugin gates, E36 model lineage. E23 planned domain Agent session/proposal governance should be reused when available, with ARP owning cross-domain cognition. E20 native evaluation and label-aligned IC must be reconciled with approved comparison. Before the real adapter, E24 needs optional unique `external_key` and lookup API/CLI, with reliable correlation to E19 reservation; verify native APIs and rdev dispatch/abort behavior in the target workspace; see `remote-execution.md`. No real adapter shipped.
