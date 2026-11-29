"""Offline contract, transaction, recovery and synthetic research tests."""
import json
import contextlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import researchctl as r


class MVP(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'campaign'
        r.run(self.root, 'init', execute=True, now=100)

    def run_action(self, cmd, p=None, at=100, execute=True):
        return r.run(self.root, cmd, p, execute=execute, now=at)['result']

    def approve(self):
        return self.run_action('approve')

    def lease(self, role='researcher', session='claude-1', at=100, ttl=100):
        out = self.run_action('claim', dict(role=role, session=session, ttl=ttl), at)
        return {k: out[k] for k in ('session', 'generation')}

    def submit(self, lease, i=1, architecture='full', seed=42, at=100):
        return self.run_action('submit', dict(id=f'EXP-{i}', hypothesis_id='H-001', architecture=architecture, seed=seed, **lease), at)

    def update_yaml(self, fn, change):
        p = self.root / 'contracts' / fn
        d = yaml.safe_load(p.read_text()); change(d); p.write_text(yaml.safe_dump(d))

    def test_unapproved_and_dry_run(self):
        with self.assertRaisesRegex(r.Refusal, 'NOT_APPROVED'):
            self.run_action('claim', dict(role='researcher', session='a', ttl=10))
        r.run(self.root, 'approve', execute=False, now=100)
        self.assertFalse((self.root / 'ledger.sqlite').exists())
        self.approve(); a = self.lease()
        self.run_action('submit', dict(id='EXP-1', hypothesis_id='H-001', architecture='full', seed=42, **a), execute=False)
        self.assertEqual(self.run_action('status', execute=False)['experiments_used'], 0)

    def test_approval_and_config_lock(self):
        self.approve(); self.update_yaml('research.yaml', lambda x: x['budget'].update(experiments=99))
        with self.assertRaisesRegex(r.Refusal, 'APPROVED_CONTRACT_CHANGED'):
            self.run_action('status', execute=False)

    def test_strict_schema_and_duplicate_key(self):
        p = self.root / 'contracts/research.yaml'
        p.write_text(p.read_text() + 'revision: 2\n')
        with self.assertRaisesRegex(r.Refusal, 'INVALID_OR_DUPLICATE_KEY'):
            r.run(self.root, 'validate')

    def test_sealed_and_real_mode_fail_closed(self):
        self.update_yaml('research.yaml', lambda x: x['scope'].update(allowed_partitions=['sealed']))
        with self.assertRaisesRegex(r.Refusal, 'SCHEMA_INVALID'):
            r.run(self.root, 'validate')
        self.update_yaml('research.yaml', lambda x: (x['scope'].update(allowed_partitions=['dev']), x.update(mode='real')))
        with self.assertRaisesRegex(r.Refusal, 'SCHEMA_INVALID'):
            r.run(self.root, 'validate')

    def test_unknown_field_and_contract_binding(self):
        self.update_yaml('domain.research.yaml', lambda x: x.update(global_revision=2))
        with self.assertRaisesRegex(r.Refusal, 'BINDING_MISMATCH'):
            r.run(self.root, 'validate')

    def test_recovery_fencing_and_idempotency(self):
        self.approve(); a = self.lease(ttl=5)
        self.submit(a); self.submit(a)
        # The session goes away after dispatch; reconciliation retrieves fixture exactly once.
        self.run_action('reconcile', at=106)
        self.run_action('reconcile', at=107)
        b = self.lease(session='codex-recovery', at=107)
        with self.assertRaisesRegex(r.Refusal, 'LEASE_REQUIRED_OR_STALE'):
            self.submit(a, i=2, architecture='carve_b3', at=108)
        self.submit(b, at=108)  # same request after handoff
        s = self.run_action('status', at=108, execute=False)
        self.assertEqual((s['experiments_used'], len(s['evidence_ids'])), (1, 1))
        with self.assertRaisesRegex(r.Refusal, 'DUPLICATE_EXPERIMENT'):
            self.submit(b, i=9, at=108)

    def test_atomic_budget_competing_submit(self):
        self.update_yaml('domain.research.yaml', lambda x: x.update(max_experiments=1))
        self.approve(); a = self.lease()
        outcomes = []
        barrier = threading.Barrier(2)
        def submit(i, architecture):
            barrier.wait()
            try:
                self.submit(a, i, architecture); outcomes.append('ok')
            except r.Refusal as e:
                outcomes.append(str(e))
        ts = [threading.Thread(target=submit, args=(1, 'full')), threading.Thread(target=submit, args=(2, 'carve_b3'))]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertCountEqual(outcomes, ['ok', 'EXPLORATION_BUDGET_EXHAUSTED'])
        self.assertEqual(self.run_action('status', execute=False)['experiments_used'], 1)

    def test_pause_and_deadline(self):
        self.approve(); a = self.lease(ttl=3600)
        self.run_action('pause', {'id':'CTL-1'})
        with self.assertRaisesRegex(r.Refusal, 'CAMPAIGN_NOT_ACTIVE'):
            self.submit(a)
        self.run_action('resume', {'id':'CTL-2'})
        b = self.lease(session='new', at=3701)
        with self.assertRaisesRegex(r.Refusal, 'DEADLINE_REACHED'):
            self.submit(b, at=3701)

    def test_append_only_and_export_rebuild(self):
        self.approve(); a = self.lease(); self.submit(a); self.run_action('reconcile')
        with contextlib.closing(sqlite3.connect(self.root/'ledger.sqlite')) as c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("DELETE FROM records WHERE rid='EXP-1'")
        trace = self.root / 'trace.jsonl'; original = trace.read_bytes(); trace.unlink()
        self.run_action('export'); self.assertEqual(trace.read_bytes(), original)

    def test_review_requires_distinct_session_and_request(self):
        self.approve(); a = self.lease(); self.submit(a); self.run_action('reconcile')
        self.run_action('request-review', dict(id='REQ-1', purpose='final', question='Check evidence', **a))
        c = self.lease('critic', 'claude-1')
        with self.assertRaisesRegex(r.Refusal, 'INVALID_REVIEW_REQUEST'):
            self.run_action('review', dict(id='REV-1', request_id='REQ-1', verdict='accept', finding='Not independent', **c))
        with self.assertRaisesRegex(r.Refusal, 'FINAL_REVIEW_REQUIRED'):
            self.run_action('close', {'id':'CTL-close'})

    def test_complete_negative_research_and_review(self):
        self.approve(); a = self.lease(); c = self.lease('critic','codex-1')
        for i,arch,seed in [(1,'full',42),(2,'carve_b3',42)]:
            self.submit(a,i,arch,seed); self.run_action('reconcile')
        self.run_action('decision',dict(id='DEC-1',rationale='Single seed is insufficient',next_action='replicate',**a))
        self.run_action('request-review', dict(id='REQ-1',purpose='interim',question='Check selection',**a))
        rv=dict(id='REV-1',request_id='REQ-1',verdict='challenge',finding='Replicate on second seed',**c)
        self.run_action('review',rv); self.run_action('review',rv)
        for i,arch,seed in [(3,'full',17),(4,'carve_b3',17)]:
            self.submit(a,i,arch,seed); self.run_action('reconcile')
        self.run_action('decision',dict(id='DEC-2',rationale='Second seed contradicts first',next_action='keep_baseline',**a))
        self.run_action('request-review',dict(id='REQ-2',purpose='final',question='Check negative conclusion',**a))
        self.run_action('review',dict(id='REV-2',request_id='REQ-2',verdict='accept',finding='Insufficient stable improvement',**c))
        result=self.run_action('close',{'id':'CTL-close'})['payload']['outcome']
        self.assertEqual(result['decision'],'KEEP_BASELINE')
        self.assertEqual(result['hypothesis_status'],'INCONCLUSIVE')
        self.assertEqual(result['mean_delta'], .0004)
        s=json.loads((self.root/'state.json').read_text())
        self.assertEqual((s['status'],s['experiments_used'],s['reviews_used']),('CLOSED',4,2))
        trace=[json.loads(x) for x in (self.root/'trace.jsonl').read_text().splitlines()]
        self.assertEqual(len(trace), len({x['record_id'] for x in trace}))


if __name__ == '__main__': unittest.main()
