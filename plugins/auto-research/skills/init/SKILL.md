---
name: init
description: Initialize and validate two explicit YAML contracts for an Auto Research Mock campaign.
---

Resolve the plugin root and read `references/INDEX.md`. Use trusted Python and `scripts/researchctl.py`; commands below use `P` for Python, `C` for script, `W` for new absolute workspace. Real execution is disabled.

```sh
$P $C init --workspace "$W"
$P $C init --workspace "$W" --execute
$P $C validate --workspace "$W"
```

Show both YAML drafts, resolve missing intent and constraints, preserve existing files. Human reviews and invokes `$P $C approve --workspace "$W" --execute`. Do not approve for the human. Pin approved contract and local release; use a new workspace for v0.2. No live Notion runtime dependency.
