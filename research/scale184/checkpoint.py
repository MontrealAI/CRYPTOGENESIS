"""Plan one matched 25-identity probe at a time. No dispatch or authority."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from campaign import ARMS, BLOCK, KINDS, budget_check, ladder, next_load, pair_plan, require, spec


def checkpoint(ledger, kind='payment', pair=0):
    """Audit the serial prefix of already adjudicated paired probes.

    This calculation cannot authenticate independent replay or determine causality.
    It has no access to a launcher. Return only the next proposal, never a job.
    """
    require(type(ledger) is list and kind in KINDS,'paired ledger')
    observed={a:{} for a in ARMS}
    repeated=set()
    pins=set()
    last_end=-1
    def status(state, **extra):
        return dict(state=state,dispatch=False,score_eligible=False,advance_64=False,
                    n=25,kind=kind,pair=pair,**extra)

    for index in range(len(ledger)+1):
        searches={}
        for a in ARMS:
            history=[]
            while True:
                result=next_load(kind,history)
                target=result['next']
                if target is None or target not in observed[a]:
                    break
                history.append((target,observed[a][target]))
            searches[a]=result
        if any(x['state']=='NO PASS' for x in searches.values()):
            require(index==len(ledger),'continued after no pass')
            return status('NO PASS',searches=searches)
        pending={v['next'] for v in searches.values()}-{None}
        confirm=not pending
        if confirm:
            pending={v[k] for v in searches.values() for k in ('low','high')}-repeated
            if not pending:
                require(index==len(ledger),'extra observations')
                return status('ENDPOINTS REPEATED',bounds_per_second={
                    a:[limits['low']/BLOCK, limits['high']/BLOCK] for a,limits in searches.items()},
                    independent_reproduction_required=True)
        count=min(pending)
        s=spec(25,kind,count,pair)
        if confirm:
            s['confirmation']=True
        if budget_check(s)['fixture_hold']:
            require(index==len(ledger),'fixture limit crossed')
            return status('HARNESS HOLD',unconfirmed=searches)
        plan=pair_plan(s)
        if index==len(ledger):
            return status('REPEAT' if confirm else 'SEARCH',proposed=plan)
        # Never consume a later pair before its predecessor. Both arms share the
        # offered stream even when one probe is only a control for the other.
        batch=ledger[index]
        require(type(batch) is list and len(batch)==2,'two serial arms')
        for expected,record in zip(plan,batch,strict=True):
            require(ladder.encode(record['cell'])==ladder.encode(expected),'wrong schedule or order')
            start,end=record['start_ns'],record['end_ns']
            require(type(start) is int and type(end) is int and last_end<start<end,'overlap or bad clock')
            last_end=end
            for field in ('genesis_sha256','receipt_sha256'):
                p=record[field]
                require(type(p) is str and len(p)==64 and set(p)<=set('0123456789abcdef')
                        and p not in pins,'missing or reused commitment')
                pins.add(p)
            a=expected['arm']
            verdict=record['classification']
            if verdict not in ('PASS','OVERLOAD'):
                require(index==len(ledger)-1,'continued after hold')
                return status('HOLD',reason='unresolved or censored arm')
            if confirm:
                if observed[a][count]!=verdict:
                    require(index==len(ledger)-1,'continued after discordance')
                    return status('INCONCLUSIVE',reason='endpoint reversal')
            else:
                observed[a][count]=verdict
                passes=[k for k,v in observed[a].items() if v=='PASS']
                misses=[k for k,v in observed[a].items() if v=='OVERLOAD']
                if passes and misses and max(passes)>=min(misses):
                    require(index==len(ledger)-1,'continued after nonmonotone observation')
                    return status('INCONCLUSIVE',reason='nonmonotone control')
        if confirm:
            repeated.add(count)


if __name__=='__main__':
    require(len(sys.argv) in (1,2),'optional path to reviewed payment pair-0 prefix')
    if len(sys.argv)==2:
        def unique(pairs):
            require(len(dict(pairs))==len(pairs),'duplicate field')
            return dict(pairs)
        ledger=json.loads(Path(sys.argv[1]).read_bytes(),object_pairs_hook=unique)
    else:
        ledger=[]
    print(json.dumps(checkpoint(ledger),indent=2,sort_keys=True))
