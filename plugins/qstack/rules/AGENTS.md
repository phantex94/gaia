# qstack and pstack under Antigravity (agy)

When a qstack skill (`/qstack:why`, `/qstack:mode`, ...) is active in agy:

- Paths like `../../references/...` are relative to that skill's `SKILL.md`.
- `AskUserQuestion` does not exist here: ask numbered choices in plain text,
  recommended option first, and wait for the answer.
- Harness names map to agy: `subagent` -> an agy subagent if one is offered,
  else Direct; `dynamic workflow` -> Direct (run the axes one after another);
  `swarm` and `goal` -> agy's `/swarm` and `/goal`, only where the skill allows.

When a pstack skill (`/pstack:<name>`) is active in agy, it uses Cursor names:
`Task` -> an agy subagent if offered, else Direct; `AskQuestion` -> a plain-text
question; another pstack skill -> read `~/.gemini/config/plugins/pstack/skills/<name>/SKILL.md`;
model slugs and Cursor-only subagent fields -> omit them and say so.
