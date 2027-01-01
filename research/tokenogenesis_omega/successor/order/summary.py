"""Compute descriptive measures, no network, no interpretation of TEST as currency."""
from pathlib import Path
import sys,json,statistics
from fractions import Fraction

def run(root):
    read=lambda name:json.loads((root/(name+'.json')).read_bytes())
    obs,check,game,pair=map(read,['observed','replayed','game','paired'])
    assert obs['chain']==game['chain']==check['chain'] and obs['tip']==check['tip']
    ms=[x for z in obs['rows'] for x in z['measure']]
    assert len(ms)==12 and check['transfers']==36
    serial=sum(z['seal_bytes'] for z in ms)
    fourth=game['confirmation_game']
    assert pair['welfare']==game['confirmation']['paired']['welfare']
    assert fourth['profit_fourth_1']==0 and fourth['profit_fourth_2']>0
    assert pair['positive_1']==0 and sum(pair[k] for k in ('equal','better','worse'))==1152
    costs={}
    for k,n in [('one_transfer',1),('four_transfers',4),('ten_transfers',10)]:
        z=check['by_size'][str(n)]
        costs[k]=dict(average_wire=round(z['bytes']/z['count'],3),fee_to_principal=str(Fraction(z['fee'],z['count']*n)),
                      early=z['first'],count=z['count'])
    schedule={}
    for arm in ('fifo','native','rotate'):
        counts=[sum(i in row['choices'][arm] for row in obs['rows']) for i in range(6)]
        schedule[arm]=dict(first=counts,range=max(counts)-min(counts),small=sum(counts[:2]))
    ms_stats={}
    for k,se in [('local_certificate', [x['certify_us'] for x in ms]),
                 ('first_after_admission',[x['from_admission_us'] for x in ms[::2]]),
                 ('last_after_admission',[x['from_admission_us'] for x in ms[1::2]])]:
        ms_stats[k]=[round(f(se)/1000,3) for f in (min,statistics.median,max)]
    modeled={}
    for rate in (18,20,22):
        # Assumed nominal cost per million canonical seal bytes, no fixed overhead.
        nominal=[r['seal_bytes']*rate for r in ms]
        modeled[rate]=dict(cost_millionths=sum(nominal),uncovered_blocks=sum(n>9_000_000 for n in nominal),
                            exact_cover_integer_fee=max((n+2_999_999)//3_000_000 for n in nominal))
    return dict(by_size=costs,access=schedule,latency_ms_min_median_max=ms_stats,seal_bytes=serial,
                maximum_nominal_rate_per_million_bytes_all_blocks=round(9_000_000/max(r['seal_bytes'] for r in ms),6),
                arbitrary_cost_sensitivity=modeled)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
