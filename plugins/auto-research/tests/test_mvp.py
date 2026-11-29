"""Offline regression: cognition vs native authority, refusal, recovery and review."""
import contextlib,json,sqlite3,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import researchctl as r
from mock_env import MockAdapter

class MVP(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'campaign';r.run(self.root,'init',execute=True,now=100)
    def action(self,cmd,p=None,at=100,execute=True,adapters=None):
        return r.run(self.root,cmd,p,execute=execute,now=at,adapters=adapters)['result']
    def approve(self):return self.action('approve')
    def lease(self,role='researcher',session='claude-1',at=100,ttl=100,model=None):
        h='claude_code' if role=='researcher' else 'codex'
        out=self.action('claim',dict(role=role,session=session,harness=h,model=model or h+'-mock',ttl=ttl),at)
        return {k:out[k] for k in ('session','generation')}
    def submit(self,a,i=1,arch='full',seed=42,h='H-001',at=100,execute=True):
        return self.action('submit',dict(id=f'EXP-{i}',hypothesis_id=h,proposal={'architecture':arch,'seed':seed},**a),at,execute)
    def dispatch(self,a,i=1,at=100,execute=True,adapters=None):return self.action('dispatch',dict(id=f'EXP-{i}',**a),at,execute,adapters)
    def experiment(self,a,i=1,arch='full',seed=42,h='H-001'):
        self.submit(a,i,arch,seed,h);return self.dispatch(a,i)
    def status(self):return self.action('status',execute=False)
    def edit(self,file,fn):
        p=self.root/'contracts'/file;d=yaml.safe_load(p.read_text());fn(d);p.write_text(yaml.safe_dump(d))
    def review(self,a,c,i=1,verdict='accept',purpose='final'):
        self.action('request-review',dict(id=f'REQ-{i}',purpose=purpose,question='Check evidence',**a))
        return self.action('review',dict(id=f'REV-{i}',request_id=f'REQ-{i}',verdict=verdict,finding='Evidence review',**c))
    def test_unapproved_dryrun(self):
        with self.assertRaisesRegex(r.Refusal,'NOT_APPROVED'):self.lease()
        r.run(self.root,'approve',execute=False,now=100);self.assertFalse((self.root/'ledger.sqlite').exists())
        self.approve();a=self.lease();self.submit(a,execute=False);self.assertEqual(self.status()['requests_used'],0)
        self.submit(a);self.dispatch(a,execute=False);self.assertFalse((self.root/'mock-native.sqlite').exists())
    def test_contract_lock(self):
        self.approve();self.edit('research.yaml',lambda x:x['budget'].update(research_requests=99))
        with self.assertRaisesRegex(r.Refusal,'APPROVED_CONTRACT_CHANGED'):self.status()
    def test_duplicate_yaml(self):
        p=self.root/'contracts/research.yaml';p.write_text(p.read_text()+'revision: 2\n')
        with self.assertRaisesRegex(r.Refusal,'INVALID_OR_DUPLICATE_KEY'):r.run(self.root,'validate')
    def test_real_and_sealed_refused(self):
        self.edit('research.yaml',lambda x:x['scope'].update(allowed_partitions=['sealed']))
        with self.assertRaisesRegex(r.Refusal,'SCHEMA_INVALID'):r.run(self.root,'validate')
        self.edit('research.yaml',lambda x:(x['scope'].update(allowed_partitions=['dev']),x.update(mode='real')))
        with self.assertRaisesRegex(r.Refusal,'ENV_NOT_ENABLED'):r.run(self.root,'validate')
    def test_invalid_native_limits(self):
        self.edit('research.yaml',lambda x:x['domain_limits'].update(extra=1))
        with self.assertRaisesRegex(ValueError,'INVALID_NATIVE_LIMITS'):r.run(self.root,'validate')
    def test_binding_and_unknown_field(self):
        self.edit('domain.research.yaml',lambda x:x.update(global_revision=2))
        with self.assertRaisesRegex(r.Refusal,'BINDING_MISMATCH'):r.run(self.root,'validate')
    def test_templates_and_schema_single_source(self):
        root=Path(r.__file__).resolve().parents[1]
        for f in ('research.yaml','domain.research.yaml'):self.assertEqual((self.root/'contracts'/f).read_bytes(),(root/'templates'/f).read_bytes())
        s=r.run(self.root,'schemas');self.assertEqual(s['global'],json.loads((root/'schemas/global.schema.json').read_text()));self.assertEqual(s['domains']['mock'],json.loads((root/'schemas/mock-domain.schema.json').read_text()))
    def test_renew_and_fencing(self):
        self.approve();a=self.lease(ttl=5);renew=self.action('renew',dict(role='researcher',harness='claude_code',model='claude_code-mock',ttl=10,**a),104)
        self.assertEqual((renew['generation'],renew['expires']),(1,114));self.submit(a,at=106)
        b=self.lease(session='next',at=115)
        with self.assertRaisesRegex(r.Refusal,'LEASE_REQUIRED_OR_STALE'):self.dispatch(a,at=116)
        self.dispatch(b,at=116);self.assertEqual(self.status()['domain_budget']['used'],1)
    def test_declared_identity_mismatch(self):
        self.approve()
        with self.assertRaisesRegex(r.Refusal,'HARNESS_MISMATCH'):self.action('claim',dict(role='critic',session='x',harness='claude_code',model='same',ttl=100))
        a=self.lease();self.assertTrue(a['generation']);x=json.loads((self.root/'records/LEASE-3.json').read_text());self.assertEqual(x['payload']['identity_source'],'self_declared_mock')
    def test_reconcile_never_launches(self):
        self.approve();a=self.lease();self.submit(a);self.action('reconcile');self.assertEqual(self.status()['domain_budget']['used'],0);self.assertEqual(self.status()['pending'],['EXP-1'])
    def test_native_idempotence_after_lost_reply(self):
        self.approve();a=self.lease();self.submit(a);adapter=MockAdapter(self.root)
        original=adapter.submit
        def lost(*args):original(*args);raise TimeoutError('lost')
        adapter.submit=lost;self.dispatch(a,adapters={'mock':adapter});self.assertEqual(self.status()['native_states']['EXP-1'],'UNKNOWN')
        self.action('reconcile');self.assertEqual(self.status()['domain_budget']['used'],1);self.assertEqual(self.status()['evidence_ids'],['EV-EXP-1']);self.dispatch(a);self.assertEqual(self.status()['domain_budget']['used'],1)
    def test_unknown_lookup_no_submit(self):
        self.approve();a=self.lease();self.submit(a);adapter=MockAdapter(self.root)
        adapter.lookup=lambda *x:{'status':'UNKNOWN','reason':'ssh'}
        with patch.object(adapter,'submit',side_effect=AssertionError('unexpected launch')):
            self.dispatch(a,adapters={'mock':adapter});self.action('reconcile',adapters={'mock':adapter})
        self.assertEqual(self.status()['native_states']['EXP-1'],'UNKNOWN')
    def test_domain_authority_separate_from_request_budget(self):
        self.edit('domain.research.yaml',lambda x:x.update(max_experiments=1));self.approve();a=self.lease()
        self.experiment(a);self.experiment(a,2,'carve_b3');s=self.status();self.assertEqual((s['requests_used'],s['requests_limit'],s['domain_budget']['used'],s['domain_budget']['limit']),(2,6,1,1));self.assertEqual(s['native_states']['EXP-2'],'REJECTED')
    def test_native_concurrent_submit(self):
        self.edit('domain.research.yaml',lambda x:x.update(max_experiments=1));c=r.run(self.root,'validate');a=MockAdapter(self.root);p=a.prepare({'architecture':'full','seed':42},c);q=a.prepare({'architecture':'carve_b3','seed':42},c);bar=threading.Barrier(2);out=[]
        def f(e,pr):bar.wait();out.append(a.submit(e,pr,c)['status'])
        ts=[threading.Thread(target=f,args=(e,pr)) for e,pr in [('EXP-X',p),('EXP-Y',q)]]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertCountEqual(out,['SUCCEEDED','REJECTED']);self.assertEqual(a.budget(c)['used'],1)
    def test_atomic_request_budget(self):
        self.edit('research.yaml',lambda x:x['budget'].update(research_requests=1));self.approve();a=self.lease();bar=threading.Barrier(2);out=[]
        def f(i,arch):
            bar.wait()
            try:self.submit(a,i,arch);out.append('OK')
            except r.Refusal as e:out.append(str(e))
        ts=[threading.Thread(target=f,args=(1,'full')),threading.Thread(target=f,args=(2,'carve_b3'))]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertCountEqual(out,['OK','RESEARCH_REQUEST_BUDGET_EXHAUSTED'])
    def test_pause_blocks_dispatch(self):
        self.approve();a=self.lease();self.submit(a);self.action('pause',{'id':'CTL-pause'})
        with self.assertRaisesRegex(r.Refusal,'CAMPAIGN_NOT_ACTIVE'):self.dispatch(a)
        self.action('reconcile');self.assertEqual(self.status()['domain_budget']['used'],0)
    def test_abort_on_blocked_review(self):
        self.edit('research.yaml',lambda x:x['budget'].update(reviews=1));self.approve();a=self.lease();c=self.lease('critic','codex-1');self.experiment(a);self.review(a,c,verdict='blocked');self.assertEqual(self.status()['status'],'BLOCKED')
        with self.assertRaisesRegex(r.Refusal,'FINAL_REVIEW_REQUIRED'):self.action('close',{'id':'CTL-close'})
        self.action('abort',{'id':'CTL-abort','reason':'Unresolved critic'});self.assertEqual(self.status()['status'],'ABORTED')
        with self.assertRaisesRegex(r.Refusal,'TERMINAL_CAMPAIGN'):self.submit(a,2,'carve_b3')
    def test_deadline(self):
        self.approve();a=self.lease(at=3701)
        with self.assertRaisesRegex(r.Refusal,'DEADLINE_REACHED'):self.submit(a,at=3701)
    def test_parent_hypothesis_chain(self):
        self.approve();a=self.lease();self.experiment(a);self.action('hypothesis',dict(id='H-2',parent_id='H-001',claim='new',falsification='negative',evidence_id='EV-EXP-1',**a));self.experiment(a,2,'carve_b3',h='H-2');self.action('hypothesis',dict(id='H-3',parent_id='H-2',claim='next',falsification='negative',evidence_id='EV-EXP-2',**a));x=json.loads((self.root/'records/H-3.json').read_text());self.assertEqual(x['parent_refs'],['H-2','EV-EXP-2'])
    def test_append_only_incremental_export(self):
        self.approve();a=self.lease();p=self.root/'records/approval.json';mt=p.stat().st_mtime_ns;self.experiment(a);self.assertEqual(p.stat().st_mtime_ns,mt)
        with contextlib.closing(sqlite3.connect(self.root/'ledger.sqlite')) as c:
            with self.assertRaises(sqlite3.IntegrityError):c.execute("DELETE FROM records WHERE rid='EXP-1'")
        trace=self.root/'trace.jsonl';data=trace.read_bytes();trace.unlink();self.action('export');self.assertEqual(trace.read_bytes(),data)
        with trace.open('ab') as f:f.write(b'partial')
        self.action('decision',dict(id='DEC-1',rationale='x',next_action='close',**a));self.assertNotIn(b'partial',trace.read_bytes());self.assertEqual(len(trace.read_text().splitlines()),self.status()['record_count'])
    def test_review_distinct_session(self):
        self.approve();a=self.lease();c=self.lease('critic','claude-1');self.experiment(a)
        with self.assertRaisesRegex(r.Refusal,'INVALID_REVIEW_REQUEST'):self.review(a,c)
    def test_stale_final_review(self):
        self.approve();a=self.lease();c=self.lease('critic','codex-1');self.experiment(a);self.review(a,c);self.experiment(a,2,'carve_b3')
        with self.assertRaisesRegex(r.Refusal,'FINAL_REVIEW_REQUIRED'):self.action('close',{'id':'CTL-close'})
    def test_complete_negative(self):
        self.approve();a=self.lease();c=self.lease('critic','codex-1')
        for i,arch,seed in [(1,'full',42),(2,'carve_b3',42)]:self.experiment(a,i,arch,seed)
        self.review(a,c,1,'challenge','interim')
        for i,arch,seed in [(3,'full',17),(4,'carve_b3',17)]:self.experiment(a,i,arch,seed)
        self.review(a,c,2);o=self.action('close',{'id':'CTL-close'})['payload']['outcome'];self.assertEqual((o['decision'],o['hypothesis_status'],o['mean_delta']),('KEEP_BASELINE','INCONCLUSIVE',.0004));self.assertEqual((self.status()['status'],self.status()['domain_budget']['used']),('CLOSED',4))
    def test_reconcile_unapproved_does_not_create_db(self):
        with self.assertRaisesRegex(r.Refusal,'NOT_APPROVED'):self.action('reconcile',execute=False)
        self.assertFalse((self.root/'ledger.sqlite').exists())
    def test_known_native_identity_lost_never_resubmits(self):
        self.approve();a=self.lease();self.submit(a);adapter=MockAdapter(self.root)
        adapter.lookup=lambda *x:{'status':'RUNNING','native_ref':'native-X'}
        with patch.object(adapter,'submit',side_effect=AssertionError('unexpected launch')):self.dispatch(a,adapters={'mock':adapter})
        adapter.lookup=lambda *x:{'status':'NOT_FOUND'}
        with patch.object(adapter,'submit',side_effect=AssertionError('unexpected relaunch')):self.dispatch(a,adapters={'mock':adapter})
        self.assertEqual(self.status()['native_states']['EXP-1'],'UNKNOWN')
    def test_code_identity_and_review_provenance(self):
        self.approve();a=self.lease();c=self.lease('critic','codex-1');e=self.submit(a)
        self.assertTrue(all(e['payload']['prepared'][k] for k in ('code_ref','spec_ref','data_ref','evaluation_ref','gate_ref')))
        self.dispatch(a);v=self.review(a,c);self.assertEqual(v['payload']['reviewer_identity']['model'],'codex-mock')
    def test_adapter_replacement_no_core_change(self):
        # An unrelated payload and evaluator, not a subclass of MockAdapter.
        class Alt:
            name='alt';mode='mock';calls=0;results={}
            def describe(self):return {'revision':'alt-v1','domain_schema':{'type':'object'},'proposal_schema':r.obj(signal={'type':'string'})}
            def validate_contract(self,g,d):return {'reviews':1}
            def prepare(self,p,c):return dict(proposal=p,code_ref='alt-code',spec_ref='alt-spec',data_ref='alt-data',evaluation_ref='alt-eval',gate_ref='alt-gate',partition='dev')
            def budget(self,c):return {'owner':'alt','used':len(self.results)}
            def lookup(self,e,p,c):return self.results.get(e,{'status':'NOT_FOUND'})
            def submit(self,e,p,c):self.results[e]={'status':'SUCCEEDED','native_ref':'alt-'+e,'evidence':{'score':7}};return self.results[e]
            def outcome(self,ev,c):return {'score':ev[0]['score']}
        self.edit('research.yaml',lambda x:x.update(environment='alt'));alt=Alt();ad={'alt':alt};self.action('approve',adapters=ad)
        a=self.action('claim',dict(role='researcher',session='r',harness='claude_code',model='x',ttl=100),adapters=ad);a={k:a[k] for k in ('session','generation')}
        self.action('submit',dict(id='EXP-1',hypothesis_id='H-001',proposal={'signal':'abc'},**a),adapters=ad);self.dispatch(a,adapters=ad);self.assertEqual(self.action('status',execute=False,adapters=ad)['domain_budget']['used'],1)
if __name__=='__main__':unittest.main()
