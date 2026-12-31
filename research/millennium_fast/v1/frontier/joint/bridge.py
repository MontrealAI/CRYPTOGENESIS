"""Separate Python checks. Run with CENTURY living kit, Millennium v1 data and frame roots.
Usage: python3 -IB bridge.py SOURCE V1_DATA FRAME_ROOT [--legacy CONSTRAINED] [--out FILE]
No network, wallet, native operations or untrusted source execution.
"""
import argparse, csv, gzip, hashlib, io, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROUTES={'fast-v1':'fast','fast-screen':'fast','fast-measured':'monthly','fast-failure':'persistent'}
FAMILY={'fast-v1':'F0','fast-screen':'F1','fast-measured':'F2','fast-slight':'H1',
        'fast-overlap':'H2','fast-power':'H3','fast-failure':'H4','fast-lab':'Lab'}
ATOMS='frontier security ecosystem treasury founder buyer seller fees duty'.split()
DIFF='event opportunity rival price cost budget willing accepted onchain securityUSD verified capex net alphaNet cash buyers q n'.split()
DATES=[f'{2027+t//12}-{t%12+1:02d}' for t in range(12000)]
def must(ok,why):
    if not ok: raise ValueError(why)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def unpack(p):
    return gzip.decompress(p.read_bytes())
def original(lines,width):
    return b''.join(b','.join(r.split(b',',width)[:width])+b'\n' for r in lines[:1201])
def bridge(name, raw, official, v1, frame, refs):
    code=ROUTES[name]
    match=(v1 if code=='fast' else frame/code)/'fast.csv.gz'
    data=unpack(match)
    must(sha(data)==refs[code]['millennium'],code+' reference hash')
    local=data.splitlines()
    header=local[0].decode().split(',')
    common=header.index('kWh')
    must(common==119 and len(header)==158 and len(local)==12001,code+' reference schema')
    must(header[:common]==raw[0].decode().split(',')[:common],code+' common fields')
    must(original(raw,common)==original(local,common) and sha(original(local,common))==refs[code]['century'],code+' common prefix')
    col={key:header.index(key) for key in DIFF+['escrow','refund','opening']}
    delta={k:None for k in DIFF}
    totals={k:[0,0] for k in 'net alphaNet onchain accepted verified capex securityUSD'.split()}
    diff_counts=[0]*common
    for i in range(1200,12000):
        u,v=raw[i+1].split(b','),local[i+1].split(b',')
        if i==1200:
            for rows,line in ((raw,u),(local,v)):
                prior=rows[1200].split(b',')
                must(line[col['opening']]==prior[col['cash']] and line[col['refund']]==prior[col['escrow']],code+' rollover')
            opening={'cash':int(u[col['opening']]),'refund':int(u[col['refund']])}
        for j,(a,b) in enumerate(zip(u[:common],v[:common])):
            if a!=b: diff_counts[j]+=1
        for k,j in col.items():
            if k in delta and delta[k] is None and u[j]!=v[j]:
                delta[k]=dict(date=DATES[i],centuryContinuation=u[j].decode(),millenniumExtension=v[j].decode())
        for k,both in totals.items():
            both[0]+=int(u[col[k]])
            both[1]+=int(v[col[k]])
    must(delta['opportunity']['date']=='2127-01',code+' expected break')
    return {'matchedPath':code,'commonPrefixSha256':refs[code]['century'],'extensionSha256':refs[code]['millennium'],
            'january2127':opening,'firstDifferences':delta,'differentMonthsByColumn':dict(zip(header[:common],diff_counts)),
            'postCentury':{k:{'centuryContinuation':i,'millenniumExtension':j,'extensionMinusContinuation':j-i} for k,(i,j) in totals.items()}}
