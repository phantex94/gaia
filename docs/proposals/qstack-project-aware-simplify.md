# QStack: Project-Aware Simplification (proposal)

**Status:** proposed, for cross-project review. This document does not enable a new gate, change a live workflow, or authorize refactoring any target repository.

## 1. Goal and non-goals

Make simplification a routine part of agent coding at three entry points: system design (especially Greenfield), every code PR before delivery, and explicit user requests. Inherit the native coding harness's simplification capabilities and add repository-specific knowledge rather than reinventing them.

A simpler implementation is one that has fewer unnecessary concepts, duplicated semantics, redundant calculations or states, and unnecessary dependencies, while preserving the confirmed behavior, required flexibility, clear boundaries, independent verification, and resource budgets. A shorter implementation is not necessarily simpler. Valid extension points, observability, explicit error handling, useful abstractions, test oracles and deliberately distinct reference/optimized implementations are not debt merely because they cost lines.

Non-goals: no LOC target, quality score, unconditional deletion mandate, blanket DRY rule, speculative future-proofing, repo-wide rewrite on every PR, new human gate, runtime service, mandatory third-party dependency, or project names/paths hardcoded in QStack. No implementation in this proposal PR.

## 2. One policy, three entry points

| Entry | Placement | Scope and result |
| --- | --- | --- |
| Design | `architect`, before existing Gate 1B; Greenfield by default and Brownfield layout delta when applicable | Review the proposed graph, data models, boundaries, state, and typed stubs; simplify the design, not business code. |
| PR | At the common delivery boundary of `mode` and host PR paths, including Fast Path | Review the complete proposed change against the actual target branch. Read wider for reuse and callers; edit only authorized scope. Run final verification before the PR is presented as ready. |
| Explicit | Proposed `/qstack:simplify` or natural language request | Honor selected scope, mode and focus. Whole-repo/architectural cleanup defaults to a read-only audit and prioritized proposals; apply only within authorized scope and normal QStack risk triage. |

Existing intent confirmation, Gate 1B, independent Gate 2, optional performance path, and human merge authority stay intact. Fast Path stays unscored and skips interview/ledger as today; it does not skip a proportionate simplification pass. Non-code-only PRs still get a lightweight applicability check, with an honest not-applicable reason. Read-only/ops tasks without a code PR do not acquire code-edit authority. No new human checkpoint: use existing authorization when a contract or scope change is needed.

### Design-time: prevent accidental complexity

At Gate 1B each material component, dependency, extension seam, data/state owner and graph edge must have a role tied to confirmed requirements or a justified, accepted extension/verification need. Challenge the need for each layer and look for reuse of canonical primitives. Prefer direct implementation over speculative factories, adapters, registries or flags; keep typed interfaces, independent oracle paths, stable integration boundaries, and approved flexibility when they materially reduce coupling or are required.

For a Greenfield framework this review happens before filling typed stubs; for Brownfield it must respect the existing Add / Rewire / Polish classification. An actual design/contract change requires the normal renewed plan binding. Do not equate “only one current caller” with “unnecessary abstraction.” Ask what requirement breaks if the component is removed, and what would become coupled if merged. Do not prescribe a fixed number of files, layers or functions.

### PR-time: remove accidental complexity

1. Capture the full intended PR diff (base to proposed head, including relevant local changes); read the confirmed intent/non-goals, policy hook, design/graph sources and repository conventions. Distinguish the user's changes from one's own. For each concern, inspect actual consumers, tests and history as needed; a diff-only inspection is insufficient for reuse or removal of exposed code.
2. Inherit native review axes: reuse, code quality/clarity/convention compliance, and efficiency. Add a project-aware architecture/semantic lens: duplicate authorities, wrong-layer fixes, graph boundaries and project invariants. Prefer independent review context; choose the smallest available native harness for the task.
3. Aggregate evidence, deduplicate, discard false positives. For each material finding, name the code location, existing alternative or reason for deletion, expected benefit, behavior/flexibility risk, and verification evidence needed. Preserve well-justified components. Avoid style churn and broad rewrites.
4. Apply only clear, in-scope changes under the risk rules below, with a clean diff and incremental checks. A no-change result is success. A broader issue becomes a deferred candidate, not an excuse to expand the PR.
5. Re-run applicable independent verification and performance checks against the final code. If `perf` or any later edit changes code, re-review the affected portion in the context of the full diff and rerun affected checks; previous approval/evidence must not silently carry forward. Bind the receipt to the actual reviewed PR revision and comparison base using existing host/git revision metadata (no new hash scheme). Verify freshness at ready/merge as the host permits.

Phase-level QStack verification continues as today; the common delivery step is after implementation/any performance changes and before final check/review. Fast/direct paths, board paths and explicit standalone PR requests must all reach the same obligation. A manually updated or externally created PR without current evidence is not ready under the proposed policy; the local agents must identify actual host enforcement points rather than assume a prompt is an enforceable hook.

### Explicit: deliberate debt reduction

