"""Private evidence completeness check. Never emits credentials or authorizes a run."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

STAGES=('setup','execution','retention','transfer','independent_replay')
ITEMS=('runner_class','compute','storage','egress','metered_network','electricity')
REGISTER=Path(__file__).resolve().with_name('initial.json')


def unique(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError('duplicate field')
    return dict(pairs)


def review(record, start, through):
    """Check hash references and bounded quantities. Human source review remains mandatory."""
    missing=[]
    def need(ok, field):
        if not ok:
            missing.append(field)
    def digest(x):
        return type(x) is str and re.fullmatch('[a-f0-9]{64}',x) and len(set(x))>1
    def nat(x):
        return type(x) is int and x>=0
    need(record.get('matrix')==sha256(REGISTER.read_bytes()).hexdigest(),'matrix')
    need(nat(start) and nat(through) and 0<start<through,'reservation')
    for field in ('authority','exclusive_completion','hardware','matching_limits','fallback_disabled',
                  'independent_acceptance','sovereign_review','ethereum_review','equivalence_review'):
        need(digest(record.get(field)),field)
    stages=record.get('stages',{})
    for name in STAGES:
        stage=stages.get(name,{})
        need(nat(stage.get('begin')) and stage['begin']<=start and nat(stage.get('end'))
             and stage['end']>=through,name+'.validity')
        need(stage.get('automatic_paid_fallback') is False and stage.get('credit_draw') is False
             and stage.get('new_commitment') is False,name+'.terms')
        need(nat(stage.get('incremental_cents')) and stage['incremental_cents']==0,name+'.cash')
        for item in ITEMS:
            row=stage.get(item,{})
            mode=row.get('mode')
            ok=mode in ('documented_nonbillable','hard_stop','documented_inapplicable')
            ok=ok and digest(row.get('source_sha256'))
            if mode=='hard_stop':
                ok=ok and all(nat(row.get(x)) for x in ('needed','reserved','remaining'))
                ok=ok and 0<row['needed']<=row['reserved']<=row['remaining']
                ok=ok and digest(row.get('enforcement_sha256')) and bool(row.get('unit'))
            need(ok,name+'.'+item)
    return dict(dispatch=False, state='ZERO-COST HOLD', missing=missing,
                completeness_only=True, evidence_authenticated=False)


if __name__=='__main__':
    try:
        if len(sys.argv)!=4:
            raise ValueError('private record, start UTC seconds and through UTC seconds required')
        record=json.loads(Path(sys.argv[1]).read_bytes(),object_pairs_hook=unique)
        result=review(record,int(sys.argv[2]),int(sys.argv[3]))
    except (OSError,ValueError,TypeError,AttributeError,KeyError):
        result=dict(dispatch=False,state='ZERO-COST HOLD',missing=['invalid private evidence record'])
    print(json.dumps(result,indent=2))
    sys.exit(3)
