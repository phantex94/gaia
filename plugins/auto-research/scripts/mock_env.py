"""Synthetic AAL fixture, not an Endless adapter or real performance evidence."""
FIXTURE = {('full', 42): .0600, ('carve_b3', 42): .0612,
           ('full', 17): .0601, ('carve_b3', 17): .0597}
PROPOSAL_FIELDS = dict(architecture={'enum': ['full', 'carve_b3']}, seed={'enum': [42, 17]})

def domain_contract(obj, ID, POS, TEXT):
    DOMAIN = obj(protocol={'const': 'mock/endless-aal/v1'}, campaign_id=ID,
                 global_revision=POS, root=obj(id=ID, claim=TEXT, falsification=TEXT),
                 fixture={'const': 'paired-ic-v1'}, partition={'const': 'dev'},
                 max_experiments=POS, max_reviews=POS,
                 min_mean_delta={'type': 'number', 'minimum': 0})
    DOMAIN_EXAMPLE = dict(protocol='mock/endless-aal/v1', campaign_id='aal-mock', global_revision=1,
        root=dict(id='H-001', claim='Carving B3 improves paired IC', falsification='Gain does not replicate'),
        fixture='paired-ic-v1', partition='dev', max_experiments=4, max_reviews=2, min_mean_delta=.0006)
    return DOMAIN, DOMAIN_EXAMPLE

def experiment_key(payload):
    return payload['architecture'], payload['seed']

def result(eid, proposal, contract):
    return dict(experiment_id=eid, architecture=proposal['architecture'],
                seed=proposal['seed'], ic=FIXTURE[experiment_key(proposal)],
                native_ref='mock-' + eid, partition='dev', fixture=contract['fixture'])

def outcome(evidence, threshold):
    deltas = []
    scores = {(r['payload']['architecture'], r['payload']['seed']): r['payload']['ic']
              for r in evidence}
    for seed in (42, 17):
        if ('full', seed) in scores and ('carve_b3', seed) in scores:
            deltas.append(round(scores['carve_b3', seed] - scores['full', seed], 10))
    mean = round(sum(deltas) / len(deltas), 10) if deltas else None
    passed = len(deltas) == 2 and all(v > 0 for v in deltas) and mean >= threshold
    return dict(paired_deltas=deltas, mean_delta=mean, decision='FREEZE_MOCK' if passed else 'KEEP_BASELINE',
                hypothesis_status='SUPPORTED' if passed else 'INCONCLUSIVE', mock_only=True)
