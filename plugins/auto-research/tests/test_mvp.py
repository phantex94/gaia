"""Offline regression: cognition vs native authority, refusal, recovery and review."""
import contextlib
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import researchctl as r
from mock_env import MockAdapter


class MVP(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'campaign'
        r.run(self.root, 'init', execute=True, now=100)

    def action(self, command, params=None, at=100, execute=True, adapters=None):
        return r.run(self.root, command, params, execute=execute, now=at, adapters=adapters)['result']

    def approve(self):
        return self.action('approve')

    def lease(self, role='researcher', session='claude-1', at=100, ttl=100, model=None):
        harness = 'claude_code' if role == 'researcher' else 'codex'
        lease = self.action('claim', dict(role=role, session=session, harness=harness, model=model or harness + '-mock', ttl=ttl), at)
        return {key: lease[key] for key in ('session', 'generation')}

    def submit(self, researcher, number=1, architecture='full', seed=42, hypothesis_id='H-001', at=100, execute=True):
        return self.action('submit', dict(id=f'EXP-{number}', hypothesis_id=hypothesis_id, proposal={'architecture': architecture, 'seed': seed}, **researcher), at, execute)

    def dispatch(self, researcher, number=1, at=100, execute=True, adapters=None):
        return self.action('dispatch', dict(id=f'EXP-{number}', **researcher), at, execute, adapters)

    def experiment(self, researcher, number=1, architecture='full', seed=42, hypothesis_id='H-001'):
        self.submit(researcher, number, architecture, seed, hypothesis_id)
        return self.dispatch(researcher, number)

    def status(self):
        return self.action('status', execute=False)

    def edit(self, file, update):
        config_path = self.root / 'contracts' / file
        config = yaml.safe_load(config_path.read_text())
        update(config)
        config_path.write_text(yaml.safe_dump(config))

    def review(self, researcher, critic, number=1, verdict='accept', purpose='final'):
        self.action('request-review', dict(id=f'REQ-{number}', purpose=purpose, question='Check evidence', **researcher))
        return self.action('review', dict(id=f'REV-{number}', request_id=f'REQ-{number}', verdict=verdict, finding='Evidence review', **critic))

    def test_unapproved_dryrun(self):
        with self.assertRaisesRegex(r.Refusal, 'NOT_APPROVED'):
            self.lease()
        r.run(self.root, 'approve', execute=False, now=100)
        self.assertFalse((self.root / 'ledger.sqlite').exists())
        self.approve()
        researcher = self.lease()
        self.submit(researcher, execute=False)
        self.assertEqual(self.status()['requests_used'], 0)
        self.submit(researcher)
        self.dispatch(researcher, execute=False)
        self.assertFalse((self.root / 'mock-native.sqlite').exists())

    def test_contract_lock(self):
        self.approve()
        self.edit('research.yaml', lambda value: value['budget'].update(research_requests=99))
        with self.assertRaisesRegex(r.Refusal, 'APPROVED_CONTRACT_CHANGED'):
            self.status()

    def test_duplicate_yaml(self):
        config_path = self.root / 'contracts/research.yaml'
        config_path.write_text(config_path.read_text() + 'revision: 2\n')
        with self.assertRaisesRegex(r.Refusal, 'INVALID_OR_DUPLICATE_KEY'):
            r.run(self.root, 'validate')

    def test_real_and_sealed_refused(self):
        self.edit('research.yaml', lambda value: value['scope'].update(allowed_partitions=['sealed']))
        with self.assertRaisesRegex(r.Refusal, 'SCHEMA_INVALID'):
            r.run(self.root, 'validate')
        self.edit('research.yaml', lambda value: (value['scope'].update(allowed_partitions=['dev']), value.update(mode='real')))
        with self.assertRaisesRegex(r.Refusal, 'ENV_NOT_ENABLED'):
            r.run(self.root, 'validate')

    def test_invalid_native_limits(self):
        self.edit('research.yaml', lambda value: value['domain_limits'].update(extra=1))
        with self.assertRaisesRegex(ValueError, 'INVALID_NATIVE_LIMITS'):
            r.run(self.root, 'validate')

    def test_binding_and_unknown_field(self):
        self.edit('domain.research.yaml', lambda value: value.update(global_revision=2))
        with self.assertRaisesRegex(r.Refusal, 'BINDING_MISMATCH'):
            r.run(self.root, 'validate')

    def test_templates_and_schema_single_source(self):
        root = Path(r.__file__).resolve().parents[1]
        for filename in ('research.yaml', 'domain.research.yaml'):
            self.assertEqual((self.root / 'contracts' / filename).read_bytes(), (root / 'templates' / filename).read_bytes())
        schemas = r.run(self.root, 'schemas')
        self.assertEqual(schemas['global'], json.loads((root / 'schemas/global.schema.json').read_text()))
        self.assertEqual(schemas['domains']['mock'], json.loads((root / 'schemas/mock-domain.schema.json').read_text()))

    def test_renew_and_fencing(self):
        self.approve()
        researcher = self.lease(ttl=5)
        renew = self.action('renew', dict(role='researcher', harness='claude_code', model='claude_code-mock', ttl=10, **researcher), 104)
        self.assertEqual((renew['generation'], renew['expires']), (1, 114))
        self.submit(researcher, at=106)
        successor = self.lease(session='next', at=115)
        with self.assertRaisesRegex(r.Refusal, 'LEASE_REQUIRED_OR_STALE'):
            self.dispatch(researcher, at=116)
        self.dispatch(successor, at=116)
        self.assertEqual(self.status()['domain_budget']['used'], 1)

    def test_declared_identity_mismatch(self):
        self.approve()
        with self.assertRaisesRegex(r.Refusal, 'HARNESS_MISMATCH'):
            self.action('claim', dict(role='critic', session='x', harness='claude_code', model='same', ttl=100))
        researcher = self.lease()
        self.assertTrue(researcher['generation'])
        value = json.loads((self.root / 'records/LEASE-3.json').read_text())
        self.assertEqual(value['payload']['identity_source'], 'self_declared_mock')

    def test_reconcile_never_launches(self):
        self.approve()
        researcher = self.lease()
        self.submit(researcher)
        self.action('reconcile')
        self.assertEqual(self.status()['domain_budget']['used'], 0)
        self.assertEqual(self.status()['pending'], ['EXP-1'])

    def test_native_idempotence_after_lost_reply(self):
        self.approve()
        researcher = self.lease()
        self.submit(researcher)
        adapter = MockAdapter(self.root)
        original = adapter.submit

        def lost(*args):
            original(*args)
            raise TimeoutError('lost')
        adapter.submit = lost
        self.dispatch(researcher, adapters={'mock': adapter})
        self.assertEqual(self.status()['native_states']['EXP-1'], 'UNKNOWN')
        self.action('reconcile')
        self.assertEqual(self.status()['domain_budget']['used'], 1)
        self.assertEqual(self.status()['evidence_ids'], ['EV-EXP-1'])
        self.dispatch(researcher)
        self.assertEqual(self.status()['domain_budget']['used'], 1)

    def test_unknown_lookup_no_submit(self):
        self.approve()
        researcher = self.lease()
        self.submit(researcher)
        adapter = MockAdapter(self.root)
        adapter.lookup = lambda *value: {'status': 'UNKNOWN', 'reason': 'ssh'}
        with patch.object(adapter, 'submit', side_effect=AssertionError('unexpected launch')):
            self.dispatch(researcher, adapters={'mock': adapter})
            self.action('reconcile', adapters={'mock': adapter})
        self.assertEqual(self.status()['native_states']['EXP-1'], 'UNKNOWN')

    def test_domain_authority_separate_from_request_budget(self):
        self.edit('domain.research.yaml', lambda value: value.update(max_experiments=1))
        self.approve()
        researcher = self.lease()
        self.experiment(researcher)
        self.experiment(researcher, 2, 'carve_b3')
        state = self.status()
        self.assertEqual((state['requests_used'], state['requests_limit'], state['domain_budget']['used'], state['domain_budget']['limit']), (2, 6, 1, 1))
        self.assertEqual(state['native_states']['EXP-2'], 'REJECTED')

    def test_native_concurrent_submit(self):
        self.edit('domain.research.yaml', lambda value: value.update(max_experiments=1))
        contract = r.run(self.root, 'validate')
        adapter = MockAdapter(self.root)
        baseline = adapter.prepare({'architecture': 'full', 'seed': 42}, contract)
        alternative = adapter.prepare({'architecture': 'carve_b3', 'seed': 42}, contract)
        barrier = threading.Barrier(2)
        outcomes = []

        def submit_native(experiment_id, prepared):
            barrier.wait()
            stable_key = r.compose_stable_key(contract, experiment_id)
            outcomes.append(adapter.submit(stable_key, prepared, contract)['status'])
        threads = [threading.Thread(target=submit_native, args=(experiment_id, prepared)) for experiment_id, prepared in [('EXP-X', baseline), ('EXP-Y', alternative)]]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertCountEqual(outcomes, ['SUCCEEDED', 'REJECTED'])
        self.assertEqual(adapter.budget(contract)['used'], 1)

    def test_atomic_request_budget(self):
        self.edit('research.yaml', lambda value: value['budget'].update(research_requests=1))
        self.approve()
        researcher = self.lease()
        barrier = threading.Barrier(2)
        outcomes = []

        def submit_request(number, architecture):
            barrier.wait()
            try:
                self.submit(researcher, number, architecture)
                outcomes.append('OK')
            except r.Refusal as error:
                outcomes.append(str(error))
        threads = [threading.Thread(target=submit_request, args=(1, 'full')), threading.Thread(target=submit_request, args=(2, 'carve_b3'))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertCountEqual(outcomes, ['OK', 'RESEARCH_REQUEST_BUDGET_EXHAUSTED'])

    def test_pause_blocks_dispatch(self):
        self.approve()
        researcher = self.lease()
        self.submit(researcher)
        self.action('pause', {'id': 'CTL-pause'})
        with self.assertRaisesRegex(r.Refusal, 'CAMPAIGN_NOT_ACTIVE'):
            self.dispatch(researcher)
        self.action('reconcile')
        self.assertEqual(self.status()['domain_budget']['used'], 0)

    def test_abort_on_blocked_review(self):
        self.edit('research.yaml', lambda value: value['budget'].update(reviews=1))
        self.approve()
        researcher = self.lease()
        critic = self.lease('critic', 'codex-1')
        self.experiment(researcher)
        self.review(researcher, critic, verdict='blocked')
        self.assertEqual(self.status()['status'], 'BLOCKED')
        with self.assertRaisesRegex(r.Refusal, 'FINAL_REVIEW_REQUIRED'):
            self.action('close', {'id': 'CTL-close'})
        self.action('abort', {'id': 'CTL-abort', 'reason': 'Unresolved critic'})
        self.assertEqual(self.status()['status'], 'ABORTED')
        with self.assertRaisesRegex(r.Refusal, 'TERMINAL_CAMPAIGN'):
            self.submit(researcher, 2, 'carve_b3')

    def test_deadline(self):
        self.approve()
        researcher = self.lease(at=3701)
        with self.assertRaisesRegex(r.Refusal, 'DEADLINE_REACHED'):
            self.submit(researcher, at=3701)

    def test_parent_hypothesis_chain(self):
        self.approve()
        researcher = self.lease()
        self.experiment(researcher)
        self.action('hypothesis', dict(id='H-2', parent_id='H-001', claim='new', falsification='negative', evidence_id='EV-EXP-1', **researcher))
        self.experiment(researcher, 2, 'carve_b3', hypothesis_id='H-2')
        self.action('hypothesis', dict(id='H-3', parent_id='H-2', claim='next', falsification='negative', evidence_id='EV-EXP-2', **researcher))
        value = json.loads((self.root / 'records/H-3.json').read_text())
        self.assertEqual(value['parent_refs'], ['H-2', 'EV-EXP-2'])

    def test_append_only_incremental_export(self):
        self.approve()
        researcher = self.lease()
        approval_path = self.root / 'records/approval.json'
        original_mtime = approval_path.stat().st_mtime_ns
        self.experiment(researcher)
        self.assertEqual(approval_path.stat().st_mtime_ns, original_mtime)
        with contextlib.closing(sqlite3.connect(self.root / 'ledger.sqlite')) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM records WHERE rid='EXP-1'")
        trace = self.root / 'trace.jsonl'
        data = trace.read_bytes()
        trace.unlink()
        self.action('export')
        self.assertEqual(trace.read_bytes(), data)
        with trace.open('ab') as file:
            file.write(b'partial')
        self.action('decision', dict(id='DEC-1', rationale='x', next_action='close', **researcher))
        self.assertNotIn(b'partial', trace.read_bytes())
        self.assertEqual(len(trace.read_text().splitlines()), self.status()['record_count'])

    def test_review_distinct_session(self):
        self.approve()
        researcher = self.lease()
        critic = self.lease('critic', 'claude-1')
        self.experiment(researcher)
        with self.assertRaisesRegex(r.Refusal, 'INVALID_REVIEW_REQUEST'):
            self.review(researcher, critic)

    def test_stale_final_review(self):
        self.approve()
        researcher = self.lease()
        critic = self.lease('critic', 'codex-1')
        self.experiment(researcher)
        self.review(researcher, critic)
        self.experiment(researcher, 2, 'carve_b3')
        with self.assertRaisesRegex(r.Refusal, 'FINAL_REVIEW_REQUIRED'):
            self.action('close', {'id': 'CTL-close'})

    def test_complete_negative(self):
        self.approve()
        researcher = self.lease()
        critic = self.lease('critic', 'codex-1')
        for number, architecture, seed in [(1, 'full', 42), (2, 'carve_b3', 42)]:
            self.experiment(researcher, number, architecture, seed)
        self.review(researcher, critic, 1, 'challenge', 'interim')
        for number, architecture, seed in [(3, 'full', 17), (4, 'carve_b3', 17)]:
            self.experiment(researcher, number, architecture, seed)
        self.review(researcher, critic, 2)
        outcome = self.action('close', {'id': 'CTL-close'})['payload']['outcome']
        self.assertEqual((outcome['decision'], outcome['hypothesis_status'], outcome['mean_delta']), ('KEEP_BASELINE', 'INCONCLUSIVE', 0.0004))
        self.assertEqual((self.status()['status'], self.status()['domain_budget']['used']), ('CLOSED', 4))

    def test_reconcile_unapproved_does_not_create_db(self):
        with self.assertRaisesRegex(r.Refusal, 'NOT_APPROVED'):
            self.action('reconcile', execute=False)
        self.assertFalse((self.root / 'ledger.sqlite').exists())

    def test_known_native_identity_lost_never_resubmits(self):
        self.approve()
        researcher = self.lease()
        self.submit(researcher)
        adapter = MockAdapter(self.root)
        adapter.lookup = lambda *value: {'status': 'RUNNING', 'native_ref': 'native-X'}
        with patch.object(adapter, 'submit', side_effect=AssertionError('unexpected launch')):
            self.dispatch(researcher, adapters={'mock': adapter})
        adapter.lookup = lambda *value: {'status': 'NOT_FOUND'}
        with patch.object(adapter, 'submit', side_effect=AssertionError('unexpected relaunch')):
            self.dispatch(researcher, adapters={'mock': adapter})
        self.assertEqual(self.status()['native_states']['EXP-1'], 'UNKNOWN')

    def test_code_identity_and_review_provenance(self):
        self.approve()
        researcher = self.lease()
        critic = self.lease('critic', 'codex-1')
        experiment = self.submit(researcher)
        self.assertTrue(all((experiment['payload']['prepared'][key] for key in ('code_ref', 'spec_ref', 'data_ref', 'evaluation_ref', 'gate_ref'))))
        self.dispatch(researcher)
        review = self.review(researcher, critic)
        self.assertEqual(review['payload']['reviewer_identity']['model'], 'codex-mock')

    def test_adapter_replacement_no_core_change(self):
        # An unrelated payload and evaluator, not a subclass of MockAdapter.
        class Alt:
            name = 'alt'
            mode = 'mock'
            def __init__(self):
                self.results = {}

            def describe(self):
                return {'revision': 'alt-v1', 'domain_schema': {'type': 'object'}, 'proposal_schema': r.obj(signal={'type': 'string'})}

            def validate_contract(self, global_config, domain_config):
                return {'reviews': 1}

            def prepare(self, proposal, contract):
                return dict(proposal=proposal, code_ref='alt-code', spec_ref='alt-spec', data_ref='alt-data', evaluation_ref='alt-eval', gate_ref='alt-gate', partition='dev')

            def budget(self, contract):
                return {'owner': 'alt', 'used': len(self.results)}

            def lookup(self, stable_key, prepared, contract):
                return self.results.get(stable_key, {'status': 'NOT_FOUND'})

            def submit(self, stable_key, prepared, contract):
                self.results[stable_key] = {'status': 'SUCCEEDED', 'native_ref': 'alt-' + stable_key, 'evidence': {'score': 7}}
                return self.results[stable_key]

            def outcome(self, evidence, contract):
                return {'score': evidence[0]['score']}
        self.edit('research.yaml', lambda value: value.update(environment='alt'))

        alt = Alt()
        adapters = {'alt': alt}
        self.action('approve', adapters=adapters)
        researcher = self.action('claim', dict(role='researcher', session='r', harness='claude_code', model='x', ttl=100), adapters=adapters)
        researcher = {key: researcher[key] for key in ('session', 'generation')}
        self.action('submit', dict(id='EXP-1', hypothesis_id='H-001', proposal={'signal': 'abc'}, **researcher), adapters=adapters)
        self.dispatch(researcher, adapters=adapters)
        self.assertEqual(self.action('status', execute=False, adapters=adapters)['domain_budget']['used'], 1)


    def test_shared_native_db_keeps_campaign_keys_distinct(self):
        # Separate cognition workspaces deliberately share one native database.
        adapter = MockAdapter(self.root)
        adapters = {"mock": adapter}
        keys = []
        native_refs = []
        for index, campaign_id in enumerate(("campaign-A", "campaign-B")):
            root = self.root if index == 0 else self.root.parent / "other-campaign"
            if index:
                r.run(root, "init", execute=True, now=100)
            for filename in ("research.yaml", "domain.research.yaml"):
                config_path = root / "contracts" / filename
                config = yaml.safe_load(config_path.read_text())
                config["campaign_id"] = campaign_id
                if filename == "domain.research.yaml":
                    config["max_experiments"] = 1
                config_path.write_text(yaml.safe_dump(config))
            contract = r.run(root, "validate", adapters=adapters)
            r.run(root, "approve", execute=True, now=100, adapters=adapters)
            lease = r.run(
                root, "claim",
                {"role": "researcher", "session": "researcher", "harness": "claude_code",
                 "model": "mock", "ttl": 100},
                execute=True, now=100, adapters=adapters,
            )["result"]
            identity = {field: lease[field] for field in ("session", "generation")}
            intent = r.run(
                root, "submit",
                {"id": "EXP-1", "hypothesis_id": "H-001",
                 "proposal": {"architecture": "full", "seed": 42}, **identity},
                execute=True, now=100, adapters=adapters,
            )["result"]
            stable_key = intent["payload"]["stable_key"]
            self.assertEqual(json.loads(stable_key), [campaign_id, contract["contract_id"], "EXP-1"])
            keys.append(stable_key)
            prepared = intent["payload"]["prepared"]
            with patch.object(adapter, "lookup", wraps=adapter.lookup) as lookup, \
                 patch.object(adapter, "submit", wraps=adapter.submit) as submit:
                result = r.run(
                    root, "dispatch", {"id": "EXP-1", **identity},
                    execute=True, now=100, adapters=adapters,
                )["result"]
                lookup.assert_called_once_with(stable_key, prepared, contract)
                submit.assert_called_once_with(stable_key, prepared, contract)
            native_refs.append(result["payload"]["observation"]["native_ref"])
            self.assertEqual(result["payload"]["native_status"], "SUCCEEDED")
            self.assertEqual(adapter.budget(contract)["used"], 1)
            evidence = json.loads((root / "records/EV-EXP-1.json").read_text())
            self.assertEqual(evidence["payload"]["stable_key"], stable_key)
        self.assertEqual(len(set(keys)), 2)
        self.assertEqual(len(set(native_refs)), 2)
        with contextlib.closing(sqlite3.connect(adapter.path)) as connection:
            persisted = connection.execute("SELECT stable_key FROM native").fetchall()
        self.assertCountEqual([row[0] for row in persisted], keys)

    def test_native_same_key_replay_and_spec_conflict(self):
        contract = r.run(self.root, "validate")
        adapter = MockAdapter(self.root)
        stable_key = r.compose_stable_key(contract, "EXP-1")
        baseline = adapter.prepare({"architecture": "full", "seed": 42}, contract)
        alternative = adapter.prepare({"architecture": "carve_b3", "seed": 42}, contract)
        first = adapter.submit(stable_key, baseline, contract)
        self.assertEqual(adapter.submit(stable_key, baseline, contract), first)
        self.assertEqual(adapter.lookup(stable_key, baseline, contract), first)
        for operation in (adapter.submit, adapter.lookup):
            with self.assertRaisesRegex(ValueError, "NATIVE_ID_CONFLICT"):
                operation(stable_key, alternative, contract)
        self.assertEqual(adapter.budget(contract)["used"], 1)

    def test_reconcile_reuses_persisted_key_after_lost_reply(self):
        self.approve()
        researcher = self.lease()
        intent = self.submit(researcher)
        stable_key = intent["payload"]["stable_key"]
        prepared = intent["payload"]["prepared"]
        contract = r.run(self.root, "validate")
        adapter = MockAdapter(self.root)
        native_submit = adapter.submit

        def lose_reply(key, proposal, approved_contract):
            self.assertEqual(key, stable_key)
            native_submit(key, proposal, approved_contract)
            raise TimeoutError("lost acknowledgement")

        with patch.object(adapter, "submit", side_effect=lose_reply):
            self.dispatch(researcher, adapters={"mock": adapter})
        self.assertEqual(self.status()["native_states"]["EXP-1"], "UNKNOWN")
        authorization = json.loads((self.root / "records/DSP-EXP-1.json").read_text())
        self.assertEqual(authorization["payload"]["stable_key"], stable_key)
        with patch.object(adapter, "lookup", wraps=adapter.lookup) as lookup, \
             patch.object(adapter, "submit", side_effect=AssertionError("unexpected relaunch")):
            self.action("reconcile", adapters={"mock": adapter})
            lookup.assert_called_once_with(stable_key, prepared, contract)
        evidence = json.loads((self.root / "records/EV-EXP-1.json").read_text())
        self.assertEqual(evidence["payload"]["stable_key"], stable_key)
        self.assertEqual(adapter.budget(contract)["used"], 1)

    def test_contract_revision_does_not_reset_mock_campaign_budget(self):
        self.edit("domain.research.yaml", lambda config: config.update(max_experiments=1))
        first_contract = r.run(self.root, "validate")
        adapter = MockAdapter(self.root)
        first_key = r.compose_stable_key(first_contract, "EXP-1")
        prepared = adapter.prepare({"architecture": "full", "seed": 42}, first_contract)
        self.assertEqual(adapter.submit(first_key, prepared, first_contract)["status"], "SUCCEEDED")
        # A second, independently validated contract for the same campaign is distinct
        # in identity, but shares that campaign's native allowance.
        self.edit("research.yaml", lambda config: config.update(revision=2))
        self.edit("domain.research.yaml", lambda config: config.update(global_revision=2))
        second_contract = r.run(self.root, "validate")
        second_key = r.compose_stable_key(second_contract, "EXP-1")
        self.assertNotEqual(first_key, second_key)
        self.assertEqual(adapter.budget(second_contract)["used"], 1)
        self.assertEqual(adapter.lookup(second_key, prepared, second_contract)["status"], "NOT_FOUND")
        self.assertEqual(adapter.submit(second_key, prepared, second_contract)["status"], "REJECTED")

    def test_legacy_native_key_schema_refused(self):
        contract = r.run(self.root, "validate")
        adapter = MockAdapter(self.root)
        with contextlib.closing(sqlite3.connect(adapter.path)) as connection:
            connection.execute("CREATE TABLE native(eid TEXT PRIMARY KEY,spec TEXT,body TEXT)")
            connection.execute("INSERT INTO native VALUES(?,?,?)", ("EXP-1", "{}", "{}"))
            connection.commit()
        stable_key = r.compose_stable_key(contract, "EXP-1")
        prepared = adapter.prepare({"architecture": "full", "seed": 42}, contract)
        for operation in (adapter.submit, adapter.lookup):
            with self.assertRaisesRegex(ValueError, "NATIVE_IDENTITY_SCHEMA_MISMATCH"):
                operation(stable_key, prepared, contract)
        with contextlib.closing(sqlite3.connect(adapter.path)) as connection:
            self.assertEqual(connection.execute("SELECT eid FROM native").fetchall(), [("EXP-1",)])

    def test_legacy_intent_key_missing_fails_closed(self):
        self.approve()
        researcher = self.lease()
        intent = self.submit(researcher)
        # Construct the previous draft's record shape in an isolated test DB.
        intent["payload"].pop("stable_key")
        with contextlib.closing(sqlite3.connect(self.root / "ledger.sqlite")) as connection:
            connection.execute("DROP TRIGGER no_update")
            connection.execute("UPDATE records SET body=? WHERE rid='EXP-1'", (r.canonical(intent),))
            connection.commit()
        adapter = MockAdapter(self.root)
        with patch.object(adapter, "submit", side_effect=AssertionError("unexpected launch")):
            with self.assertRaisesRegex(r.Refusal, "STABLE_KEY_MISSING_OR_MISMATCH"):
                self.dispatch(researcher, adapters={"mock": adapter})
        self.assertFalse(adapter.path.exists())

if __name__ == '__main__':
    unittest.main()
