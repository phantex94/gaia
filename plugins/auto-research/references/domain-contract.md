# Domain extension contract (design, not executable real adapter)

Gaia owns only the universal plugin and synthetic Mock AAL fixture. Endless, Alaska and Optin own their Domain Skill, YAML schema, experiment translation, evaluation and JSON payload. Never import project code or access real research data from the Mock CLI. Do not duplicate a project's trainer, registry or data governance.

Future adapter API: describe() -> versioned capabilities/schema; validate(proposal, effective_contract) -> typed refusal or compiled native spec; submit(stable_experiment_id, compiled_spec) -> authoritative execution ID; status(id) -> authoritative state; result(id) -> immutable evidence + native artifact references; reconcile(stable_experiment_id) -> existing native identity or unresolved status. Real adapter must provide an idempotent submit/lookup contract and controlled data permissions before activation.

Endless: E17 ExperimentSpec, E18 split and sealed authorization, E19 trial budget/history, E22 training, E24 run trace, E36 model lineage and AAL builder/controller. Data/label/mask and comparison frozen; PIT by construction. Val reads count via E19, including inherited selection history. Do not treat E20 built-in rank IC as 5d residual label-aligned IC. Required true interfaces, code revisions and eval protocol await verification in Endless. No real adapter is shipped here.

Mock: `scripts/mock_env.py` supplies a distinct fixture schema, experiment key, deterministic result and outcome. It is intentionally limited to four synthetic full/carve-B3 x seed comparisons. It exercises protocol machinery, not market science. Replacing Mock with a real adapter requires additional implementation and tests.
