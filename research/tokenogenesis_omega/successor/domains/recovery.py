"""Additional C05 test: jointly lose the shared witness and an existing service dependency."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from qualification.tokenogenesis import assurance as a
import json

def run():
    pin='3beda1f6f39f35a187db409bb33bc709a4f49c38c500c2ad1a93f2fa46555155'
    assert sha256(Path(a.__file__).read_bytes()).hexdigest()==pin
    case=a.calibration()
    results=[]
    # Keep all original weight on north and operator-A absence, but now
    # require dedicated verification whenever either co-fails with the witness.
    for coupling in ('original','north','controller','both','three_exits'):
        paths=list(case.paths)
        if coupling in ('north','both'):paths[1]=replace(paths[1],witness_available=False)
        if coupling in ('controller','both'):paths[2]=replace(paths[2],witness_available=False)
        if coupling=='three_exits':
            paths[3]=replace(paths[3],controllers_lost=frozenset({'operator-a','operator-b','operator-c'}))
        for budget in (82,83,85,87,90,105):
            q=replace(case,paths=tuple(paths),funding=budget)
            p=a.construct(q)['selection']
            brute=a.conventional(q)
            if p is None:
                assert brute is None
                results.append([coupling,budget,None]);continue
            assert a.score(p)[:3]==a.score(brute)[:3] and p['maximum_liability']<=budget
            offers={o.name:o for o in case.offers}
            portable=p['family']==a.FAMILIES[1]
            base=sum(offers[k].reserve for k in p['reservation'])+portable*case.witness_fee
            totals=[]
            for path in paths:
                used=p['paths'][path.name]
                team=[offers[k] for k in used['operators']]
                assert len({o.controller for o in team})==len({o.domain for o in team})==path.jobs
                assert all(o.controller not in path.controllers_lost and o.domain not in path.domains_lost for o in team)
                reuse=portable and path.witness_available
                assert used['uses_portable_witness']==reuse
                totals.append(base+sum(o.call+(o.portable_audit if reuse else o.local_audit) for o in team))
            cost=sum(Fraction(k*m.weight,10000) for m,k in zip(paths,totals))
            assert cost==Fraction(p['expected_cost']) and max(totals)==p['maximum_liability']
            results.append([coupling,budget,p['family'],str(cost),max(totals),totals])
    return dict(sha256=pin,columns='coupling budget selected expected peak path_costs'.split(),cases=results)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(),indent=1))
