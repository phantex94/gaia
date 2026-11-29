# qstack under Antigravity (agy)

When a qstack skill (`/qstack:why`, `/qstack:mode`, ...) is active in agy:

- Paths like `../../references/...` are relative to that skill's `SKILL.md`.
- `AskUserQuestion` does not exist here: ask numbered choices in plain text,
  recommended option first, and wait for the answer.
- Harness names map to agy: `subagent` -> an agy subagent if one is offered,
  else Direct; `dynamic workflow` -> Direct (run the axes one after another);
  `swarm` and `goal` -> agy's `/swarm` and `/goal`, only where the skill allows.
