"""Post-protocol arithmetic. No summary, boolean or synthetic trace confers a verdict."""
from fractions import Fraction
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clocks import summarize
from campaign import (ARMS, BLOCK, NS, KINDS, check_spec, ladder, next_load, offers,
                      pair_plan, require)


def percentiles(seq):
    values = sorted(seq)
    return {str(p):values[(len(values)*p+99)//100-1] for p in (50,95,99)}


def measure(cell, rows):
    """Call on reconstructed U4 rows only. Use half-open intervals throughout."""
    s = cell['repeat']
    check_spec(s)
    require(any(ladder.encode(cell)==ladder.encode(x) for x in pair_plan(s)), 'unregistered cell')
    start = (s['phase']+BLOCK)*NS
    end = start+s['blocks']*BLOCK*NS
    seen = set()
    times, latency, service = [], {}, {}
    for exp, r in zip(offers(s), rows, strict=True):
        require(ladder.encode({k:r[k] for k in exp})==ladder.encode(exp),'wrong offer')
        kind = {'paid':'job','refund':'refund','local':'payment','hot':'payment'}[exp['kind']]
        actions = {'job':5,'refund':2,'payment':1}[kind]
        require(len(r['txs'])==len(r['heights'])==actions,'partial effect')
        for tx, height in zip(r['txs'], r['heights'], strict=True):
            require(type(tx) is str and tx and tx.lower() not in seen and
                    type(height) is int and height>0, 'duplicate or missing effect')
            seen.add(tx.lower())
        due, sent, final = r['due_ns'], r['sent_ns'], r['final_ns']
        inc = r.get('included_ns')
        require(all(type(x) is int for x in (due,sent,inc,final)) and
                due <= sent <= inc <= final and final > sent and final <= end+300*NS,
                'bad clock or drain beyond limit')
        times.append((due,sent,inc,final,kind))
        if due>=start:
            latency.setdefault(kind,[]).append(final-due)
            service.setdefault(kind,[]).append(sent-due)
    require(all(len(v)>=100 for v in latency.values()), 'insufficient cohort')
    cuts = range(start,end+1,BLOCK*NS)
    queue = []
    for t in cuts:
        # Unsent, sent but not fully included, included but not finalized.
        queue.append([sum(row[j]<t<=row[j+1] for row in times) for j in range(3)])
    q = [sum(x) for x in queue]
    n = s['count']*s['blocks']
    done = sum(start<=t[3]<end for t in times)
    require(done == n+q[0]-q[-1], 'queue identity')
    reasons = []
    if q[-1]>q[0] or sum(q[-3:])>sum(q[:3]):
        reasons.append('backlog')
    if any(sum(start<=x[3]<end and x[4]==k for x in times)*100 < 99*len(v)
           for k,v in latency.items()):
        reasons.append('per-class goodput')
    if done*100 < 99*n:
        reasons.append('steady goodput')
    if any(final-due > ladder.DEADLINES[k]*NS for due,_,_,final,k in times):
        reasons.append('deadline')
    steady_by_kind={k:sum(start<=r[3]<end and r[4]==k for r in times) for k in latency}
    clocks=summarize((kind,due,sent,inc,final) for due,sent,inc,final,kind in times if due>=start)
    basis=('last_execution_receipt_to_verified_checkpoint' if cell['arm']=='ethereum'
           else 'last_assembled_seal_to_verified_application')
    return dict(clocks=clocks,clock_basis=basis,scoring=False, steady_by_kind=steady_by_kind, finalized=len(rows), steady_finalized=done, measured_offers=n,
                steady_per_s=done/(s['blocks']*BLOCK), backlog_windows=q, queues=queue,
                after_cut=sum(final>=end for _,_,_,final,_ in times), backlog_drain=0,
                cohort={k:len(v) for k,v in latency.items()},
                p_ns={k:percentiles(v) for k,v in latency.items()},
                submit_delay_ns={k:percentiles(v) for k,v in service.items()},
                late=sum(f-d>ladder.DEADLINES[k]*NS for d,_,_,f,k in times),
                screen='MISS' if reasons else 'CLEAR', reasons=reasons)


def sample_window(samples, begin, end, settled):
    """Inner meter window. Expose edge error instead of interpolating counters."""
    points = [r for r in samples if begin <= r['ns'] < end]
    require(len(points)>=2 and all(0<b['ns']-a['ns']<=2*NS for a,b in zip(points,points[1:])),
            'missing steady meter')
    a,b=points[0],points[-1]
    require(max(a['ns']-begin,end-b['ns'])<=2*NS, 'meter alignment')
    n=sum(a['ns']<=stamp<b['ns'] for stamp in settled)
    require(all(b[k]>=a[k]>=0 for k in ('cpu_us','tx','writes')),'meter regression')
    return dict(lead_ns=a['ns']-begin,tail_ns=end-b['ns'],observed_ns=b['ns']-a['ns'],
                completed=n,cpu_s_per_completed=(b['cpu_us']-a['cpu_us'])/1e6/n if n else None,
                tx_B=b['tx']-a['tx'],writes_B=b['writes']-a['writes'],
                growth_B=a['free']-b['free'],sampled_peak_B=max(r['memory_current'] for r in points))


def phase_costs(phases, count):
    require(type(count) is int and count>0,'denominator')
    return {p:dict(cpu_s_per_completed=v['cpu_us']/1e6/count,
                   network_tx_B=v['tx'], disk_write_B=v['writes'],
                   disk_growth_B=v['volume_growth'], peak_sample_B=v['sampled_memory_max'],
                   wall_s=v['ns']/1e9) for p,v in phases.items()}


def model(per_second, hourly):
    """Low/base/high total CAD per hour by category. No cash-spend input."""
    require(set(hourly)=={'hardware','labor','power','storage','network'},'full operating cost')
    require(type(per_second) in (float,int) and 0<per_second<float('inf'), 'rate')
    for x in hourly.values():
        require(len(x)==3 and all(type(v) in (float,int) for v in x) and
                0<=x[0]<=x[1]<=x[2]<float('inf'), 'sensitivity')
    totals=[sum(v[i] for v in hourly.values()) for i in range(3)]
    require(0<totals[0]<=totals[2]<float('inf'),'positive cost required')
    return [3600*per_second/t for t in totals]


def interval(kind, pairs):
    """Conservative interval for median S/E capacity ratio. Never authorize a call."""
    require(kind in KINDS and len(pairs)==8,'eight fresh independent pairs')
    low, high = [], []
    for pair in pairs:
        require(set(pair)==set(ARMS),'missing arm')
        a,b = [next_load(kind,pair[k]) for k in ARMS]
        require(a['state']==b['state']=='BRACKET','unbounded or censored')
        low.append(Fraction(a['low'],b['high']))
        high.append(Fraction(a['high'],b['low']))
    left, right = min(low),max(high)
    zone = ('WIN' if left>Fraction(11,10) else 'LOSS' if right<Fraction(9,10)
            else 'TIE' if Fraction(9,10)<=left<=right<=Fraction(11,10) else 'INCONCLUSIVE')
    return dict(arithmetic_only=zone, low=str(left), high=str(right),
                score_eligible=False, verdict='HOLD')


def archive(directory, digest, wheel):
    """Signer-free, external index pin. Only use a clean, staged tree and trusted wheel."""
    base = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(base/'ubuntu184/u4'))
    import runner
    require(hasattr(runner,'SCALE184_DIAGNOSTIC'),'apply the pinned adapter in a disposable copy')
    runner.assets(wheel,None)
    result=runner.replay(directory,digest)
    require(result['score_eligible'] is False,'unexpected verdict')
    return {k:result[k] for k in ('cell','active','metrics','duties','peak_bytes','phases','evidence')}


if __name__=='__main__':
    import json
    require(len(sys.argv)==4,'scale_verify.py ABSOLUTE_KEYLESS_DIRECTORY INDEX_SHA256 ABSOLUTE_WHEEL')
    print(json.dumps(archive(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True))
