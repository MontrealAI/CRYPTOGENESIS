"""Reconstruct a published TEST history and verify it with an authenticated NODE package."""
from hashlib import sha256
import argparse
import base64
import json
import lzma
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PAY = HERE.parent/'fronts'/'evidence'
E = HERE/'evidence'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(p):
    with p.open('rb') as f:
        h = sha256()
        while piece := f.read(256*1024):
            h.update(piece)
        return h.hexdigest()


def raw(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()


def cid(data):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+sha256(data).digest()).decode().lower().rstrip('=')


def read(p):
    return json.loads(p.read_bytes())


def object_graph(doc):
    graph = {}
    def address(obj):
        b = raw(obj)
        key = cid(b)
        graph[key] = b
        return key
    profile = address(doc['profile'])
    m = dict(schema='join-native-history-1',profile=profile,receipts=[],seals=[],checkpoints=[])
    refs = []
    for row in doc['rows']:
        for k in ('seals','checkpoints','receipts'):
            m[k].append(address(row[k]))
        refs.append((address(m),m['receipts'][-1]))
    return graph,refs


def pack(folder, path):
    # Allow only the pinned public profile, certificates, checkpoints and settlement graphs.
    def load(key):
        check(re.fullmatch('bafkrei[a-z2-7]{52}',key),'Object name')
        data=(folder/key).read_bytes()
        check(cid(data)==key and raw(json.loads(data))==data,'Bad input')
        return json.loads(data)
    root = (folder/'root').read_text().strip()
    m = load(root)
    profile = load(m['profile'])
    check(set(profile)=={'genesis','chain','policy','pin'},'Different profile')
    rows = [dict(seals=load(s),checkpoints=load(c),receipts=load(r)) for s,c,r in
            zip(m['seals'],m['checkpoints'],m['receipts'],strict=True)]
    doc = dict(pins=read(folder/'pins'),profile=profile,rows=rows)
    graph,refs = object_graph(doc)
    check(refs[-1][0]==root and doc['pins']['cid']==refs[0][0],'Archive scope')
    check(all(data==(folder/key).read_bytes() for key,data in graph.items()),'Incomplete input')
    with path.open('xb') as f:
        f.write(lzma.compress(raw(doc),preset=4))
    print(len(rows),len(graph),digest(path))


