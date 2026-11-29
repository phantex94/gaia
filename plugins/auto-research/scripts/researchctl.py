#!/usr/bin/env python3
"""ARP cognition/coordination core. Shipped executable registry: offline Mock."""
import argparse, contextlib, fcntl, hashlib, json, os, sqlite3, tempfile, time
from pathlib import Path
import yaml
from jsonschema import Draft202012Validator
from domain import NATIVE_STATES, TERMINAL
from adapter_registry import registry

ROOT=Path(__file__).resolve().parents[1]
VERSION='arp/v0.2-mvp'
ID={'type':'string','pattern':r'^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$'}
TEXT={'type':'string','minLength':1}
POS={'type':'integer','minimum':1}
TERMINAL_CAMPAIGN={'CLOSED','ABORTED'}
class Refusal(ValueError): pass

def require(ok,reason):
    if not ok:raise Refusal(reason)
def obj(**fields):return {'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}
def check(schema,value):
    e=next(Draft202012Validator(schema).iter_errors(value),None)
    require(e is None,'SCHEMA_INVALID: '+(e.message if e else ''))
def schema(name):return json.loads((ROOT/'schemas'/name).read_text())
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
class StrictLoader(yaml.SafeLoader):pass
def mapping(loader,node):
    out={}
    for k,v in node.value:
        key=loader.construct_object(k)
        require(isinstance(key,str) and key not in out,'INVALID_OR_DUPLICATE_KEY')
        out[key]=loader.construct_object(v,deep=True)
    return out
StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,mapping)
def read_yaml(text):return yaml.load(text,Loader=StrictLoader)
def configs(root,adapters):
    g=read_yaml((root/'contracts/research.yaml').read_text());check(schema('global.schema.json'),g)
    a=adapters.get(g['environment']);require(a is not None and a.mode==g['mode'],'ENV_NOT_ENABLED')
    require(g['mode']=='mock','REAL_EXECUTION_NOT_ENABLED')
    require(g['execution']['primary']!=g['execution']['critic'],'CROSS_MODEL_REQUIRED')
    d=read_yaml((root/'contracts/domain.research.yaml').read_text());desc=a.describe();check(desc['domain_schema'],d)
    require(d['campaign_id']==g['campaign_id'] and d['global_revision']==g['revision'],'BINDING_MISMATCH')
    require(d['root']['id'].startswith('H-'),'ROOT_ID_NAMESPACE')
    effective=a.validate_contract(g,d)
    # Contract hash covers config values, adapter revision, effective limits; no dataset hash.
    body={'global':g,'domain':d,'effective':effective,'adapter_revision':desc['revision']}
    return {**body,'contract_id':g['campaign_id']+'@'+str(g['revision'])+':'+hashlib.sha256(canonical(body).encode()).hexdigest()[:16]},a

def init(root,execute,adapters):
    g=(ROOT/'templates/research.yaml').read_text();d=adapters['mock'].describe()['template']
    if not execute:return {'global':read_yaml(g),'domain':read_yaml(d),'dry_run':True}
    p=root/'contracts';p.mkdir(parents=True,exist_ok=True)
    for name,data in [('research.yaml',g),('domain.research.yaml',d)]:
        target=p/name
        if not target.exists():
            with target.open('x') as f:f.write(data)
    return configs(root,adapters)[0]
def atomic_write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

