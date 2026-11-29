# Native hosts and Herdr

One primary Researcher and on-demand Critic; roles can swap between Claude Code and Codex. Native Goal or Loop drives bounded ticks; Cron is recovery wakeup, Herdr carries cross-session notification. All drivers share persisted state, not conversations. No autonomous scheduler or installation of cron jobs.

1. Researcher persists `request-review` with REQ ID, experiment/evidence snapshot and author lease identity. Notify target session through the locally verified Herdr interface, passing workspace path and REQ ID only.
2. Critic claims distinct role/session and commits review with request ID, verdict, finding, declared harness/model. `renew` extends live lease without changing generation; takeover uses new generation. Host identity verification is required for real use; declaration is only a Mock audit field.
3. Researcher reads persisted result; bounded replication or final disposition. Lost notification is replayed by ID, not by restarting experiment. Unknown/approval-waiting panes must not receive automated confirmation input.

Actual native CLI integration needs smoke tests on installed versions. Use the commands in Skills/README in manual Mock sessions until Herdr dispatch and native Goal/Loop/Cron recovery are verified. No host auto-dispatch or permission bypass ships here; Antigravity support is deferred.
