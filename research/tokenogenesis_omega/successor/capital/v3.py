"""Recreate the fresh observations with the exact pinned source in the supplied directory."""
import json,sys,hashlib,importlib.util
from pathlib import Path
from dataclasses import replace
from market import episodes,seed

def run(folder):
    path=Path(folder)/'chronos_policy_lab.py'
    engine='1efb45ab210e01188b9d9d9efad2d7df656e902f6ba2d9fe3d7819994763b49c'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==engine
    spec=importlib.util.spec_from_file_location('engine',path)
    model=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    policies=[('fixed',b,0) for b in (0,2500,5000,6500,7500,9000,10000)]
    policies.extend(('capacity-aware',b,r) for b in (5000,6500,7500,9000,10000) for r in (1,2,3,6))
    rows=[]
    s=seed()
    for parameters in episodes(s):
        outcomes=[]
        for policy,rate,runway in policies:
            c=replace(model.CASES[0],policy=policy,reinvest_bps=rate,runway_months=runway,**parameters)
            result=model.simulate(c)
            assert result['modeled_sov_supply_atoms']==10**18
            assert min(r['cash_close'] for r in result['rows'])>=0
            last=result['rows'][-1]
            flow=last['cumulative']
            net=flow['qualified_net_cents']
            build=flow['reinvestment_cents']
            # A nonnegative cash balance is insufficient if inherited overhead goes unpaid.
            short=sum(max(0,x.open_cost-r['delta']['full_operating_cost_cents']) for r in result['rows']
                      for x in model.PHASES if r['phase']==x.name)
            outcomes.append([net,build,net-build,short,result['tip']])
        rows.append(dict(inputs=parameters,outcomes=outcomes))
    return dict(seed=s,source_sha256=engine,policies=policies,fields=['net','build','after','unpaid_overhead','tip'],rows=rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError("enable assertions")
    print(json.dumps(run(sys.argv[1]),separators=(',',':')))
