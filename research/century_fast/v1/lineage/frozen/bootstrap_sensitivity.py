"""Matched FAST TAKEOFF V2 bootstrap sensitivity. Hypothetical only; no financial representation."""
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import csv,json,sys
import chronos_fast_transition as m
SEEDS=(100_000,1_000_000,10_000_000,30_000_000,100_000_000,300_000_000,1_000_000_000,3_000_000_000,10_000_000_000)
CAPACITY=((1,2),(10,20),(100,200),(1_000,2_000))
GATES=((1,10000),(6,10000),(1,5000),(6,5000))
def main():
    allrows=[]
    for seed in SEEDS:
        for cells,reach in CAPACITY:
            for delay,physical in GATES:
                case=replace(m.CASES[0],name=f'bootstrap-{seed}-{cells}-{delay}-{physical}',months=72,assumed_open_cash=seed*m.USD,initial_cells=cells,initial_reach=reach,qualification_hold_months=delay,physical_scale_bps=physical)
                x=m.simulate(case);r=x['rows']; end=r[35]; y=r[59]
                x2=m.simulate(case);assert x['tip']==x2['tip']
                assert all(sum(a['modeled_sov_atom_balances'].values())==10**18 and a['cash_close']>=0 for a in r)
                assert all(a['agi_era_cumulative_net_cents']==end['agi_era_cumulative_net_cents'] for a in r[36:])
                first=next((a['month']for a in r if a['delta']['recorded']>0 and a['delta']['qualified_net_cents']>0),None)
                allrows.append(dict(seed_usd=seed,initial_cells=cells,initial_reach=reach,hold_months=delay,physical_bps=physical,first_positive_month=first,agi_pct_dec2029=end['agi_era_reference_percent'],asi_trailing_pct_dec2031=y['asi_imf_trailing_12_percent'],agi_net_cents=end['agi_era_cumulative_net_cents'],asi_net_cents=y['asi_trailing_12_net_cents'],cash_close_cents=r[-1]['cash_close'],end_cells=r[-1]['capacity_cells_close'],tip=x['tip']))
    core=next(r for r in allrows if r['seed_usd']==1_000_000_000 and r['initial_cells']==100 and r['hold_months']==1 and r['physical_bps']==10000)
    assert Decimal(core['agi_pct_dec2029'])==Decimal('40.96424145071471') or Decimal('40.9642')<Decimal(core['agi_pct_dec2029'])<Decimal('40.9643')
    mainrows=[r for r in allrows if r['initial_cells']==100 and r['hold_months']==1 and r['physical_bps']==10000]
    hurdles=[]
    for target in ('0.01','1','10','40'):
        qualifying=[a for a in mainrows if Decimal(a['agi_pct_dec2029'])>=Decimal(target)]
        hurdles.append(dict(target_agi_pct=target,minimum_tested_seed_usd=min((a['seed_usd'] for a in qualifying),default=None)))
    out={'scope':'hypothetical matched grid using exact V2 phase assumptions, not finance, price, actual seed or forecast; initial equivalent cells/reach separately assumed; not optimizer/global minimum','original_source_sha256':sha256(Path(m.__file__).read_bytes()).hexdigest(),'scenarios':len(allrows),'modeled_months':len(allrows)*72,'fixed_case_hurdles':hurdles,'core':core,'matched_rows':mainrows,'complete_rows':allrows}
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