DDL='''CREATE TABLE IF NOT EXISTS records(seq INTEGER PRIMARY KEY,rid TEXT NOT NULL UNIQUE,body TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON records BEGIN SELECT RAISE(ABORT,'append_only'); END;
CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON records BEGIN SELECT RAISE(ABORT,'append_only'); END;
CREATE TRIGGER IF NOT EXISTS no_replace BEFORE INSERT ON records WHEN EXISTS(SELECT 1 FROM records WHERE rid=NEW.rid) BEGIN SELECT RAISE(ABORT,'append_only'); END;'''
class Ledger:
    def __init__(self,db,c,now,a):
        self.db,self.c,self.now,self.a=db,c,now,a;self.g=c['global'];self.d=c['domain']
        self.rows=[json.loads(r[0]) for r in db.execute('SELECT body FROM records ORDER BY seq')]
        self.by_id={r['record_id']:r for r in self.rows};self.approval=self.by_id.get('approval')
        if self.approval:require(canonical(self.approval['payload']['contract'])==canonical(c),'APPROVED_CONTRACT_CHANGED')
    def records(self,k):return [r for r in self.rows if r['record_type']==k]
    def emit(self,rid,k,actor,payload,parents=()):
        r=dict(schema='arp.record/v1',record_id=rid,record_type=k,campaign_id=self.g['campaign_id'],contract_id=self.c['contract_id'],actor=actor,created_at=self.now,visibility='research_open',parent_refs=list(parents),payload=payload)
        check(schema('record.schema.json'),r);require(all(p in self.by_id for p in parents),'MISSING_PARENT')
        if rid in self.by_id:
            old=self.by_id[rid];require(canonical({**r,'created_at':old['created_at'],'actor':old['actor']})==canonical(old),'ID_CONFLICT');return old
        self.db.execute('INSERT INTO records(rid,body) VALUES(?,?)',(rid,canonical(r)));self.rows.append(r);self.by_id[rid]=r;return r
    def state(self):
        outcomes={r['payload']['experiment_id']:r['payload']['native_status'] for r in self.records('native_observation')}
        intents=self.records('experiment');pending=[r['record_id'] for r in intents if outcomes.get(r['record_id']) not in TERMINAL]
        status=self.records('campaign_state');status=status[-1]['payload']['state'] if status else ('ACTIVE' if self.approval else 'DRAFT')
        return {'status':status,'mode':self.g['mode'],'pending':pending,'native_states':outcomes,
                'requests_used':len(intents),'requests_limit':self.g['budget']['research_requests'],
                'reviews_used':len(self.records('review_request')),'reviews_limit':self.c['effective']['reviews'],
                'evidence_ids':[r['record_id'] for r in self.records('evidence')],
                'record_count':len(self.rows)}
    def lease(self,role):
        xs=[r['payload'] for r in self.records('lease') if r['payload']['role']==role];return xs[-1] if xs else None
    def identity(self,role):
        l=self.lease(role)
        return {k:l[k] for k in ('harness','model','session','generation','identity_source')}
    def holder(self,role,p):
        l=self.lease(role);require(l and l['session']==p['session'] and l['generation']==p['generation'] and l['expires']>self.now,'LEASE_REQUIRED_OR_STALE')
        return l['harness']+':'+l['session']
    def active(self):
        require(self.state()['status']=='ACTIVE','CAMPAIGN_NOT_ACTIVE')
        require(self.now<self.approval['created_at']+self.g['budget']['elapsed_seconds'],'DEADLINE_REACHED')
    def experiment(self,eid):
        r=self.by_id.get(eid);require(r and r['record_type']=='experiment','UNKNOWN_EXPERIMENT');return r
    def observe(self,eid,observation):
        e=self.experiment(eid);status=observation.get('status');require(status in NATIVE_STATES,'BAD_NATIVE_STATUS')
        prev=self.state()['native_states'].get(eid)
        if prev in TERMINAL:
            # Never regress a final native fact or overwrite its evidence.
            prior=[r for r in self.records('native_observation') if r['payload']['experiment_id']==eid][-1]
            require(prior['payload']['observation']==observation,'NATIVE_TERMINAL_CONFLICT');return prior
        known=[r['payload']['observation'].get('native_ref') for r in self.records('native_observation') if r['payload']['experiment_id']==eid and r['payload']['observation'].get('native_ref')]
        if known and observation.get('native_ref'):require(all(x==observation['native_ref'] for x in known),'NATIVE_IDENTITY_CONFLICT')
        if status=='RUNNING':require(bool(observation.get('native_ref')),'NATIVE_IDENTITY_MISSING')
        if status=='SUCCEEDED':require(isinstance(observation.get('evidence'),dict) and bool(observation.get('native_ref')),'NATIVE_EVIDENCE_MISSING')
        payload={'experiment_id':eid,'native_status':status,'observation':observation}
        last=[r for r in self.records('native_observation') if r['payload']['experiment_id']==eid]
        if last and last[-1]['payload']==payload:return last[-1]
        r=self.emit('OBS-'+str(len(self.rows)+1),'native_observation','domain:'+self.a.name,payload,(eid,))
        if status=='SUCCEEDED':self.emit('EV-'+eid,'evidence','domain:'+self.a.name,{'experiment_id':eid,'native_ref':observation['native_ref'],'result':observation['evidence']},(eid,r['record_id']))
        return r
    def action(self,cmd,p):
        s=self.state();lease_fields=dict(session=ID,generation=POS)
        if cmd=='approve':
            check(obj(),p);require(not self.approval or s['status']=='ACTIVE','ALREADY_STOPPED')
            a=self.emit('approval','approval','human-mock',{'contract':self.c});self.emit(self.d['root']['id'],'hypothesis','human-mock',self.d['root'],('approval',));return a
        require(self.approval,'NOT_APPROVED')
        if cmd in ('status','export'):check(obj(),p);return s
        if cmd=='observe':return self.observe(p['id'],p['observation']) # internal only
        if cmd in ('pause','resume','block','abort','close'):
            fields=dict(id=ID);fields.update(reason=TEXT) if cmd in ('block','abort') else None;check(obj(**fields),p)
            require(p['id'].startswith('CTL-'),'CONTROL_ID_NAMESPACE');old=self.by_id.get(p['id']);target={'pause':'PAUSED','resume':'ACTIVE','block':'BLOCKED','abort':'ABORTED','close':'CLOSED'}[cmd]
            if old:
                require(old['record_type']=='campaign_state' and old['payload']['state']==target and old['payload'].get('reason')==p.get('reason'),'ID_CONFLICT');return old
            require(s['status'] not in TERMINAL_CAMPAIGN,'TERMINAL_CAMPAIGN')
            payload={'state':target};parents=()
            if cmd in ('block','abort'):payload.update(reason=p['reason'],pending=s['pending'])
            if cmd=='close':
                require(not s['pending'],'NOT_CLOSABLE')
                final=[r for r in self.records('review') if r['payload']['verdict']=='accept' and self.by_id[r['payload']['request_id']]['payload']['purpose']=='final' and self.by_id[r['payload']['request_id']]['payload']['evidence_ids']==s['evidence_ids'] and self.by_id[r['payload']['request_id']]['payload']['experiment_ids']==[x['record_id'] for x in self.records('experiment')]]
                require(final,'FINAL_REVIEW_REQUIRED')
                outcome=self.a.outcome([r['payload']['result'] for r in self.records('evidence')],self.c)
                self.emit('final-decision','decision','human-mock',outcome,tuple(s['evidence_ids'])+(final[-1]['record_id'],));payload['outcome']=outcome;parents=('final-decision',)
            return self.emit(p['id'],'campaign_state','human-mock',payload,parents)
        require(s['status'] not in TERMINAL_CAMPAIGN,'TERMINAL_CAMPAIGN')
        if cmd in ('claim','renew'):
            fields=dict(role={'enum':['researcher','critic']},session=ID,harness=TEXT,model=TEXT,ttl=POS)
            if cmd=='renew':fields['generation']=POS
            check(obj(**fields),p);require(p['ttl']<=3600,'LEASE_TTL_LIMIT')
            role=p['role'];expected=self.g['execution']['primary' if role=='researcher' else 'critic'];require(p['harness']==expected,'HARNESS_MISMATCH')
            prior=self.lease(role);live=prior and prior['expires']>self.now
            if cmd=='renew':require(live and prior['generation']==p['generation'] and prior['session']==p['session'] and prior['harness']==p['harness'] and prior['model']==p['model'],'LEASE_REQUIRED_OR_STALE')
            elif live:
                require(all(prior[k]==p[k] for k in ('session','harness','model')),'LEASE_BUSY');return prior
            gen=prior['generation'] if cmd=='renew' else (prior['generation']+1 if prior else 1)
            data={k:p[k] for k in ('role','session','harness','model')};data.update(generation=gen,expires=max(prior['expires'],self.now+p['ttl']) if cmd=='renew' else self.now+p['ttl'],identity_source='self_declared_mock')
            if data==prior:return prior
            self.emit('LEASE-'+str(len(self.rows)+1),'lease',p['session'],data);return data
        if cmd=='review':
            check(obj(id=ID,request_id=ID,verdict={'enum':['challenge','accept','blocked']},finding=TEXT,**lease_fields),p);require(p['id'].startswith('REV-'),'REVIEW_ID_NAMESPACE')
            actor=self.holder('critic',p);req=self.by_id.get(p['request_id']);require(req and req['record_type']=='review_request' and req['actor'].split(':',1)[1]!=p['session'],'INVALID_REVIEW_REQUEST')
            require(not any(r['payload']['request_id']==p['request_id'] and r['record_id']!=p['id'] for r in self.records('review')),'REVIEW_ALREADY_COMMITTED')
            data={k:p[k] for k in ('request_id','verdict','finding')}
            if p['id'] in self.by_id:
                prior=self.by_id[p['id']];require(prior['record_type']=='review' and all(prior['payload'][k]==v for k,v in data.items()),'ID_CONFLICT');return prior
            data['reviewer_identity']=self.identity('critic')
            result=self.emit(p['id'],'review',actor,data,(p['request_id'],))
            if req['payload']['purpose']=='final' and p['verdict']!='accept' and s['reviews_used']>=s['reviews_limit'] and s['status']=='ACTIVE':
                self.emit('BLOCK-'+str(len(self.rows)+1),'campaign_state','protocol',{'state':'BLOCKED','reason':'FINAL_REVIEW_UNRESOLVED','pending':s['pending']},(p['id'],))
            return result
        actor=self.holder('researcher',p) if all(k in p for k in lease_fields) else None;require(actor,'RESEARCHER_LEASE_REQUIRED')
        if cmd=='request-review':
            check(obj(id=ID,purpose={'enum':['interim','final']},question=TEXT,**lease_fields),p);require(p['id'].startswith('REQ-'),'REQUEST_ID_NAMESPACE')
            if p['id'] in self.by_id:
                old=self.by_id[p['id']];require(old['record_type']=='review_request' and all(old['payload'][k]==p[k] for k in ('purpose','question')),'ID_CONFLICT');return old
            require(s['evidence_ids'] and not s['pending'],'NO_COMPLETE_EVIDENCE');require(s['reviews_used']<s['reviews_limit'],'REVIEW_BUDGET_EXHAUSTED')
            require(all(any(v['payload']['request_id']==r['record_id'] for v in self.records('review')) for r in self.records('review_request')),'REVIEW_PENDING')
            data=dict(purpose=p['purpose'],question=p['question'],evidence_ids=s['evidence_ids'],experiment_ids=[x['record_id'] for x in self.records('experiment')],author_identity=self.identity('researcher'));return self.emit(p['id'],'review_request',actor,data,tuple(data['experiment_ids']+data['evidence_ids']))
        if cmd=='hypothesis':
            check(obj(id=ID,parent_id=ID,claim=TEXT,falsification=TEXT,evidence_id=ID,**lease_fields),p);require(p['id'].startswith('H-') and p['id']!=self.d['root']['id'],'HYPOTHESIS_ID_NAMESPACE')
            par=self.by_id.get(p['parent_id']);ev=self.by_id.get(p['evidence_id']);require(par and par['record_type']=='hypothesis' and ev and ev['record_type']=='evidence','CHILD_NOT_AUTHORIZED')
            require(self.experiment(ev['payload']['experiment_id'])['payload']['hypothesis_id']==p['parent_id'],'EVIDENCE_NOT_FOR_PARENT')
            require(self.g['scope']['allow_child'],'CHILD_NOT_AUTHORIZED')
            if p['id'] not in self.by_id:self.active()
            return self.emit(p['id'],'hypothesis',actor,{k:p[k] for k in ('claim','falsification')},(p['parent_id'],p['evidence_id']))
        if cmd=='submit':
            check(obj(id=ID,hypothesis_id=ID,proposal=self.a.describe()['proposal_schema'],**lease_fields),p);require(p['id'].startswith('EXP-') and len(p['id'])<=76,'EXPERIMENT_ID_NAMESPACE')
            h=self.by_id.get(p['hypothesis_id']);require(h and h['record_type']=='hypothesis','UNKNOWN_HYPOTHESIS')
            if p['id'] in self.by_id:
                old=self.experiment(p['id']);require(old['payload']['hypothesis_id']==p['hypothesis_id'] and old['payload']['proposal']==p['proposal'],'ID_CONFLICT');return old
            self.active();require(s['requests_used']<s['requests_limit'],'RESEARCH_REQUEST_BUDGET_EXHAUSTED');require(not s['pending'],'EXPERIMENT_IN_FLIGHT')
            prepared=self.a.prepare(p['proposal'],self.c);require(all(prepared.get(k) for k in ('code_ref','spec_ref','data_ref','evaluation_ref','gate_ref','partition')),'PREPARED_IDENTITY_REQUIRED')
            require(prepared['partition'] in self.g['scope']['allowed_partitions'],'PARTITION_FORBIDDEN')
            require(not any(canonical(r['payload']['prepared'])==canonical(prepared) for r in self.records('experiment')),'DUPLICATE_EXPERIMENT')
            return self.emit(p['id'],'experiment',actor,{'hypothesis_id':p['hypothesis_id'],'proposal':p['proposal'],'prepared':prepared},(p['hypothesis_id'],))
        if cmd=='dispatch':
            check(obj(id=ID,**lease_fields),p);e=self.experiment(p['id'])
            if p['id'] not in s['pending']:
                return [r for r in self.records('native_observation') if r['payload']['experiment_id']==p['id']][-1]
            self.active()
            # Persist dispatch authorization before external call; prior marker is reusable only with authoritative absence and current authorization.
            return self.emit('DSP-'+p['id'],'dispatch_intent',actor,{'experiment_id':p['id']},(p['id'],))
        if cmd=='decision':
            check(obj(id=ID,rationale=TEXT,next_action=TEXT,**lease_fields),p);require(p['id'].startswith('DEC-'),'DECISION_ID_NAMESPACE');require(s['evidence_ids'],'NO_EVIDENCE')
            return self.emit(p['id'],'decision',actor,{k:p[k] for k in ('rationale','next_action')},tuple(s['evidence_ids']))
        raise Refusal('UNSUPPORTED_ACTION')

