"""Independent service-veto extension audit. Python 3.12, standard library.
Usage: python3 -IB frames/verify.py V1_KIT CENTURY_SUPPLEMENT FRAME_TRACES
The inputs stay unchanged. A pre-existing checks.json must match exactly.
"""
import csv,gzip,hashlib,importlib.util,json,sys
from pathlib import Path
from types import SimpleNamespace as R
from concurrent.futures import ProcessPoolExecutor

HERE=Path(__file__).resolve().parent
V1,SUP,TRACES=map(lambda s:Path(s).resolve(),sys.argv[1:4])
sha=lambda d:hashlib.sha256(d).hexdigest()
VET=V1/'audit/check.py'
FRAME=SUP/'constrained'
CONFIG=V1/'research/data/inputs.json'
HASHES={
    VET:'af50f19b9a6188e718fad78c5961211607c83f7cb45ca63f3cd08e9eed75118b',
    CONFIG:'89e83a85e621c0812ba92fe43b3ed82064239a7ee4c985c8b0554d619a774d55',
    SUP/'frame.py':'b94c570af56873b764204de6e7cf8623b1c52f320456c5893565129191e7c4b0',
    FRAME/'wire.csv':'cd42536735280058c00407e8bc56ff2ddd8ca1fa3bb14afc42488f267d47d145',
    SUP/'wire/proof/measurement.json':'3f4c9df51256050f710df5f51c0a52cf81101759a5d228a84b67cbbd4ad1c12f',
    SUP/'wire/proof/public.jsonl.gz':'63eb4eb554154865a78e1e2d6d6f6da086dee53dd2a9f347a31b64b4f0f1ba1c'}
MODES=('monthly','persistent')

def read(path):
    with path.open(encoding='utf8') as f:return list(csv.DictReader(f))

def boundary():
    """Count the actual map bytes for each prefix. No signing or network access."""
    spec=json.loads((SUP/'wire/proof/measurement.json').read_bytes())
    samples={r['q']:r for r in spec['rows']}
    cap=spec['native_limit']
    assert cap==2**21
    proof={}
    counts=[]
    for index,line in enumerate(gzip.decompress((SUP/'wire/proof/public.jsonl.gz').read_bytes()).splitlines(),1):
        entry=json.loads(line)
        assert entry['id']=='v'+str(index)
        proof[entry['id']]=entry['signatures']
        encoded=json.dumps(proof,sort_keys=True,separators=(',',':')).encode('ascii')
        counts.append(len(encoded))
        if index in samples:
            assert len(encoded)==samples[index]['bytes'] and sha(encoded)==samples[index]['sha256']
    assert len(counts)==77 and all(x<=cap for x in counts[:-1]) and counts[-1]>cap
    return dict(limit=cap,last_fit_bytes=counts[-2],first_excess_bytes=counts[-1],first_excess_q=len(counts))

class Prefix:
    """Resolve the compressed Century input for the selected service rule."""
    def __init__(self,mode):self.mode=mode
    def __truediv__(self,name):
        return FRAME/(name.removesuffix('.csv.gz')+'-'+self.mode+'.csv.gz')

