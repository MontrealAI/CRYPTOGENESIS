"""Matched outcome and resource arithmetic on independently replayed arms."""
from math import ceil
from contract import NS,check

FAULTS=('loss','fault')


def quantiles(ns):
    if not ns:
        return None
    seq=sorted(ns)
    return {f'p{q}_ns':seq[ceil(len(seq)*q/100)-1] for q in (50,95,99)}


def report(cell,rows,metrics,phases,peak,result):
    width=cell['interval_s']
    cutoff=width*NS
    limit=(width+300)*NS
    method=cell['method']
    complete=[r for r in rows if r['final_ns']<=limit]
    check(len(complete)==metrics['finalized'],'different observed cohort')
    n=len(complete)
    inside=sum(r['final_ns']<=cutoff for r in complete)
    times={'due_to_final':quantiles([r['final_ns']-r['due_ns'] for r in complete])}
    if method in ('eth','one','five',*FAULTS):
        for r in rows:
            a,b,c,d,e=r['due_ns'],r['sent_ns'],r['included_ns'],r.get('verified_ns',r['final_ns']),r['final_ns']
            check(all(type(x) is int for x in (a,b,c,d,e)) and 0<=a<=b<=c<=d<=e,
                  'misordered inclusion or finality')
        for name,start,stop in [('due_to_inclusion','due_ns','included_ns'),
                               ('inclusion_to_final','included_ns','final_ns')]:
            times[name]=quantiles([r[stop]-r[start] for r in complete])
    if method=='status':
        times['collector']=result['collector']['latency']
    def usage(fields):
        data={k:sum(phases[p][k] for p in fields) for k in ('cpu_us','tx','disk_reads','writes')}
        data['volume_growth']=sum(phases[p]['volume_growth'] for p in fields)
        return data
    def divide(data):
        return {k:v/n if n else None for k,v in data.items()}
    running=usage(('service','drain'))
    running['split_ipc']=result.get('local_ipc')
    per=divide({k:v for k,v in running.items() if v is not None})
    total=usage(tuple(phases))
    return dict(verified_by_cutoff=inside,finalized_per_s=inside/width,
                backlog_cutoff=cell['offered']-inside,backlog_drain=cell['offered']-n,
                cutoff_s=width,finalized_by_end=n,latency=times,service_and_drain=running,
                per_finalized=per,producer_total=total,producer_per_finalized=divide(total),
                peak_bytes=peak,peak_bytes_per_finalized=peak/n if n else None,
                paid_throughput_credit=cell['kind'] in ('payment','job') and method!='status')


def comparison(records):
    """Only paired, non-smoke observations. No assertion of equivalent finality."""
    groups=[]
    for i in range(0,len(records)-1,2):
        a,b=records[i:i+2]
        if a['cell']['method'] in FAULTS or not a['cell']['repeat']:
            continue
        by={r['cell']['method']:r for r in (a,b)}
        key=('one','eth') if 'one' in by else ('five','native')
        x,y=(by[k] for k in key)
        check(x['host']==y['host'] and x['cell']['schedule']==y['cell']['schedule'] and
              x['cell']['repeat']==y['cell']['repeat'] and x['cell']['kind']==y['cell']['kind'],
              'unmatched outcomes')
        def summary(row):
            r=row['outcomes']
            return dict(cutoff_per_s=r['finalized_per_s'],p99_ns=r['latency']['due_to_final']['p99_ns'],
                        peak_bytes=r['peak_bytes'],backlog_cutoff=r['backlog_cutoff'],
                        backlog_drain=r['backlog_drain'],total_cpu_us=r['producer_per_finalized']['cpu_us'],
                        **r['per_finalized'])
        first,second=summary(x),summary(y)
        groups.append(dict(methods=list(key),first_run=a['cell']['method'],repeat=a['cell']['repeat'],
                           kind=a['cell']['kind'],observations=[first,second],
                           first_minus_second={k:first[k]-second[k] for k in first.keys()&second.keys()}))
    return groups


def decision(records):
    # Conservative paired decision. Never trade more drain time for more completions.
    if len(records)!=4:
        return dict(gate='HOLD',width=1,reason='incomplete physical comparison')
    check([r['collector']['width'] for r in records]==[1,8,8,1],'collector order')
    if not all(r['metrics']['gate']=='PASS' for r in records):
        return dict(gate='HOLD',width=1,reason='incomplete history, missed deadline or overrun')
    def improves(a,b):
        x,y=a['outcomes'],b['outcomes']
        def submit(r):
            return r['collector']['latency']['scheduled_to_submit']['p99_ns']
        return (submit(b)<submit(a) and y['latency']['due_to_final']['p99_ns']<x['latency']['due_to_final']['p99_ns']
                and y['backlog_cutoff']<=x['backlog_cutoff']
                and b['phases']['drain']['ns']<=a['phases']['drain']['ns']
                and all(y['per_finalized'][k]<=x['per_finalized'][k] for k in ('cpu_us','disk_reads','writes','tx'))
                and b['peak_including_recovery']<=a['peak_including_recovery'])
    wins=[improves(records[i],records[j]) for i,j in ((0,1),(3,2))]
    return dict(gate='verified diagnostic only',width=8 if all(wins) else 1,improved_in_both_orders=all(wins))
