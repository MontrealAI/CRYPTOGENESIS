"""Reconstruct the 73 raw blocks using only the SHA-pinned public archive."""
import hashlib, json, os, sys, tarfile
from pathlib import Path
from cryptogenesis.codec import canonical
from scenario import cid, require
from audit import inspect, comparison, digest

registry=os.getenv('JOIN_REGISTRY')=='1'
expected='07581f1de7e0b86da65d9038becba669b3f5184e838fe761a8b79ccb140d8068' if registry else 'f1f22d559c43b421982866898a8c64ba43f5907f624e3c1c218479feef069f9a'
here=Path(__file__).resolve().parent/'evidence'
def read(file):
    return json.loads(file.read_bytes())
def restore(out):
    tar=here/('registry19.tar.xz' if registry else 'browser18.tar.xz')
    evidence=here/'registry' if registry else here
    require(hashlib.sha256(tar.read_bytes()).hexdigest()==expected,'archive hash')
    out.mkdir(mode=0o700)
    with tarfile.open(tar,'r:xz') as f:
        f.extractall(out,filter='data')
    archive=read(out/'trial.json')
    data=archive['history']
    baseline=read(evidence/'comparison.json')
    require(read(out/'anchor.json')==read(evidence/'anchor.json'),'anchor substitution')
    require(hashlib.sha256((out/'trial.json').read_bytes()).hexdigest()==baseline['historySHA256'],'trial hash')
    require(digest(read(out/'build.json'))==baseline['originalBuild']==baseline['replayBuild'],'build changed')
    require(all(baseline[k]==v for k,v in inspect(archive).items()),'state mismatch')
    require(digest(comparison(data,baseline['queries']))==baseline['replayDigest'],'comparison mismatch')
    blocks=out/'blocks'
    blocks.mkdir()
    def put(value):
        raw=canonical(value)
        key=cid(raw)
        (blocks/key).write_bytes(raw)
        return key
    fields=['seals','checkpoints','receipts']
    manifest=dict(schema='join-native-history-1',profile=put({k:v for k,v in data.items() if k not in fields}))
    for i in range(baseline['height']):
        for key in fields:
            manifest.setdefault(key,[]).append(put(data[key][i]))
        require(put(manifest)==read(out/f'h{i+1}.json')['cid'],'root mismatch')
    # Recompute the commissioned deliverable from the certified prefix.
    from cryptogenesis.codec import digest as dual
    from port import replay
    rows=replay(data,False)['rows']
    paid=[s['native_block']['body']['transactions'][0]['body'] for s in data['seals']]
    sponsored=[b['payload']['account'] for b in paid[:5] if b['kind']=='sponsor_account']
    require(len(set(sponsored))==2 and paid[4]['actor']==sponsored[0] and
            paid[4]['payload']['to']==sponsored[1],'guest roles')
    require(rows[4]['accounts'][sponsored[0]]==[70,2],'sender balance')
    report=dict(grants=len(sponsored),sent=sum(b['payload']['amount'] for b in paid[:5]
        if b['kind']=='transfer' and b['actor'] in sponsored),fees=sum(r['fees'] for r in rows[:5]),blocks=5)
    spec=dual('join-check-spec-1',dict(chain=data['chain'],root=read(out/'h5.json')['cid'],
        tip=rows[4]['receipt']['block_hash'],task='reconcile visitor grants, transfers and all ledger fees through the pinned tip'))
    result=dual('join-check-result-1',[spec,report])
    verdict=dual('join-review-1',[spec,result,True])
    job=archive['states'][-1]['job']
    require(job['status']=='settled' and job['amount']==40 and job['escrow']==0,'job not paid')
    require([job[k] for k in ('spec','evidence','verdict')]==[spec,result,verdict],'wrong work product')
    require(archive['work']==dict(spec=spec,evidence=result,verdict=verdict,report=report),'wrong deliverable')
    sizes=[p.stat().st_size for p in blocks.iterdir()]
    proof=read(evidence/'cold.json')
    require(len(sizes)==proof['blocks'] and sum(sizes)==proof['bytes'],'incomplete proof set')
    print('Verified',baseline['height'],'heights,',len(sizes),'raw blocks,',sum(sizes),'bytes')
if __name__=='__main__':
    restore(Path(sys.argv[1]))
