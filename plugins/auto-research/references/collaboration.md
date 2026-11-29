# Native hosts and Herdr (integration checklist)

One primary Researcher session and one on-demand independent Critic. Primary/critic can use Claude Code or Codex; the approved contract selects the harness. Goal or Loop drives bounded research steps; Cron is a recovery wakeup, not a new scheduler. For the first pilot use manual native sessions and explicit requests. No cron job or pane is created automatically by this package.

1. Record a request using `researchctl request-review`; save its REQ ID. Notify the target session using the locally verified Herdr communication interface, referencing campaign path and request ID, not dumping entire history.
2. Critic reads the approved contract and relevant exported records; claims a separate critic lease, records review with REQ ID and sends only the result reference. Do not send approval keystrokes, arbitrary shell input or protected data.
3. Researcher reads the persisted review, reconciles any pending experiments, decides. On notification loss, inspect ledger/export and replay the notification, not the experiment. Review request and result IDs are stable. Lease generation fences stale sessions.

Native syntax is version dependent: probe actual installed Claude Code/Codex/Herdr versions and help before enabling Goal, Loop, Cron or cross-pane dispatch. Gaia's existing historical documentation records Herdr 0.9.5 and herdr-projects 1.2.27; earlier discussions used 1.0.1. Do not upgrade, patch, or assume either version. Native install/dispatch/stop hooks and real cross-model execution have NOT been tested here. There is no auto-dispatch adapter or automated permission bypass in this release.
