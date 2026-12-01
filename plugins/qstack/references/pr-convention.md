# PR and Commit Convention

One format for commits, PR titles and PR messages. A repo points to this file from its Project Policy Hook. The Hook may add scopes or sections and may tighten rules; it never drops a section. A filled-in message: `../templates/pr-message-example.md`.

## Title (commits and PRs)

`type(scope): short description`

- **type**: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `chore`, `exp` (experiment or research run), `ops` (host or production change).
- **scope**: optional; the module or area. A repo may list its own, including task ids.
- **description**: imperative ("add", not "added"), no full stop. The whole title is at most 60 characters.

A squash merge makes the PR title the commit subject on the main branch. **With only one commit in the PR, hosts may use that commit's subject instead** (GitHub's "commit or PR title" setting does). Make the two the same.

| Real title (gaia) | Verdict |
| :--- | :--- |
| `docs(auto-research): add end-to-end architecture PNG` (PR #10) | Good. It had one commit, so main got that commit's subject, which is different and over 60 characters. |
| `Slice 0: gaia Project Policy Hook and intent folder` (PR #11) | Bad: no type, not imperative. Rewrite: `docs(hook): add gaia policy hook and intent folder`. |
| `Auto Research v0.2: native authority, adapter isolation and safe recovery` (PR #9) | Bad: no type, not imperative, over 60 characters. |

## Commit body

Say why when the title does not. End with `Task: <id>`, or `Task: N/A (<reason>)` when there is no task. A squash merge may keep only commit messages, so the id must be in them. Commit everything yourself. Merge commits from updating the branch, and commits the host makes, are exempt.

## PR message

Use these seven `##` headings, in this order. A section may say `N/A (<reason>)`. Something unknown is `OPEN (<reason>)`, never a guess.

1. **Summary**: one sentence.
2. **Why**: the task id and the intent file.
3. **Changes**: what changed, and where it differs from the approved plan.
4. **Verification**: commands, results and the revision or state they ran on, and what was not checked.
5. **Risk & rollback**: what could go wrong and how to undo it.
6. **Simplify receipt**: the format is pending in [gaia PR #12](https://github.com/phantex94/gaia/pull/12). Until it is approved, write `N/A (format pending: gaia PR #12)`.
7. **Not done & OPEN**: what was left out, and open questions.

After any later change to the PR, update the message where the host allows it, Verification first. Keep private names, data and evidence out of public PRs and commits.

## Checklist

- [ ] The PR title follows the format and is at most 60 characters.
- [ ] Each commit subject you wrote follows the format; each body ends with a `Task:` line.
- [ ] If the PR has one commit, its subject is the PR title.
- [ ] All seven sections are there, in order, and none is empty.
- [ ] Summary is one sentence, and Why names the task and intent (or `N/A` with a reason).
- [ ] Verification gives commands, results and revision or state, and covers the latest change.
- [ ] Every `N/A` and `OPEN` has a reason.
- [ ] Nothing private is in a public PR or commit.
