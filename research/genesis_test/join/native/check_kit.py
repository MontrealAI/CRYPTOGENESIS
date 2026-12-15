"""Signer-free audit of the private local evidence kit. Authenticate the kit first."""
from pathlib import Path
from commission import app, read, encode, rawid, check, sha
from readback import retrieve
from port import replay, archive
import json

def blocks(history):
    table={}
    def put(raw):
        cid=rawid(raw)
        table[cid]=raw
        return cid
    idx=read('app.json')
    for name,item in idx['files'].items():
        raw=Path('web',name).read_bytes()
        check(item['chunks']==[put(raw[i:i+524288]) for i in range(0,len(raw),524288)])
    raw=json.dumps(dict(schema='join-native-app-1',files=idx['files']),separators=(',',':')).encode()
    check(put(raw)==idx['root'])
    profile={k:history[k] for k in ('genesis','chain','pin','policy')}
    root=dict(schema='join-native-history-1',profile=put(encode(profile)))
    for field in ['seals','checkpoints','receipts']:
        root[field]=[put(encode(x)) for x in history[field]]
    cid=put(encode(root))
    check(retrieve(table.__getitem__,idx,dict(cid=cid,height=len(history['seals'])))==history)
    return cid

def audit():
    report=read('qualification.json')
    check(report['build']==app())
    root=Path('evidence')
    for name,h in report['sha256'].items():
        check(sha(Path(name).read_bytes())==h)
    reference=read(root/'parity.json')
    for name,expected in reference.items():
        raw=(root/name).read_bytes()
        check(sha(raw)==expected['input_sha256'])
        actual=replay(archive(raw))
        check(actual==expected['result'] and expected['match'])
        print(name,len(actual['rows']),'blocks,',len(actual['refusals']),'refusals')
    for name in ['browser','fallback']:
        data=read(root/(name+'.json'))
        rows=replay(data,False)['rows']
        a,b,c=rows
        check(len(c['certificate'])>=3 and c['fees']==9 and b['fees']==14)
        check(c['accounts']['bob']==[111,0] and c['accounts']['fees']==[32,0])
        check(sum(1 for k,v in c['accounts'].items() if k.startswith('guest-') and v==[80,1])==1)
        check(all(sum(v[0] for v in row['accounts'].values())==10000 for row in rows))
        check(blocks(data)==report[name]['history_cid'])
        check(c['ids']==[report[name]['payment_id']])
        print(name,'verified once',c['settlements'][0])
    prefix=read(root/'pre.json')
    check(blocks(prefix)==report['pre_loss']['cid'])
    full=read(root/'browser.json')
    for k,v in prefix.items():
        check(v==(full[k][:1] if k in ['seals','checkpoints','receipts'] else full[k]))
    proof=read(root/'peers.json')
    for path in ['initial','isolated','cold']:
        check(proof[path]['settlement']==report['browser']['settlement'])
    prev,after=proof['after_setup'],proof['after']
    check(proof['isolated']['ipfs']==0 and proof['cold']['ipfs']>0)
    check(after['chunkRx']-prev['chunkRx']==proof['cold']['ipfs'])
    check(after['signalRx']==prev['signalRx'] and after['signalTx']==prev['signalTx'])
    check(after['selected'][0]['path']=='direct' and after['selected'][0]['received']>prev['selected'][0]['received'])
    print('Historical checks passed. No field acceptance or liveness inferred.')

if __name__=='__main__':
    audit()
