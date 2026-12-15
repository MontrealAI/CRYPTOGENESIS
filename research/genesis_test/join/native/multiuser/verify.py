"""Replay the two hosted desktop histories, the worker recovery and offline control.
Trust this file, app hashes and anchors through a separately authenticated checkout.
Never use this historical package to bootstrap live participation.
"""
import hashlib,json,sys,subprocess,tempfile,zipfile,re
from pathlib import Path
import port
from inspect_chain import verify, raw_cid, require
from relay import frame_id
ROOT=Path(__file__).resolve().parent
V2=ROOT/'phone2'
def read(p):return json.loads(p.read_bytes())
def run(*args,capture=False):
    out=subprocess.run([sys.executable,'-B',*map(str,args)],check=True,stdout=subprocess.PIPE if capture else None)
    if capture:return json.loads(out.stdout)
def validate_desktop(d):
    for path,folder in ((ROOT,'prior'),(V2,'overlap')):
        view=read(path/'verified.json')
        anchor=read(path/'bootstrap.json')
        receipt=next(x for x in view['transfers'] if x['amount']==7)
        require(verify(d/folder,view['root'],anchor,receipt['id'])==view,'head or receipt mismatch')
        print('Replayed',folder,view['height'],'blocks and',view['grant_count'],'grants',flush=True)
    run(ROOT/'test_relay.py')
    run(ROOT/'test_history.py',d/'prior')
    base=d/'overlap'
    def block(k):
        f=base/k
        require(raw_cid(f.read_bytes())==k,'different block')
        return read(f)
    manifest=block(view['root'])
    profile=block(manifest['profile'])
    for k in ('seals','receipts','checkpoints'):profile[k]=[block(c) for c in manifest[k]]
    report=port.replay(profile,True)
    expected=['transfer','sponsor_account','sponsor_account','transfer','sponsor_account','transfer','transfer']
    ids=read(V2/'identical.json')
    require([x['height'] for x in ids]==[2,3,4,5],'retry scope')
    names=set()
    for h,(seal,row) in enumerate(zip(profile['seals'],report['rows'],strict=True),1):
        tx,=seal['native_block']['body']['transactions']
        body=tx['body']
        pay=body['payload']
        require(body['kind']==expected[h-1] and len(row['certificate'])==3,'kind/quorum mismatch')
        require(all(set(v)==set(port.PREFIX) for v in seal['native_block']['certificate'].values()),'signature suites')
        if h==1:continue
        before=report['rows'][h-2]['accounts']
        if body['kind']=='sponsor_account':
            who=pay['account']
            require(who not in names and who not in before and row['accounts'][who]==[100,0],'grant')
            require(row['fees']==14 and body['nonce']==len(names)+1,'sponsor nonce or charge')
            names.add(who)
        else:
            a,b=body['actor'],pay['to']
            require(a!=b and a in names and b in names and pay['amount']=={4:7,6:5,7:3}[h] and row['fees']==9,'transfer')
            require(row['accounts'][a]==[before[a][0]-pay['amount']-9,before[a][1]+1],'debit')
            require(row['accounts'][b]==[before[b][0]+pay['amount'],before[b][1]],'credit')
        if h<=5:
            rec=ids[h-2]
            # The returned CID commits to this exact prefix, even if only the tip manifest was retained.
            target=dict(manifest)
            for k in ('seals','receipts','checkpoints'):
                target[k]=target[k][:h]
            require(raw_cid(port.canonical(target))==rec['root'],'wrong prefix CID')
            require(rec['original_reply'] and rec['marker']==frame_id(rec['key'],tx),'reference mismatch')
            require(rec['key']==('intent' if h==4 else 'request'),'message type')
    require(sorted(row['accounts'][n] for n in names)==[[89,1],[89,1],[95,1]],'final wallet reconciliation')
    print('Three unique grants, three settlements, four retry references matched. Transport timing is observational.',flush=True)
def main():
    path=ROOT/'proofs.zip'
    require(hashlib.sha256(path.read_bytes()).hexdigest()=='25f6572ffcd64641d9f6995047ae32cdb25cd461416e1f8f6b0e81b1ac80ea28','proof pack hash')
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                require(re.fullmatch(r'(?:(?:prior|overlap)/bafkrei[a-z2-7]{52}|recovery/(?:certified|replay)\.json|offline/eleven\.json)',info.filename)
                        and info.file_size<6000000,'unexpected file')
                out=d/info.filename
                out.parent.mkdir(exist_ok=True)
                with out.open('xb') as stream:stream.write(z.read(info))
        validate_desktop(d)
        result=run(V2/'recovery/check.py',d/'recovery',capture=True)
        require(result==read(V2/'recovery/report.json'),'worker recovery mismatch')
        print('Cold browser and offline native agreement',result['matching_blocks'],len(result['matching_refusals']),flush=True)
        if sys.argv[1:]==['--payments']:return
        # Match the actual earlier desktop history to the work accepted by the offline Job.
        assignment=run(ROOT/'candidate/assignment.py',d/'overlap',capture=True)
        sys.path.insert(0,str(ROOT/'candidate'))
        from offline import assess
        expected=assess(assignment)
        control=run(ROOT/'candidate/offline.py','verify',d/'offline/eleven.json',capture=True)
        require(control['work']==expected,'Job evidence mismatch')
        require(control==read(ROOT/'candidate/control.json'),'offline reference mismatch')
        print('Offline native control only. Eleven blocks, escrow paid once. No browser Compute qualification.')
if __name__=='__main__':main()
