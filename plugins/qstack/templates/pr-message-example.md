# PR message example

A rewritten example, not the message that was posted. It restates gaia PR #11 (GAIA-8) from its recorded facts; anything not recorded is OPEN. Rules: `../references/pr-convention.md`.

PR title: `docs(hook): add gaia policy hook and intent folder`

Commit subjects and bodies, rewritten the same way:

```text
docs(intent): add hook and intent folder intent

Task: GAIA-8
```

```text
docs(hook): add policy hook and CLAUDE.md

Task: GAIA-8
```

```text
docs(intent): mark hook and intent folder delivered

Task: GAIA-8
```

```text
docs(hook): correct the remote execution wording

Review finding F1: the code has no remote execution, but a reference
describes a remote design. The target design is left to a later slice.

Task: GAIA-8
```

PR message:

```markdown
## Summary
Add gaia's Project Policy Hook and a tracked intent folder.

## Why
Task GAIA-8, so later Auto Research slices have written rules to plan and review against. Intent: `docs/intent/GAIA-8-hook-intent-folder.yaml`.

## Changes
- Add `AGENTS.md` (the 7-section Hook), `CLAUDE.md` (only `@AGENTS.md`) and the intent file. No existing file changes.
- Differs from the approved plan: after review finding F1, Hook section 6 says that the code has no remote execution and that a later slice will define the remote design.

## Verification
- The task's `check.command` exited 0 with the section 6 edit in place, just before it was committed as `ec6de5f`. It runs the three suites in `AGENTS.md` section 7, then checks the deliverables.
- `(cd plugins/auto-research && uv run -q --no-project --with 'PyYAML>=6,<7' --with 'jsonschema>=4.20,<5' python -m unittest discover -s tests)`: 33 tests passed.
- `uv run -q --no-project --with pytest --with pyyaml python -m pytest -q plugins/compute-graph/scripts/test_compute_graph.py`: 8 tests passed.
- `node plugins/qstack/skills/attention/scripts/test_attention.mjs`: 37 tests passed.
- The three deliverable checks passed.
- Not run: compute-graph's TSX tests, which are not in the check. PIT and Batch == Step had nothing to run on in this docs-only change.

## Risk & rollback
- Risk: the tests cannot show that the Hook's rules are right; that needs human review.
- Rollback: OPEN (not recorded for this PR).

## Simplify receipt
N/A (format pending: gaia PR #12)

## Not done & OPEN
- Not done: the target remote design. Designing later slices is a non-goal.
- OPEN in the Hook (no evidence yet; agents must ask): exemplar modules, forbidden dependencies, repo-wide retention rules, the qstack and compute-graph design-source order, and extra medium+ triggers.
- OPEN (current tests do not prove them): the Core's authorized-window and log-replay checks.
```