def inspect(rec, annual, source, replay, prior):
    name=rec['name']
    data=unpack(source/'data'/(name+'.csv.gz'))
    lines=data.splitlines()
    schema=lines[0].decode().split(',')
    must(len(schema)==len(set(schema))==146 and schema[119]=='active' and len(lines)==12001,name+' source schema')
    first=b'\n'.join(lines[:1201])+b'\n'
    must(sha(first)==rec['short']==replay['first1200'] and sha(data)==rec['full']==replay['full12000'], name+' raw views')
    projected=original(lines,119)
    if prior and (rec['profile']=='measured' or name=='fast-failure'):
        key=rec['key']+'-'+('persistent' if name=='fast-failure' else 'monthly')
        must(projected==unpack(prior/(key+'.csv.gz')),key+' predecessor')
    c=rec['config']
    index={k:i for i,k in enumerate(schema)}
    atom_cols=[index[k+'Atoms'] for k in ATOMS]
    atom=[v*10**9 for v in (500000000,200000000,150000000,97800000,52200000-c['wallet'],c['wallet'],0,0,0)]
    escrow=last=cumulative=0
    buyers=6*10**15
    cash=c['capital']
    totals=dict.fromkeys(rec['totals'],0)
    seen=False
    firstRefusal=None
    for t,r in enumerate(csv.reader(io.StringIO(data.decode()))):
        if not t: continue
        t-=1
        def n(k):
            return int(r[index[k]])
        if len(r)!=146 or n('t')!=t or r[1]!=DATES[t]: raise ValueError(name+' clock')
        if not t%12: yr=dict.fromkeys(totals,0)
        for k in totals:
            qty=n(k);yr[k]+=qty;totals[k]+=qty
        oversized=n('q')>=77
        seen=seen or oversized
        blocked=(c['frame']=='monthly' and oversized) or (c['frame']=='persistent' and seen)
        if blocked and firstRefusal is None:firstRefusal=DATES[t]
        if (n('oversized')!=oversized or n('frameBlocked')!=blocked or
                (blocked and any(n(k) for k in ['verified','onchain','securityUSD','award','accepted']))):
            raise ValueError((name,t,'frame'))
        qty,ok=n('attempts'),n('accepted')
        on=n('onchain')
        if not (qty==ok+n('disputed') and on+n('offchain')==ok and n('first')==last+1
                and n('last')==last+qty and n('refund')==escrow and n('opening')==cash):
            raise ValueError((name,t,'order continuity'))
        last+=qty
        price=n('price')
        buyers+=escrow-qty*price
        escrow=(qty-ok)*price
        costs=qty*n('cost')+n('securityUSD')+n('restoreUSD')+n('evidenceUSD')
        net=ok*price-costs-n('capex')
        own=net-n('participants')-n('ecosystem')
        cash+=own
        cumulative+=net
        if not (n('cash')==cash>=0 and buyers==n('buyers')>=0 and escrow==n('escrow')>=0
            and n('collections')==price*ok and n('opex')==costs and net==n('net')==n('chainNet')+n('outsideNet')
            and own==n('alphaNet') and n('cum')==cumulative and n('activeMonths')==totals['verified']):
            raise ValueError((name,t,'cash'))
        award=min(atom[1]//10**6,n('n')+3)*10**6*n('verified')
        atom[1]-=award;atom[8]+=award
        atom[5]-=on*(1000+c['fee']);atom[6]+=on*1000;atom[7]+=on*c['fee']
        if n('award')!=award or atom!=[int(r[j]) for j in atom_cols] or min(atom)<0 or sum(atom)!=10**18:
            raise ValueError((name,t,'atom continuity'))
        if t%12==11:
            a=next(annual)
            if (a['key']!=rec['key'] or a['profile']!=rec['profile'] or int(a['year'])!=2027+t//12
                or any(int(a[k])!=yr[k] for k in yr) or any(a[k]!=r[index[k]] for k in
                  ['cum','cash','owners','n','escrow','buyers','knowledge','riskBound'])):
                raise ValueError((name,t,'annual row'))
        if t==1199:
            short=dict(totals)
            must(short['net']==rec['century']['net'] and escrow==rec['century']['buyerRefund'],name+' century')
    must(firstRefusal==rec['fastFirstBlock'] and totals=={k:int(v) for k,v in rec['totals'].items()},name+' total')
    must(cash==rec['millennium']['cash'] and escrow==rec['millennium']['buyerRefund'] and buyers+escrow==rec['millennium']['buyers'],name+' closure')
    return lines,dict(first119Sha256=sha(projected),net100=short['net'],net1000=totals['net'],settled100=short['onchain'],
        settled1000=totals['onchain'],service100=short['verified'],service1000=totals['verified'],firstRefusal=firstRefusal,
        setupAndUsageUSD=totals['evidenceUSD'],cumulativeAlphaNet=totals['alphaNet'])
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('v1_data',type=Path);ap.add_argument('frame_root',type=Path)
    ap.add_argument('--legacy',type=Path);ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    replay=json.loads((HERE/'replayed.json').read_bytes())
    refs=json.loads((HERE.parent/'engine/anchors.json').read_bytes())
    records=(args.source/'data/pairs.json').read_bytes()
    must(sha(records)==replay['pairsSha256']=='ecb43b4bf26e6e645ab55b1b2266899c30085faa2b98e0e513fc457bab97558d','record digest')
    annual=csv.DictReader(io.StringIO(unpack(args.source/'data/annual.csv.gz').decode()))
    results={};bridges={}
    for u in json.loads(records):
        name=u['name']
        rows,results[name]=inspect(u,annual,args.source,replay['paths'][name],args.legacy)
        if name in ROUTES:
            bridges[FAMILY[name]]=bridge(name,rows,u,args.v1_data,args.frame_root,refs)
        print(len(results),name,file=sys.stderr)
    must(len(results)==36 and len(bridges)==4 and next(annual,None) is None,'coverage')
    must(results['fast-screen']==results['fast-v1'],'screen neutrality')
    summary={'status':'PASS','source':replay['source'],'profiles':len(results),'matchedAnnualRows':36000,'matchedMonths':432000,
             'firstCenturyFields':119,'firstCenturyMonths':1200,'priorConstraintFiles':30 if args.legacy else 0,
             'bridges':bridges,'checks':results}
    report=json.dumps(summary,indent=2)+'\n'
    if args.out:args.out.write_text(report)
    else:print(report,end='')
if __name__=='__main__': main()
