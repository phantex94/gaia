# The PR convention on the herdr-projects board

How the board produces what [`pr-convention.md`](../../plugins/qstack/references/pr-convention.md) describes, and what an agent can control. Observed on 2026-12-01 in herdr-projects [v1.2.27](https://github.com/eliasstravik/shepherdr/tree/v1.2.27) by reading its source and docs, gaia's PRs and gaia's GitHub settings. Paths below are in that version; `finish/`, `land/` and `actions/` are under `crates/flow/src/`. Check again after an upgrade.

| What | How it is made, and where that was seen | What the agent can do |
| :--- | :--- | :--- |
| PR title | The task title when the PR is created (`finish/pipeline.rs:205`), at most 60 terminal cells (`docs/titles.md`). Seen on gaia #11. | With a human's permission, rename its own task before its first finish: `report <id> --title "<title>"`, without `--state` (`actions/filing.rs`). |
| PR body | The agent's **last message** when its finished turn was read from the saved conversation; otherwise a fresh closing note, or the message saved before (`finish/turn_ended.rs:236,250`). The board adds `Task: ...` and any `Closes #n` lines (`finish/pipeline.rs:204`). On gaia #11 the body is in Chinese, and GAIA-8's closing note is in English. | Make the PR message its last message, and start the closing note with the same text. The fallback may publish the whole note, so keep private details out of all of it. |
| Title and body later | Set only when the board creates the PR (`finish/pipeline.rs:193-217`). The only `gh pr edit` call found updates `Closes` lines (`land/closes.rs:47-56`). gaia #11's body names `1756bd4` as final, but `ec6de5f` came later; its second board review noted this as `minor`. | With a human's permission, use `gh pr edit` on its own task's PR and keep the `Task:` and `Closes` lines. |
| A PR the agent opened | Adopted if `gh pr create` returns no URL. A task started from a named branch looks for one first (`finish/pipeline.rs:196-217`). A wrong base is refused (`finish/already.rs`). | Nothing: the board's rules tell agents not to push. |
| Squash subject | The board passes `--squash` with no subject or body (`land/merge.rs:183-187`). gaia's GitHub setting is `COMMIT_OR_PR_TITLE` (`gh api repos/phantex94/gaia`). One-commit gaia #10 landed as `624d4fa` with the commit's subject, not the PR title. | Use the PR title as the subject when there is one commit. |
| Squash body | gaia's GitHub setting is `COMMIT_MESSAGES`. `69792be` (#11) has the commit messages, without the PR body or its `Task:` line. | Put `Task: <id>` in every commit body. |
| Board commits | Leftover files: the task title plus `Task:` (`finish/pipeline.rs:63-67`). Tracked files changed by the check: `Written by the check` plus `Task:` (`finish/pipeline.rs:143`). Merges from main: `docs/how-work-gets-done.md`, "The finish line". | Commit everything first. These commits are exempt. |
| Review | Runs only if `review.when` allows it. By default, findings of `major` or worse go back to the agent (`docs/gate.md`). The brief rates wording `minor` and includes up to 3,000 characters of the task description and 2,000 of the agent's message. The brief template read here adds no PR link (`finish/review_brief.rs`). Findings are posted on the PR (`finish/pipeline_end.rs:85`). | Nothing: the settings are the human's. |

## OPEN

- **Enforcement:** it needs review turned on and reviewer instructions that give these faults a severity. No real review round has tested that. From the second round on, a reviewer may add only critical new findings (`docs/gate.md`).
- **Keeping an open PR's text current:** the board does not refresh it, and nothing forces an agent or a human to update it before a merge.
- **PR body in git history:** the convention cannot put it there with this merge call and these GitHub settings.
- **Board commit messages:** agents cannot change the text the board writes.
- **Privacy in review comments:** the reviewer sees the task description and could repeat private names from it on a public PR. Instructions can ask it not to; nothing enforces that.
- **`gh pr edit` in a return round:** not tried on a board task.