def verify(job):
    mode,key,env,summary,pin,cut=job
    spec=importlib.util.spec_from_file_location('ledger_check',VET)
    audit=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    src=getattr(env,'from',key)
    assert summary['source']==src and pin['scenario']==src and pin['probe']==mode
    assert pin['sha256']==summary['prefix']
    audit.D=TRACES/mode
    audit.C=Prefix(mode)
    audit.PINS[src]=pin['sha256']
    ledger=audit.network
    frames,actual,opened,opened_active,first=0,0,0,0,None
    previous=True
    recovered=False
    counter=0
    paid=0
    large=0
    # The inherited ledger checker calls network a second time with each mutated row.
    # Advance service state exactly once, only on the first visit to a new month.
    def checked(r,owners,s,stores,lanes,t):
        nonlocal previous,recovered,frames,actual,opened,opened_active,first,counter,paid,large
        result=ledger(r,owners,s,stores,lanes,t)
        if t<counter:return result
        assert counter==t
        counter+=1
        excess=r.q>=cut
        if excess and first is None:first=(r.date,t,r.n,r.q)
        allowed=not excess if mode=='monthly' else first is None
        if t<1200:
            outage=t==480
        else:
            if t==3120:recovered=not env.loss and r.opening>=2_000_000
            outage=bool((t>=3120 and (t<3126 or not recovered)) or
                         (env.pause and 720<=(t-1200)%1200<840))
        expected=allowed and r.safe and not outage and r.opening>=r.securityNeed
        assert r.verified==int(expected),(mode,key,r.date,r.verified,expected)
        if not allowed:
            assert not any((r.verified,r.award,r.securityUSD,r.transactions,r.accepted,r.attempts,
                        r.blocks,r.instructions,r.onchain,r.offchain,r.collections,r.capex))
        large+=int(excess)
        actual+=r.verified
        frames+=int(not allowed)
        opened+=int(allowed and not previous)
        opened_active+=int(allowed and not previous and r.verified)
        previous=allowed
        if t>=1200:
            assert r.sample==((t+1)*r.verified)
            paid+=r.collections
        if t==1199:
            assert (actual,frames,opened,r.cum)==tuple(int(pin[k]) for k in ('verified','blocked','resumptions','net'))
            assert (first[0] if first else '')==pin['firstLarge']
        return result
    audit.network=checked
    facts,_=audit.trace(key,env,summary)
    assert counter==12000 and actual==int(summary['goodMonths'])
    assert paid==int(summary['collections'])-int(pin['collections'])
    assert mode!='persistent' or opened==0
    return mode,key,dict(**facts,first_oversized=first[0] if first else None,
        first_oversized_n=first[2] if first else None,first_oversized_q=first[3] if first else None,
        oversized_months=large,frame_blocked_months=frames,gate_reopenings=opened,
        gate_reopenings_with_service=opened_active,verified_months=actual,
        post_century_verified_months=actual-int(pin['verified']),last_sale=summary['lastSale'],
        post_century_collections_USD=paid)

def main():
    if not __debug__:raise RuntimeError('Assertions must be enabled')
    for p,h in HASHES.items():assert sha(p.read_bytes())==h,p.name
    measured=boundary()
    cfg=json.loads(CONFIG.read_bytes())
    table={(r['probe'],r['scenario']):r for r in read(FRAME/'wire.csv')}
    assert len(table)==87 and len(cfg['scenarios'])==10
    jobs=[]
    for mode in MODES:
        rows=read(TRACES/mode/'summary.csv')
        assert len(rows)==10 and set(r['key'] for r in rows)==set(cfg['scenarios'])
        for row in rows:
            key=row['key']
            env=R(**(cfg['base']|cfg['scenarios'][key]))
            jobs.append((mode,key,env,row,table[mode,row['source']],measured['first_excess_q']))
    result={mode:{} for mode in MODES}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for mode,key,facts in pool.map(verify,jobs):
            print('PASS',mode,key,facts['verified_months'],flush=True)
            result[mode][key]=facts
    total=sum(z['months'] for r in result.values() for z in r.values())
    changes=sum(z['detected_changes'] for r in result.values() for z in r.values())
    assert total==240000 and changes==288
    doc=dict(status='PASS',scope='Single-object synthetic map and modeled veto. No native protocol, signature or operational certification.',
             century_revision='2af566cc87ff84e1c6da6277ca7d4a9d0d625882',wire_sha256=HASHES[FRAME/'wire.csv'],
             verifier_sha256=HASHES[VET],map=measured,traces=20,month_checks=total,detected_changes=changes,results=result)
    target=HERE/'checks.json'
    blob=(json.dumps(doc,indent=2,sort_keys=True)+'\n').encode()
    if target.exists():assert target.read_bytes()==blob
    else:target.write_bytes(blob)
    print('PASS 20 traces, 240000 monthly checks, 288 controls')

if __name__=='__main__':main()