An explicit request may target a function, module, diff, or repo. Offer audit-only versus authorized apply. For whole-repo work, map the actual design graph, contracts, authoritative implementations, tests and consumers first. Produce a ranked list with evidence and estimated blast radius; separate independent cleanup slices from feature/contract changes. No automatic mass deletions, no continuous full-repo rewrite loop, no unbounded search. Run normal risk-based intake for changes beyond the user's confirmed intent.

## 3. Native capability first, portable fallback

Claude Code already has a built-in /simplify workflow and an official code-simplifier subagent plugin. Use native /simplify for PR/code review where the installed harness exposes it and scope/permissions are compatible; supply project context, constrain its editing authority and independently inspect the resulting diff. Do not assume a nested slash command is programmatically callable or that it returns structured findings; validate the installed invocation and output. If native execution is not available or cannot respect boundaries, use the portable review protocol with native subagents or a distinct review pass; never falsely claim the built-in ran. Native simplification is not independent quant verification.

Codex / other harnesses: reuse an available equivalent or dispatch scoped native reviewers with the same three axes. For small diffs, one separate reviewer/pass can cover the axes; larger independent concerns may fan out with the full diff and read-only finding collection, followed by one owner applying accepted changes. Do not require swarm for every PR. Report if review context was shared or native delegation unavailable; for higher-risk edits obtain required independent evidence or block. Design review uses the same reasoning but never invokes an editing cleanup pass on unapproved stubs.

The QStack layer owns the trigger, project context, scope/risk restrictions, result receipt and final verification, not a duplicate generic prompt library. The native workflow is an upstream component, not authority to alter the repo.

## 4. Project-specific understanding through existing Policy Hook

Extend the current Project Policy Hook (AGENTS.md / PROJECT_POLICY.md) with a concise optional simplification section or references to existing local sources. During setup, inspect actual files/graph/tests and ask only unresolved material questions through normal policy confirmation. Reuse facts already recorded by the hook; do not create a second design source or separate config registry.

Proposed facts to bind (names illustrative, implementation to be reviewed):

- Canonical implementations and their consumers; approved abstractions and extension seams, with reason and authority.
- Protected behavior/compatibility boundaries: public APIs, schema/identity, missing/mask/time semantics, state/side effects, ordering, error/refusal behavior, concurrency and checkpoint/serialization as applicable.
- Intentionally distinct paths: reference vs optimized, online vs batch, independent oracle or compliance checks. Explain why they remain separate.
- Relevant graph nodes/edges and layer/ownership constraints, known duplication patterns, read/write exclusions (generated/vendor, external/live/sealed data).
- Actual verification commands, independent oracles/fixtures, numeric tolerances and discrete decision equivalence; memory, throughput and latency budgets and environments. Unknown facts stay OPEN, never invented.

Policy hook may tighten scope or checks; it cannot waive QStack's core invariants. Project-specific knowledge stays in the target repo; Gaia holds only the general protocol.

### Local project review hypotheses — not source findings

The author of this proposal could inspect Gaia, but not the local Endless, Devin or Opt-in repositories. The following are candidates to confirm, correct or reject, not claims of existing redundancy or complete project specifications.

| Project | Candidate opportunities | Candidate protected behavior |
| --- | --- | --- |
| Endless | Reused preprocessing, training stages, metric/loss logic, duplicate registry/config glue | PIT/no-lookahead, train/infer parity, AAL composability, shape/mask and checkpoint compatibility, reproducibility, independent reference |
| Devin | Shared data alignment/feature/rolling paths, unnecessary IO/format conversion or intermediate materialization | Batch == Step, timestamp and missing/mask semantics, numeric parity, independent oracle, throughput and memory |
| Opt-in | Reused risk/cost primitives, duplicated constraint construction and unnecessary solver wrappers | Feasible set, exposures/risk budget, objective/units, solver tolerances, discrete trade decisions, POV/short/cost constraints, independent validation and fail-closed handling |

Do not merge two numerical paths just because they are algebraically equal: input masks, precision, summation order, clocks, cache lifetime, ownership, optimization objectives, resource limits and independent validation may differ. In particular, neither reference-vs-optimized nor model/solver-vs-independent-check equivalence is an argument to share the implementation that supplies ground truth.

## 5. Risk and acceptance

| Decision | Rule |
| --- | --- |
| Apply | Demonstrably equivalent, useful and in scope, e.g. a genuinely unused private import or confirmed pass-through wrapper with no contract role. Verify. |
| Apply with evidence | Local reuse, state elimination, graph-level computation reuse or performance changes with sufficient contract coverage. Use independent numerical/behavior and performance evidence where relevant; revert failed changes. |
| Preserve/defer | Required flexibility or meaningful isolation; uncertain callers, stale/inadequate tests, external compatibility, protected oracle, unconfirmed business semantics or architectural changes beyond intent. Route mandatory issues through existing QStack gates, do not guess. |

For quant paths use existing QStack verification: PIT future perturbation, Batch == Step, label purge/embargo where relevant, independent oracle/reference, numeric tolerance AND discrete decision equivalence, and applicable measured performance budgets. A passing test suite alone is not proof. Keep check independence; never modify expected results, weaken assertions or expand tolerances to accommodate cleanup. If an applicable required check cannot run, report it as blocked, not pass. Do not access unauthorized data/hosts to gather evidence. A generic no-change pass does not excuse a failing required check.

