"""Synthetic native Env: separate transactional authority for fixture trials."""
import json
import sqlite3
from pathlib import Path
from contextlib import closing

FIXTURE = {('full',42): .0600, ('carve_b3',42): .0612,
           ('full',17): .0601, ('carve_b3',17): .0597}
ROOT = Path(__file__).resolve().parents[1]

def canon(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)

class MockAdapter:
    name='mock'; mode='mock'
    def __init__(self, root): self.path=Path(root)/'mock-native.sqlite'
    def describe(self):
        return {'environment':self.name,'mode':self.mode,'revision':'fixture-v1',
                'domain_schema':json.loads((ROOT/'schemas/mock-domain.schema.json').read_text()),
                'proposal_schema':json.loads((ROOT/'schemas/mock-proposal.schema.json').read_text()),
                'template':(ROOT/'templates/domain.research.yaml').read_text()}
    def validate_contract(self,g,d):
        limits=g['domain_limits']
        if set(limits)!= {'experiments','val_trials','gpu_hours'} or any(type(v) is not int or v<0 for v in limits.values()) or limits['experiments']<1:
            raise ValueError('INVALID_NATIVE_LIMITS')
        if g['scope']['allowed_partitions'] != ['dev'] or g['domain_limits']['val_trials'] or g['domain_limits']['gpu_hours']:
            raise ValueError('MOCK_DEV_ONLY')
        return {'native_experiments':min(g['domain_limits']['experiments'],d['max_experiments']),
                'reviews':min(g['budget']['reviews'],d['max_reviews'])}
    def prepare(self,p,c):
        if (p['architecture'],p['seed']) not in FIXTURE: raise ValueError('UNSUPPORTED_FIXTURE')
        return {'proposal':p,'code_ref':'mock:fixture-v1','spec_ref':canon(p),
                'data_ref':'mock:paired-ic-v1','evaluation_ref':'mock:replication-v1',
                'gate_ref':'mock:validated','partition':'dev'}
    def budget(self,c):
        n=0
        if self.path.exists():
            with closing(sqlite3.connect(self.path)) as db:
                n=db.execute('SELECT count(*) FROM native').fetchone()[0]
        limit=c['effective']['native_experiments']
        return {'owner':'mock-native','unit':'fixture_runs','used':n,'limit':limit,'remaining':limit-n}
    def lookup(self,eid,prepared,c):
        if not self.path.exists(): return {'status':'NOT_FOUND'}
        try:
            with closing(sqlite3.connect(self.path)) as db:
                row=db.execute('SELECT spec,body FROM native WHERE eid=?',(eid,)).fetchone()
            if not row:return {'status':'NOT_FOUND'}
            if row[0]!=canon(prepared):raise ValueError('NATIVE_ID_CONFLICT')
            return json.loads(row[1])
        except sqlite3.Error:return {'status':'UNKNOWN','reason':'NATIVE_LOOKUP_FAILED'}
    def submit(self,eid,prepared,c):
        # Single native transaction: stable ID binding + budget + result.
        with closing(sqlite3.connect(self.path,timeout=10,isolation_level=None)) as db:
            db.execute('CREATE TABLE IF NOT EXISTS native(eid TEXT PRIMARY KEY,spec TEXT NOT NULL,body TEXT NOT NULL)')
            db.execute('BEGIN IMMEDIATE')
            try:
                old=db.execute('SELECT spec,body FROM native WHERE eid=?',(eid,)).fetchone()
                if old:
                    if old[0]!=canon(prepared):raise ValueError('NATIVE_ID_CONFLICT')
                    out=json.loads(old[1])
                elif db.execute('SELECT count(*) FROM native').fetchone()[0]>=c['effective']['native_experiments']:
                    out={'status':'REJECTED','native_ref':'mock-'+eid,'reason':'NATIVE_BUDGET_EXHAUSTED'}
                    # A rejection is not a native trial. ARP retains its refusal evidence.
                else:
                    a=prepared['proposal']; ic=FIXTURE[(a['architecture'],a['seed'])]
                    out={'status':'SUCCEEDED','native_ref':'mock-'+eid,'evidence':{**a,'ic':ic,'partition':'dev'}}
                    db.execute('INSERT INTO native VALUES(?,?,?)',(eid,canon(prepared),canon(out)))
                db.execute('COMMIT');return out
            except BaseException:db.execute('ROLLBACK');raise
    def outcome(self,evidence,c):
        scores={(x['architecture'],x['seed']):x['ic'] for x in evidence}
        ds=[round(scores['carve_b3',s]-scores['full',s],10) for s in (42,17) if ('full',s) in scores and ('carve_b3',s) in scores]
        mean=round(sum(ds)/len(ds),10) if ds else None
        passed=len(ds)==2 and all(v>0 for v in ds) and mean>=c['domain']['min_mean_delta']
        return {'paired_deltas':ds,'mean_delta':mean,'decision':'FREEZE_MOCK' if passed else 'KEEP_BASELINE',
                'hypothesis_status':'SUPPORTED' if passed else 'INCONCLUSIVE','mock_only':True}
