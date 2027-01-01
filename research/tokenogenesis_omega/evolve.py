"""Compare policy inputs. A proposal can nominate research only. No deployment interface."""
from hashlib import sha256
from pathlib import Path
import json,sys
here=Path(__file__).resolve().parent

def digest(file):
    return sha256(file.read_bytes()).hexdigest() if file.is_file() else None

def observe(root):
    pinned=json.loads((here/'inputs.json').read_text())
    return [name for name,want in pinned.items() if digest(root/name)!=want]

def screen(frozen,observed):
    """Use only independent external facts. Never infer control from a key, string or model."""
    failures=[]
    if not frozen.get('snapshot') or frozen['snapshot']!=observed.get('snapshot'):
        failures.append('input changed')
    for key in ('candidate','comparator','criteria','holdout','authority_scope','rights'):
        if not frozen.get(key) or frozen.get(key)!=observed.get(key):
            failures.append('review '+key)
    labels=('proposer','beneficiary','evaluator','reproducer')
    groups=[observed.get(x) for x in labels]
    if not all(isinstance(k,str) and k.strip() for k in groups) or len(set(groups[2:]))!=2 or set(groups[2:])&set(groups[:2]):
        failures.append('conflict or missing control')
    for key in ('external_control_evidence','prefunded','independent_replay','disclosed_failures','prior_rights','equal_constraints'):
        if observed.get(key) is not True:failures.append('unverified '+key)
    return dict(research='HOLD' if failures else 'ELIGIBLE_FOR_COMPARISON',exceptions=failures,
                amount_authorized=0,activation=False,changes_formal_cases=False)

def controls():
    keys=('candidate','comparator','criteria','holdout','authority_scope','rights','snapshot')
    fake={k:'fixture-'+k for k in keys}
    obs=dict(fake,proposer='one',beneficiary='one',evaluator='two',reproducer='three',
             external_control_evidence=True,prefunded=True,independent_replay=True,
             disclosed_failures=True,prior_rights=True,equal_constraints=True)
    assert screen(fake,obs)['research']=='ELIGIBLE_FOR_COMPARISON'
    variants=[dict(obs,**{k:None}) for k in obs]
    variants.extend([dict(obs,evaluator='one'),dict(obs,reproducer='two'),dict(obs,beneficiary='three')])
    for x in variants:
        r=screen(fake,x)
        assert r['research']=='HOLD' and not r['activation'] and r['amount_authorized']==0
    return len(variants)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    diff=observe(Path(sys.argv[1]))
    print(json.dumps(dict(changed=diff,action='REBASE_RESEARCH' if diff else 'RECHECK_EVIDENCE',
        synthetic_refusals=controls(),activation=False,committed=0,operational='HOLD'),indent=2))