Keep one compact receipt in the existing PR description / verification record or host check output, rather than introducing a database or new state machine:

```yaml
simplify:
  scope: pr_diff
  status: pass_no_change # or pass_changed, not_applicable, blocked
  review_revision: <existing host revision reference>
  comparison_base: <existing host base reference>
  harness: <actual native tool or fallback>
  review_context: <independent or shared>
  applied: []
  preserved: [] # material flexibility / independent paths + reason
  deferred: [] # evidence, risk and follow-up when needed
  verification: <link to current existing check / verification evidence>
```

These are example fields, not a new required storage format. Keep fast-path receipts small; record material findings only. Ready/merge checks should reject missing, stale or blocked required receipts, not a legitimate no-change result. The implementation review must validate how the actual host can enforce that requirement, without changing existing human gates.

## 6. Minimal implementation plan (after review)

1. Extend `skills/architect/SKILL.md` and the Greenfield playbook with the design pass. Add a concise shared `skills/simplify/SKILL.md` for the three contexts and a portable fallback. Use current native harness selection rules.
2. Extend `templates/project-policy-hook.md` and `skills/setup/SKILL.md` with the facts/references above. No target-project defaults hardcoded into Gaia.
3. Bind PR simplification to the common final delivery step in `skills/mode/SKILL.md`, Fast Path, ship/playbook and existing herdr-projects reviewer/check/PR paths; check native plugin availability and cross-harness installation/discovery. Reuse existing verification artifacts and documented GitHub/host mechanisms. Update README/command table, references, and manifests only where needed. Audit direct/manual PR routes and post-perf edits.
4. Add small offline protocol tests and representative local project dry-run reviews. Evaluate false positives and cost on a small diff, cross-module diff, and no-change case. No broad migrations, live execution, automatic merge, or runtime service.

## 7. Review requests for local agents

Each agent with local access to Endless, Devin or Opt-in should review this proposal **before implementation**, using its repository's actual source/design and current installed harness. Review is read-only unless separately assigned an authorized development task. Please attach findings to this Gaia PR with exact local code/design references (do not expose credentials, private data or code beyond authorized scope).

Return:
- Confirm/correct the project description, canonical modules, important extension seams and protected independent paths.
- Supply two or three concrete simplification candidates and at least one counterexample where naive deletion/reuse damages behavior or flexibility. Include code locations and reason, not just a style opinion.
- Identify required verification commands/fixtures, expected tolerances and resource budgets. Distinguish what is known, not yet run, and OPEN.
- Demonstrate (or propose a locally runnable check for) native Claude /simplify or Codex equivalent: actual invocation, scope control, review-context isolation, and PR/board integration/freshness. Report any native limitations rather than building around an imagined interface.
- Recommend the smallest change to QStack and local Policy Hook, and explicitly call out blockers or overengineering. No implementation, production execution or target repo modifications are implied by this review request.

Acceptance criteria for the eventual implementation PR:
- All three entry points work; design pass stays zero-business-logic; every code PR (including Fast/manual paths) requires a fresh applicable pass or blocks readiness; docs-only is explicit N/A; no new human gate or ambiguity scoring.
- Existing useful abstractions, API/behavior, independent verification, and accepted extension seams survive an adversarial counterexample; no forced edits or LOC objective.
- Native-first and portable fallback are demonstrated without double-running an unnecessary generic review; missing capability is reported accurately. Small diffs remain lightweight.
- Project-specific facts are derived from actual local evidence and confirmed in local hooks, not imported guesses. Unknown contract facts block risky changes.
- Required verification is independent and current after simplification/performance edits. Failed or unrun required checks are not marked pass; no authorization bypass.
- Gaia remains repository-agnostic, with a minimal diff and no new service or permanent scanner dependency.

## References

- [Boris Cherny on native /simplify and /batch](https://x.com/bcherny/status/2027534984534544489) (daily use and native parallel review; not evidence that Anthropic mandates every PR).
- [Anthropic official code-simplifier agent](https://github.com/anthropics/claude-plugins-official/blob/main/plugins/code-simplifier/agents/code-simplifier.md): clarity, exact behavior, project conventions, balance, recent-change scope.
- [Hermes simplify-code](https://github.com/NousResearch/hermes-agent/blob/main/skills/software-development/simplify-code/SKILL.md): reuse, quality, efficiency, altitude review; inspiration only, not a dependency.
- [Behavior Lock Refactor](https://github.com/smnicoletti/behavior-lock-refactor-agent-skill): contract-first cleanup and uncertainty handling; optional inspiration for deep work.
- Existing Gaia: [Architect](../../plugins/qstack/skills/architect/SKILL.md), [Mode](../../plugins/qstack/skills/mode/SKILL.md), [Verify](../../plugins/qstack/skills/verify/SKILL.md), [Policy Hook](../../plugins/qstack/templates/project-policy-hook.md), [Coordinator](../herdr-projects/qstack-coordinator.md).
