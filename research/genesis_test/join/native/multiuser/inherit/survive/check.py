"""Offline checks of sanitized observations. Never authorizes a shutdown or a link."""
import json,hashlib,tempfile,sys
from pathlib import Path
from kit import here,build

evidence=here/'evidence'


def read(name):
    return json.loads((evidence/name).read_text())


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def identity(files):
    return hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()


def check_trial(r,bundle):
    require(r['bundle']==bundle,'wrong build')
    require(r['before']==r['restored'],'restore conflict')
    before,after=r['before'],r['after']
    require(before['address']==after['address'] and before['nonce']+1==after['nonce'],'nonce or address')
    blocks=r['blocks']
    require(len(blocks)==4 and len({b['chain'] for b in blocks})==1,'chain')
    require(len({i for b in blocks for i in b['ids']})==4,'duplicate or missing ID')
    for i,row in enumerate(blocks,1):
        voters=set(row['votes'])
        require(row['height']==i and len(voters)>=3 and voters<=set(row['online']),'quorum')
        require(len(row['retained'])==(1 if i==4 else 2) and
            all(x==dict(height=i,pinned=3*i+2) for x in row['retained']),'pin set')
    require(set(blocks[-1]['votes'])=={'seat-a','seat-b','seat-c'},'lost seat signed')
    for state,payment,row in zip([before,after],r['proofs'],blocks[2:],strict=True):
        require(all(row[k]==state[k] for k in ['height','head','tip']),'checkpoint')
        require(payment['id']==row['ids'][0] and payment['sender']==state['address'] and
                all(payment[k]==row[k] for k in ['height','cid','settlement']),'receipt')
    require(after['balance']==before['balance']-payment['amount']-payment['fee'],'debit')
    require(r['coldReadback'] and r['original']['isolated'] and
        r['partition']['reads']==r['original']['reads'] and r['survivor']['reads']>=50
        and r['survivor']['submissions']==1 and r['original']['submissions']==2,'route')
    if 'panelSources' in r:
        require(r['isolatedSeatHeight']==3,'excluded panel')
        for k in ['intent','round','sealed','partial','cert']:
            require(r['survivor']['counts'][k]>r['beforeB']['counts'].get(k,0),'missing relay traffic')


def main():
    with tempfile.TemporaryDirectory() as tmp:
        files=build(tmp)
    require(files==read('build.json'),'files differ')
    bundle=identity(files)
    for name in ['partition.json','mesh.json']:
        r=read(name)
        check_trial(r,bundle)
        for field in ['address','nonce','head','balance','tip']:
            changed=dict(r,restored=dict(r['restored'],**{field:None}))
            try:
                check_trial(changed,bundle)
            except ValueError as e:
                require(str(e)=='restore conflict','unexpected refusal')
            else:
                raise ValueError('restore mismatch missed')
    ch=read('chromium-comparison.json')
    for name in ['chromium','webkit']:
        d=read(name+'.json')
        require(d['bundle']==bundle and d['cut']['metrics']['height']==46,'interrupted sync')
        require(d['extended']['metrics']['requests']-d['resumed']['metrics']['requests']==97,'increment')
        require(d['cold']['tip']==d['extended']['tip'] and d['cold']['height']==96 and
          d['cold']['found']==d['resumed']['found'] and d['cold']['found']['height']==5,'old receipt')
        c=read(name+'-comparison.json')
        require(c['history']==ch['history'] and c['nativeDigest']==c['browserDigest']==ch['nativeDigest']
            and c['wasmtime']=='51.0.0' and c['limit']['abstained'] and not c['differences'],'comparison')
    require(len(ch['queries'])==len(ch['results'])==52 and ch['results'][20]['execution']['result']==60,'clz')
    print('Rebuilt',bundle,'and cross-checked laboratory records. Field HOLD.')


if __name__=='__main__':
    main()