def txn(path,c,now,a,cmd,p,execute,create=False):
    require(path.exists() or create,'NOT_APPROVED')
    with contextlib.closing(sqlite3.connect(path,timeout=10,isolation_level=None)) as db:
        if create:db.executescript(DDL)
        db.execute('BEGIN IMMEDIATE' if execute else 'BEGIN')
        try:
            l=Ledger(db,c,now,a);out=l.action(cmd,p);db.execute('COMMIT' if execute else 'ROLLBACK');return out
        except BaseException:db.execute('ROLLBACK');raise

def snapshot(path,c,now,a):
    require(path.exists(),'NOT_APPROVED')
    with contextlib.closing(sqlite3.connect(path,timeout=10,isolation_level=None)) as db:
        db.execute('BEGIN');l=Ledger(db,c,now,a);db.execute('COMMIT');return l

def exports(root,path,c,now,a,full=False):
    # Single-host export lock, no SQLite writer lock during filesystem fsync.
    with (root/'.export.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);l=snapshot(path,c,now,a);rows=l.rows;trace=root/'trace.jsonl';cp=root/'export-checkpoint.json'
        try:old=json.loads(cp.read_text());n=old['count'];ok=0<=n<=len(rows) and trace.stat().st_size==old['bytes'] and old['last_id']==(rows[n-1]['record_id'] if n else None)
        except (OSError,ValueError,KeyError,TypeError,IndexError):ok=False;n=0
        if full or not ok:n=0
        for r in rows[n:]:atomic_write(root/'records'/(r['record_id']+'.json'),canonical(r)+'\n')
        if n==0:atomic_write(trace,''.join(canonical(r)+'\n' for r in rows))
        elif n<len(rows):
            with trace.open('a',encoding='utf-8') as f:f.write(''.join(canonical(r)+'\n' for r in rows[n:]));f.flush();os.fsync(f.fileno())
        atomic_write(root/'state.json',canonical(l.state())+'\n')
        if l.approval and (n==0 or not (root/'approvals.json').exists()):
            atomic_write(root/'approvals.json',canonical(l.approval)+'\n');atomic_write(root/'effective-contract.json',canonical(l.c)+'\n')
        atomic_write(cp,canonical({'count':len(rows),'bytes':trace.stat().st_size,'last_id':rows[-1]['record_id'] if rows else None})+'\n')

def observe_safe(a,eid,prepared,c):
    try:o=a.lookup(eid,prepared,c);require(o.get('status') in NATIVE_STATES,'BAD_NATIVE_STATUS');return o
    except (OSError,TimeoutError,sqlite3.Error):return {'status':'UNKNOWN','reason':'LOOKUP_UNAVAILABLE'}

def run(root,command,p=None,execute=False,now=None,adapters=None):
    root=Path(root);p={} if p is None else p;now=time.time() if now is None else now;adapters=registry(root) if adapters is None else adapters
    if command=='init':return init(root,execute,adapters)
    if command=='schemas':return {'global':schema('global.schema.json'),'record':schema('record.schema.json'),'domains':{k:v.describe()['domain_schema'] for k,v in adapters.items()}}
    require(command!='observe','INTERNAL_ACTION');c,a=configs(root,adapters)
    if command=='validate':return c
    path=root/'ledger.sqlite'
    if command=='approve' and not execute and not path.exists():check(obj(),p);return {'valid':True,'dry_run':True}
    if command=='reconcile':
        check(obj(),p);l=snapshot(path,c,now,a);require(l.approval,'NOT_APPROVED');out=[]
        for eid in l.state()['pending']:
            if 'DSP-'+eid not in l.by_id:continue # never start an unlaunched proposal
            o=observe_safe(a,eid,l.experiment(eid)['payload']['prepared'],c)
            if o['status']=='NOT_FOUND' and any(x['payload']['experiment_id']==eid and x['payload']['observation'].get('native_ref') for x in l.records('native_observation')):
                o={'status':'UNKNOWN','reason':'NATIVE_IDENTITY_LOST'}
            out.append(txn(path,c,now,a,'observe',{'id':eid,'observation':o},execute))
        result=out
    elif command=='dispatch':
        # Validate and persist permission to start, then release local lock before any native call.
        result=txn(path,c,now,a,command,p,execute)
        if execute and result['record_type']=='dispatch_intent':
            l=snapshot(path,c,now,a);eid=p['id'];prepared=l.experiment(eid)['payload']['prepared']
            if eid not in l.state()['pending']:
                o=[r for r in l.records('native_observation') if r['payload']['experiment_id']==eid][-1]['payload']['observation']
            else:o=observe_safe(a,eid,prepared,c)
            known=any(x['payload']['experiment_id']==eid and x['payload']['observation'].get('native_ref') for x in l.records('native_observation'))
            if o['status']=='NOT_FOUND' and known:o={'status':'UNKNOWN','reason':'NATIVE_IDENTITY_LOST'}
            if o['status']=='NOT_FOUND':
                # Authoritative absence and stable-ID native submission are required.
                try:o=a.submit(eid,prepared,c)
                except (OSError,TimeoutError,sqlite3.Error):o={'status':'UNKNOWN','reason':'SUBMIT_UNCERTAIN'}
            result=txn(path,c,now,a,'observe',{'id':eid,'observation':o},True)
    else:result=txn(path,c,now,a,command,p,execute,create=command=='approve' and execute)
    if command=='status':
        try:result={**result,'domain_budget':a.budget(c)}
        except (OSError,TimeoutError,sqlite3.Error):result={**result,'domain_budget':{'status':'UNKNOWN'}}
    if execute and command!='status':exports(root,path,c,now,a,full=command=='export')
    return {'dry_run':not execute,'result':result}

COMMANDS=['init','schemas','validate','approve','claim','renew','submit','dispatch','reconcile','hypothesis','decision','request-review','review','pause','resume','block','abort','close','status','export']
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('command',choices=COMMANDS);ap.add_argument('--workspace',required=True,type=Path);ap.add_argument('--params',default='{}');ap.add_argument('--execute',action='store_true');a=ap.parse_args()
    try:print(json.dumps(run(a.workspace,a.command,json.loads(a.params),a.execute),ensure_ascii=False,indent=2,allow_nan=False))
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error,yaml.YAMLError) as e:print(json.dumps({'status':'REFUSED','reason':str(e)},ensure_ascii=False));return 4
    return 0
if __name__=='__main__':raise SystemExit(main())
