"""Re-read both public fixtures from the exact committed archives without signers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import lzma

from jobs_test import audit, replay, digest, raw, require, local, cid, prefix

HERE=Path(__file__).resolve().parent/'evidence'
ARCHIVES={
    'jobs': '5f233fec5d19888868e157180942aa6c8307a87d91ac4fa560f2759fbd75e4ed',
    'overlap': 'e4e1b624379885f7e3bc08206648e76bf43e7d1abaa78e0744c37669d4a78965',
}


def extract(name,root):
    data=(HERE/(name+'.json.xz')).read_bytes()
    require(sha256(data).hexdigest()==ARCHIVES[name],'Wrong evidence')
    pack=json.loads(lzma.decompress(data))
    info=pack['info']
    directory=root/name
    directory.mkdir()
    for key,value in pack['blocks'].items():
        block=raw(value)
        require(cid(block)==key,'Damaged CID')
        (directory/key).write_bytes(block)
    (directory/'index.json').write_bytes(raw(info))
    (root/(name+'.json')).write_bytes(raw(info))
    m=pack['blocks'][info['root']]
    refs={m['profile'],*m['seals'],*m['checkpoints'],*m['receipts']}
    refs.update(cid(prefix(m,i)) for i in range(1,len(m['seals'])+1))
    require(refs==set(pack['blocks']),'Incomplete archive')
    return info,directory


def check_payments(info,directory,report):
    def get(key):
        return json.loads(local(directory,key))
    pins=info['pins']
    m=get(info['root'])
    doc=get(m['profile'])
    for k in ('seals','receipts','checkpoints'):
        doc[k]=[get(ref) for ref in m[k]]
    ch,_,rows=replay(doc,False,recover=True)
    require(doc['chain']==pins['chain']==report['chain']==ch.chain_id and doc['pin']==pins['pin'] and
            cid(prefix(m,1))==pins['cid'] and pins['height']==1 and
            pins['tip']==rows[0]['receipt']['block_hash'] and
            pins['head']==digest(doc['checkpoints'][0]),'Identity')
    require(ch.height==5 and len(report['rows'])==5 and sum(r['fees'] for r in rows)==55,'History')
    for i,(row,fact) in enumerate(zip(rows,report['rows'],strict=True)):
        require(row['ids']==[fact['tx']] and row['settlements']==[fact['settlement']] and
                row['fees']==fact['fee'] and fact['height']==i+1 and
                fact['root']==cid(prefix(m,i+1)) and fact['receipt']==m['receipts'][i],'Receipt')
        require(sum(x[0] for x in row['accounts'].values())==10000,'Supply')
    bodies=[s['native_block']['body']['transactions'][0]['body'] for s in doc['seals']]
    grants=bodies[1:3]
    claims=[sha256(raw(b)).hexdigest() for b in grants]
    require(claims==[report['original_claims'][0],report['new_claim']] and
            report['superseded'] not in claims,'Grant IDs')
    require(all(t['kind']=='sponsor_account' and t['payload']['amount']==100 for t in grants),'Amount')
    accounts={b['payload']['account'] for b in grants}
    require(len(accounts)==2 and {t['actor'] for t in bodies[3:]}==accounts and
            all(rows[-1]['accounts'][k]==[86,1] for k in accounts),'Wallet')
    require(rows[3]['ids']==[report['ambiguous']] and rows[4]['ids']==[report['identical_retry']] and
            rows[-1]['accounts']['bob'][0]==110,'Counterparty')


def main():
    with TemporaryDirectory() as tmp:
        for name in ARCHIVES:
            info,directory=extract(name,Path(tmp))
            report=json.loads((HERE/(name+'.json')).read_bytes())
            if name=='jobs':
                require(audit(directory)==report,'Job replay mismatch')
            else:
                check_payments(info,directory,report)
            print(name,len(report['rows']),info['root'],'PASS')


if __name__=='__main__':
    main()
