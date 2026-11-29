#!/usr/bin/env python3
"""ARP single-host Mock MVP. Not a real-data permission boundary."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time

import yaml
from jsonschema import Draft202012Validator
import mock_env as mock

VERSION = 'arp/v0.1-mvp'
ID = {'type': 'string', 'pattern': r'^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$'}
TEXT = {'type': 'string', 'minLength': 1}
POS = {'type': 'integer', 'minimum': 1}
NONNEG = {'type': 'integer', 'minimum': 0}
HARNESSES = {'enum': ['claude_code', 'codex']}


def obj(**properties):
    return {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}


GLOBAL = obj(protocol={'const': VERSION}, campaign_id=ID, revision=POS,
             environment={'const': 'mock'}, mode={'const': 'mock'}, objective=TEXT,
             scope=obj(allow_child={'type': 'boolean'}, core_write={'const': False},
                       evaluation_write={'const': False}, allowed_partitions={'const': ['dev']}),
             budget=obj(experiments=POS, reviews=POS, elapsed_seconds=POS,
                        active_experiments={'const': 1}, val_trials={'const': 0},
                        sealed_reads={'const': 0}, gpu_hours={'const': 0}),
             execution=obj(primary=HARNESSES, critic=HARNESSES),
             accept_negative_result={'const': True})

RECORD = obj(schema={'const': 'arp.record/v1'}, record_id=ID, record_type=TEXT,
             campaign_id=ID, contract_id=TEXT, actor=TEXT, created_at={'type': 'number'},
             visibility={'const': 'research_open'}, parent_refs={'type': 'array', 'items': ID},
             payload={'type': 'object'})
GLOBAL_EXAMPLE = dict(protocol=VERSION, campaign_id='aal-mock', revision=1,
    environment='mock', mode='mock', objective='Test the research workflow, not market alpha',
    scope=dict(allow_child=True, core_write=False, evaluation_write=False, allowed_partitions=['dev']),
    budget=dict(experiments=6, reviews=2, elapsed_seconds=3600, active_experiments=1,
                val_trials=0, sealed_reads=0, gpu_hours=0),
    execution=dict(primary='claude_code', critic='codex'), accept_negative_result=True)
DOMAIN, DOMAIN_EXAMPLE = mock.domain_contract(obj, ID, POS, TEXT)



class Refusal(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


def check(schema, value):
    error = next(Draft202012Validator(schema).iter_errors(value), None)
    require(error is None, 'SCHEMA_INVALID: ' + (error.message if error else ''))


class StrictLoader(yaml.SafeLoader):
    pass


def mapping(loader, node):
    out = {}
    for k, v in node.value:
        key = loader.construct_object(k)
        require(isinstance(key, str) and key not in out, 'INVALID_OR_DUPLICATE_KEY')
        out[key] = loader.construct_object(v, deep=True)
    return out


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def configs(root):
    g = yaml.load((root / 'contracts/research.yaml').read_text(), Loader=StrictLoader)
    d = yaml.load((root / 'contracts/domain.research.yaml').read_text(), Loader=StrictLoader)
    check(GLOBAL, g); check(DOMAIN, d)
    require(g['campaign_id'] == d['campaign_id'] and g['revision'] == d['global_revision'], 'BINDING_MISMATCH')
    require(g['execution']['primary'] != g['execution']['critic'], 'CROSS_MODEL_REQUIRED')
    require(d['root']['id'].startswith('H-'), 'ROOT_ID_NAMESPACE')
    canonical([g, d])
    return {'global': g, 'domain': d, 'contract_id': g['campaign_id'] + '@' + str(g['revision'])}


def init(root, execute):
    if not execute:
        return {'global': GLOBAL_EXAMPLE, 'domain': DOMAIN_EXAMPLE, 'dry_run': True}
    path = root / 'contracts'
    path.mkdir(parents=True, exist_ok=True)
    for name, content in [('research.yaml', GLOBAL_EXAMPLE), ('domain.research.yaml', DOMAIN_EXAMPLE)]:
        target = path / name
        if not target.exists():
            with target.open('x') as f:
                yaml.safe_dump(content, f, sort_keys=False)
    return configs(root)


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(content); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)


class Ledger:
    def __init__(self, db, contract, now):
        self.db, self.contract, self.now = db, contract, now
        self.g, self.d = contract['global'], contract['domain']
        self.rows = [json.loads(r[0]) for r in db.execute('SELECT body FROM records ORDER BY seq')]
        self.by_id = {r['record_id']: r for r in self.rows}
        self.approval = self.by_id.get('approval')
        if self.approval:
            require(canonical(self.approval['payload']['contract']) == canonical(contract), 'APPROVED_CONTRACT_CHANGED')

    def records(self, kind):
        return [r for r in self.rows if r['record_type'] == kind]

    def emit(self, rid, kind, actor, payload, parents=()):
        record = dict(schema='arp.record/v1', record_id=rid, record_type=kind,
                      campaign_id=self.g['campaign_id'], contract_id=self.contract['contract_id'],
                      actor=actor, created_at=self.now, visibility='research_open',
                      parent_refs=list(parents), payload=payload)
        check(RECORD, record)
        require(all(p in self.by_id for p in parents), 'MISSING_PARENT')
        if rid in self.by_id:
            old = self.by_id[rid]
            require(canonical({**record, 'created_at': old['created_at'], 'actor': old['actor']}) == canonical(old), 'ID_CONFLICT')
            return old
        self.db.execute('INSERT INTO records(rid, body) VALUES (?, ?)', (rid, canonical(record)))
        self.rows.append(record); self.by_id[rid] = record
        return record

    def state(self):
        done = {r['payload']['experiment_id'] for r in self.records('evidence')}
        pending = [r['record_id'] for r in self.records('experiment') if r['record_id'] not in done]
        states = self.records('campaign_state')
        status = states[-1]['payload']['state'] if states else ('ACTIVE' if self.approval else 'DRAFT')
        return dict(status=status, mode='mock', pending=pending,
                    experiments_used=len(self.records('experiment')),
                    experiments_limit=min(self.g['budget']['experiments'], self.d['max_experiments']),
                    reviews_used=len(self.records('review_request')),
                    reviews_limit=min(self.g['budget']['reviews'], self.d['max_reviews']),
                    evidence_ids=[r['record_id'] for r in self.records('evidence')],
                    record_count=len(self.rows))

    def lease(self, role):
        leases = [r['payload'] for r in self.records('lease') if r['payload']['role'] == role]
        return leases[-1] if leases else None

    def holder(self, role, p):
        l = self.lease(role)
        require(l and l['session'] == p['session'] and l['generation'] == p['generation']
                and l['expires'] > self.now, 'LEASE_REQUIRED_OR_STALE')
        return self.g['execution']['primary' if role == 'researcher' else 'critic'] + ':' + l['session']

    def result(self, exp):
        return self.by_id.get('EV-' + exp)

    def outcome(self):
        return mock.outcome(self.records('evidence'), self.d['min_mean_delta'])

    def action(self, command, p):
        s = self.state()
        if command == 'approve':
            check(obj(), p)
            require(not self.approval or s['status'] == 'ACTIVE', 'ALREADY_STOPPED')
            a = self.emit('approval', 'approval', 'human-mock', {'contract': self.contract})
            self.emit(self.d['root']['id'], 'hypothesis', 'human-mock', self.d['root'], ('approval',))
            return a
        require(self.approval, 'NOT_APPROVED')
        if command in ('status', 'export'):
            check(obj(), p); return s
        if command == 'claim':
            check(obj(role={'enum': ['researcher', 'critic']}, session=ID, ttl=POS), p)
            require(s['status'] != 'CLOSED', 'CLOSED')
            require(p['ttl'] <= 3600, 'LEASE_TTL_LIMIT')
            prior = self.lease(p['role'])
            if prior and prior['expires'] > self.now:
                require(prior['session'] == p['session'], 'LEASE_BUSY')
                return prior
            gen = prior['generation'] + 1 if prior else 1
            data = dict(role=p['role'], session=p['session'], generation=gen, expires=self.now + p['ttl'])
            self.emit('lease-' + p['role'] + '-' + str(gen), 'lease', p['session'], data)
            return data
        if command in ('pause', 'resume'):
            check(obj(id=ID), p)
            require(p['id'].startswith('CTL-'), 'CONTROL_ID_NAMESPACE')
            require(s['status'] != 'CLOSED', 'CLOSED')
            return self.emit(p['id'], 'campaign_state', 'human-mock', {'state': 'PAUSED' if command == 'pause' else 'ACTIVE'})
        if command == 'reconcile':
            check(obj(), p)
            for eid in s['pending']:
                x = self.by_id[eid]['payload']
                self.emit('EV-' + eid, 'evidence', 'mock-env', mock.result(eid, x, self.d), (eid,))
            return self.state()
        if command == 'close':
            check(obj(id=ID), p)
            require(p['id'].startswith('CTL-'), 'CONTROL_ID_NAMESPACE')
            if p['id'] in self.by_id:
                require(self.by_id[p['id']]['record_type'] == 'campaign_state' and self.by_id[p['id']]['payload']['state'] == 'CLOSED', 'ID_CONFLICT')
                return self.by_id[p['id']]
            require(s['status'] != 'CLOSED' and not s['pending'], 'NOT_CLOSABLE')
            final = [r for r in self.records('review') if r['payload']['verdict'] == 'accept'
                     and self.by_id[r['payload']['request_id']]['payload']['purpose'] == 'final'
                     and self.by_id[r['payload']['request_id']]['payload']['evidence_ids'] == s['evidence_ids']]
            require(final, 'FINAL_REVIEW_REQUIRED')
            outcome = self.outcome()
            self.emit('final-decision', 'decision', 'human-mock', outcome, tuple(s['evidence_ids']) + (final[-1]['record_id'],))
            return self.emit(p['id'], 'campaign_state', 'human-mock', {'state': 'CLOSED', 'outcome': outcome}, ('final-decision',))
        require(s['status'] != 'CLOSED', 'CLOSED')
        lease_fields = dict(session=ID, generation=POS)
        if command == 'review':
            check(obj(id=ID, request_id=ID, verdict={'enum': ['challenge', 'accept', 'blocked']}, finding=TEXT, **lease_fields), p)
            require(p['id'].startswith('REV-'), 'REVIEW_ID_NAMESPACE')
            actor = self.holder('critic', p)
            req = self.by_id.get(p['request_id'])
            require(req and req['record_type'] == 'review_request' and req['actor'].split(':')[1] != p['session'], 'INVALID_REVIEW_REQUEST')
            data = {k: p[k] for k in ('request_id', 'verdict', 'finding')}
            require(not any(r['payload']['request_id'] == p['request_id'] and r['record_id'] != p['id'] for r in self.records('review')), 'REVIEW_ALREADY_COMMITTED')
            return self.emit(p['id'], 'review', actor, data, (p['request_id'],))
        actor = self.holder('researcher', p) if all(k in p for k in lease_fields) else None
        require(actor, 'RESEARCHER_LEASE_REQUIRED')
        if command == 'request-review':
            check(obj(id=ID, purpose={'enum': ['interim', 'final']}, question=TEXT, **lease_fields), p)
            require(p['id'].startswith('REQ-'), 'REQUEST_ID_NAMESPACE')
            data = dict(purpose=p['purpose'], question=p['question'], evidence_ids=s['evidence_ids'])
            if p['id'] not in self.by_id:
                require(s['evidence_ids'] and not s['pending'], 'NO_COMPLETE_EVIDENCE')
                require(s['reviews_used'] < s['reviews_limit'], 'REVIEW_BUDGET_EXHAUSTED')
                require(all(any(v['payload']['request_id'] == r['record_id'] for v in self.records('review')) for r in self.records('review_request')), 'REVIEW_PENDING')
            return self.emit(p['id'], 'review_request', actor, data, tuple(s['evidence_ids']))
        if command in ('hypothesis', 'submit') and p.get('id') not in self.by_id:
            require(s['status'] == 'ACTIVE', 'CAMPAIGN_NOT_ACTIVE')
            require(self.now < self.approval['created_at'] + self.g['budget']['elapsed_seconds'], 'DEADLINE_REACHED')
        if command == 'hypothesis':
            check(obj(id=ID, claim=TEXT, falsification=TEXT, evidence_id=ID, **lease_fields), p)
            require(p['id'].startswith('H-') and p['id'] != self.d['root']['id'], 'HYPOTHESIS_ID_NAMESPACE')
            require(self.g['scope']['allow_child'] and p['evidence_id'] in s['evidence_ids'], 'CHILD_NOT_AUTHORIZED')
            return self.emit(p['id'], 'hypothesis', actor, {k: p[k] for k in ('claim', 'falsification')}, (self.d['root']['id'], p['evidence_id']))
        if command == 'submit':
            check(obj(id=ID, hypothesis_id=ID, **mock.PROPOSAL_FIELDS, **lease_fields), p)
            require(p['id'].startswith('EXP-') and len(p['id']) <= 75, 'EXPERIMENT_ID_NAMESPACE')
            h = self.by_id.get(p['hypothesis_id'])
            require(h and h['record_type'] == 'hypothesis', 'UNKNOWN_HYPOTHESIS')
            data = {k: p[k] for k in ('hypothesis_id', *mock.PROPOSAL_FIELDS)}
            if p['id'] not in self.by_id:
                require(s['experiments_used'] < s['experiments_limit'], 'EXPLORATION_BUDGET_EXHAUSTED')
                require(not s['pending'], 'EXPERIMENT_IN_FLIGHT')
                require(not any(mock.experiment_key(r['payload']) == mock.experiment_key(p) for r in self.records('experiment')), 'DUPLICATE_EXPERIMENT')
            return self.emit(p['id'], 'experiment', actor, data, (p['hypothesis_id'],))
        if command == 'decision':
            check(obj(id=ID, rationale=TEXT, next_action=TEXT, **lease_fields), p)
            require(p['id'].startswith('DEC-'), 'DECISION_ID_NAMESPACE')
            require(s['evidence_ids'], 'NO_EVIDENCE')
            return self.emit(p['id'], 'decision', actor, {k: p[k] for k in ('rationale', 'next_action')}, tuple(s['evidence_ids']))
        raise Refusal('UNSUPPORTED_ACTION')


DDL = '''CREATE TABLE IF NOT EXISTS records(seq INTEGER PRIMARY KEY, rid TEXT NOT NULL UNIQUE, body TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON records BEGIN SELECT RAISE(ABORT,'append_only'); END;
CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON records BEGIN SELECT RAISE(ABORT,'append_only'); END;
CREATE TRIGGER IF NOT EXISTS no_replace BEFORE INSERT ON records WHEN EXISTS(SELECT 1 FROM records WHERE rid=NEW.rid) BEGIN SELECT RAISE(ABORT,'append_only'); END;'''


def run(root, command, p=None, execute=False, now=None):
    root = Path(root); p = {} if p is None else p
    now = time.time() if now is None else now
    if command == 'init': return init(root, execute)
    if command == 'schemas': return {'global': GLOBAL, 'domain': DOMAIN, 'record': RECORD}
    contract = configs(root)
    if command == 'validate': return contract
    path = root / 'ledger.sqlite'
    if command == 'approve' and not execute and not path.exists():
        check(obj(), p); return {'valid': True, 'dry_run': True}
    require(path.exists() or (command == 'approve' and execute), 'NOT_APPROVED')
    with contextlib.closing(sqlite3.connect(path, timeout=10, isolation_level=None)) as db:
        if command == 'approve' and execute: db.executescript(DDL)
        db.execute('BEGIN IMMEDIATE')
        try:
            ledger = Ledger(db, contract, now)
            out = ledger.action(command, p)
            db.execute('COMMIT' if execute else 'ROLLBACK')
        except BaseException:
            db.execute('ROLLBACK'); raise
        if execute:
            db.execute('BEGIN IMMEDIATE')
            try:
                current = Ledger(db, contract, now)
                for r in current.rows:
                    atomic_write(root / 'records' / (r['record_id'] + '.json'), canonical(r) + '\n')
                atomic_write(root / 'trace.jsonl', ''.join(canonical(r) + '\n' for r in current.rows))
                atomic_write(root / 'state.json', canonical(current.state()) + '\n')
                if current.approval:
                    atomic_write(root / 'approvals.json', canonical(current.approval) + '\n')
                    atomic_write(root / 'effective-contract.json', canonical(current.contract) + '\n')
                db.execute('COMMIT')
            except BaseException:
                db.execute('ROLLBACK'); raise
        return {'dry_run': not execute, 'result': out}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command', choices=['init','schemas','validate','approve','claim','submit','reconcile','hypothesis','decision','request-review','review','pause','resume','close','status','export'])
    ap.add_argument('--workspace', required=True, type=Path)
    ap.add_argument('--params', default='{}', help='JSON object')
    ap.add_argument('--execute', action='store_true', help='explicit mutation; default rollback')
    a = ap.parse_args()
    try:
        print(json.dumps(run(a.workspace, a.command, json.loads(a.params), a.execute), ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error, yaml.YAMLError) as e:
        print(json.dumps({'status': 'REFUSED', 'reason': str(e)}, ensure_ascii=False)); return 4
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