def verify(a):
    manifest=HERE/'candidate.json'
    check(digest(manifest)==a.digest,'Unpinned candidate')
    data=read(manifest)
    check(data['status']=='HOLD' and data['deployment'] is None,'Unexpected field claim')
    for path,value in data['evidence'].items():
        check(digest(HERE.parent/path)==value,'Changed evidence '+path)
    for name,expect in data['debian'].items():
        check(digest(a.assets/name)==expect,'Wrong Debian input '+name)
    check(digest(a.package)==data['node']['sha256'],'Wrong NODE')
    check(digest(a.fronts/'FRONTS.json')==data['fronts']['sha256'],'Different front manifest')
    expected=read(a.fronts/'FRONTS.json')['files']
    check(all(not f.is_symlink() for f in a.fronts.rglob('*')),'Unexpected link')
    files={f.relative_to(a.fronts).as_posix():digest(f) for f in a.fronts.rglob('*') if f.is_file()}
    check(files=={**expected,'FRONTS.json':data['fronts']['sha256']},'Different installation')
    check(expected['relay.py']==data['fronts']['pr205_relay_sha256'],'Different admission')
    print('All build inputs and evidence match. No deployment or review asserted.')
    obs=read(PAY/'observations.json')
    ledger=read(PAY/'ledger.json')
    check(len(ledger['history'])==7 and ledger['total']==10000 and ledger['fees']==69 and
          ledger['guests']==[[84,1],[85,1],[86,1]] and digest(PAY/'ledger.json')==obs['native_audit'],
          'Wallet accounting')
    gap=read(PAY.parent/'gap'/'evidence'/'ledger.json')
    history=gap['history']
    check(len(history)==11 and gap['prior_h7']==ledger['history'][-1]['root'] and
          gap['native_h7']==obs['native_audit'] and gap['fees']==110 and gap['total']==10000 and
          gap['final_account']==[58,3] and gap['count']==1 and
          sum(row['tx']==gap['pending_tx'] for row in history)==1 and
          gap['pending_tx']==history[9]['tx'] and history[9]['after']==[70,2] and
          all(gap[key]==data['local_payments'][key] for key in ('chain','first','directory','trust','room')),
          'Different continuation or pending transfer')
    events=[json.loads(line) for line in (E/'payments.jsonl').read_text().splitlines()]
    check([ev.get('height') for ev in events]==[7,8,9,10,11,None] and
          events[-1]['event']=='stopped' and events[-1]['stats']['directories']==2,
          'Missing observation')
    for i,event in enumerate(events[:-1]):
        check(event['path']==({'relay':4} if i else {'direct':30}) and
              event['executed']==(1 if i else 7) and event['v1_root']==history[6+i]['root'] and
              event['receipt']==history[1]['receipt'] and event['original_link']==history[1]['root'],
              'Different route, receipt or prefix')
    for phase in ('claim','payment'):
        times=obs['overlap'][phase]
        check(len(times['first_turn_ms'])==len(times['submit_ms'])==3 and
              max(times['first_turn_ms'])<min(times['submit_ms']) and times['busy_replies']>0,
              'No measured overlap')
    for label in ('direct','relay'):
        item=json.loads((E/(label+'.jsonl')).read_text().splitlines()[-1])
        t=item['transport']
        result=item['result']
        check(t[label]==t['direct']+t['relay']==2062 and t['payload']==284551591 and
              t['announcements'] and t['bootstrapUnavailable'] and result['executed']==515 and
              result['proof']['height']==1 and result['proof']['cid']==data['historical']['early_receipt']
              and sha256(raw(result['target'])).hexdigest()==data['historical']['target_sha256'],
              'Different recovery')
    import zipfile
    import os
    installed=Path(os.environ['BEACON_HOME'])
    with zipfile.ZipFile(a.package) as outer:
        check(sha256(outer.read('BEACON.sha256')).hexdigest()==data['node']['sha256_inventory'],'Inventory')
        import io
        with zipfile.ZipFile(io.BytesIO(outer.read('stream/station1.zip'))) as inner:
            base=installed/'station1'
            check({str(file.relative_to(base)) for file in base.rglob('*') if file.is_file()}==set(inner.namelist()),'Different station1 members')
            for name in inner.namelist():
                path=base/name
                check(path.resolve().is_relative_to(base.resolve()) and not path.is_symlink() and
                      path.read_bytes()==inner.read(name),'Installed station1 mismatch')
        for name in ('reader.py','watch.py','stream.sh','START-HERE.md'):
            path=installed/'stream2'/name
            check(not path.is_symlink() and path.read_bytes()==outer.read('stream/'+name),'Installed stream2 mismatch')
    print('All installed station1 and stream2 members match')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        with zipfile.ZipFile(a.package) as z:
            z.extractall(tmp/'app')
        app=tmp/'app'
        for name in data['archives']:
            path=E/name
            with lzma.open(path,'rb') as f:
                encoded=f.read(16*1024*1024+1)
            check(len(encoded)<=16*1024*1024,'Test fixture bound')
            doc=json.loads(encoded)
            graph,refs=object_graph(doc)
            check(doc['pins']['chain']==ledger['chain'] and refs[0][0]==ledger['first'] and
                  refs[:7]==[(row['root'],row['receipt']) for row in ledger['history']],
                  'Wrong certified prefix')
            check(refs==[(row['root'],row['receipt']) for row in history] and
                  len(graph)==gap['public_objects'] and sum(map(len,graph.values()))==gap['public_bytes'] and
                  events[-2]['root']==data['archives'][name],'Different public history')
            folder=tmp/name
            folder.mkdir(mode=0o700)
            for key,value in graph.items():
                (folder/key).write_bytes(value)
            (folder/'pins').write_bytes(raw(doc['pins']))
            (folder/'root').write_text(refs[-1][0]+'\n')
            result=json.loads(subprocess.check_output(['sh',app/'run.sh','check_projection',folder]))
            check(result['executed']==len(refs) and result['proof']['cid']==refs[1][1] and
                  result['v1_receipt_root']==refs[1][0] and result['v1_root']==refs[-1][0] and
                  result['target']['root']==data['archives'][name],'Different native playback')
            print('Verified native TEST history, height',len(refs),'objects',len(graph),
                  'original h2 grant',refs[1][1],'root',refs[-1][0])
    print('HOLD. Independent deployment, field devices, physical loss and next-day checks remain open.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('digest')
    for field in ('assets','fronts','package'):
        p.add_argument(field,type=Path)
    verify(p.parse_args())
