"""Replay a sealed 11-block TEST projection, bind the h7 prefix and report public proofs only."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from port import replay, digest
from exercise import cid

if not __debug__:
    raise RuntimeError('Assertions required')
folder, initial, transcript, output, evidence = map(Path,sys.argv[1:])
prior = json.loads((initial/'ledger.json').read_bytes())
observed = json.loads((initial/'observations.json').read_bytes())
assert observed['native_audit']==sha256((initial/'ledger.json').read_bytes()).hexdigest()
pins = json.loads((folder/'pins').read_bytes())
feed = json.loads((folder/'feed').read_bytes())
assert feed['closed'] and feed['online']==0 and len(feed['entries'])==11
assert feed['entries'][6]['cid']==observed['last']==prior['root']
assert feed['entries'][0]['cid']==observed['first']==prior['first']==pins['cid']
assert pins['chain']==prior['chain']==observed['chain']
root = feed['entries'][-1]['cid']
files={}


def read(key):
    assert re.fullmatch('bafkrei[a-z2-7]{52}',key)
    path=folder/key
    assert path.is_file() and not path.is_symlink() and path.stat().st_size<=1048576
    data=path.read_bytes()
    assert cid(data)==key
    files[key]=data
    return json.loads(data)


m=read(root)
doc=read(m['profile'])
parts=('seals','receipts','checkpoints')
for part in parts:
    doc[part]=[read(key) for key in m[part]]
chain,_,rows=replay(doc,False,recover=True)
assert chain.height==len(rows)==11 and chain.chain_id==pins['chain']
assert pins['head']==digest(doc['checkpoints'][0]) and pins['tip']==rows[0]['receipt']['block_hash']
assert pins['pin']==doc['pin']
records=[]
for h,row in enumerate(rows,1):
    tx,=row['ids']
    item,=doc['seals'][h-1]['native_block']['body']['transactions']
    body=item['body']
    accounts=row['accounts']
    assert digest(item)==tx and sum(v[0] for v in accounts.values())==10000
    assert row['certificate']==['seat-a','seat-b','seat-c']
    prefix={**m,**{k:m[k][:h] for k in parts}}
    entry=feed['entries'][h-1]
    assert entry['height']==h and entry['chain']==pins['chain'] and entry['ids']==[tx]
    assert read(entry['cid'])==prefix
    rec=dict(height=h,tx=tx,root=entry['cid'],receipt=m['receipts'][h-1],
             kind=body['kind'],votes=row['certificate'],fee=row['fees'])
    if h>1:
        previous=rows[h-2]['accounts']
        expected={n:list(v) for n,v in previous.items()}
        sender=body['actor']
        amount,fee=body['payload']['amount'],body['payload']['fee']
        assert fee==row['fees'] and body['nonce']==expected[sender][1]
        expected[sender][0]-=amount+fee
        expected[sender][1]+=1
        expected['fees'][0]+=fee
        if h<=4 or h==8:
            guest=body['payload']['account']
            assert body['kind']=='sponsor_account' and sender=='sponsor' and fee==14
            assert guest not in expected and amount==100 and entry['requests']==[digest(body)]
            expected[guest]=[100,0]
            rec['request']=digest(body)
        else:
            assert body['kind']=='transfer' and body['payload']['to']=='bob' and fee==9
            expected['bob'][0]+=amount
            rec.update(before=previous[sender],after=accounts[sender])
            if h>=9:
                assert sender==guest and amount==[7,5,3][h-9]
                assert accounts[guest]==[[84,1],[70,2],[58,3]][h-9]
        assert expected==accounts
        rec['amount']=amount
    records.append(rec)
assert records[:7]==prior['history'] and len({r['tx'] for r in records})==11
assert accounts['fees'][0]==110 and len(files)==45
t=transcript.read_text().splitlines()
data=[]
for prefix in ('ORIGINAL ', 'CHECKPOINT-VERIFIED ', 'reopened ', 'Ready on original TEST tip ',
               'Renewed ', 'NEW-FR ', 'VERIFIED ', 'HELD-AT-EDGE ', 'PAUSED-BALANCE-HIDDEN ',
               'NO-QUORUM ', 'ONCE ', 'RESTORED-EN ', 'CONTINUED ', 'INTAKE-CLOSED '):
    assert any(s.startswith(prefix) for s in t)
    data.extend(s for s in t if s.startswith(prefix))
held=records[9]['tx']
assert t.count('HELD-AT-EDGE '+held+' height=9')==1
assert t.count('PAUSED-BALANCE-HIDDEN '+held)==1
assert t.count('RESTORED-EN '+held+' same account and height=10, balance=70, duplicate known')==1
assert t.count('NO-QUORUM 8871 seats=0 intake=503 Historique vérifié 9 '+records[8]['tx'])==1
assert t.count('NO-QUORUM 8872 seats=0 intake=503 Verified history 2 '+records[1]['tx'])==1
for h in (7,9,11):
    assert t.count('CHECKPOINT-VERIFIED '+str(h)+' '+records[h-1]['root']+' journals=3 pending=0')==1
for port,expected in ((8871,3),(8872,2)):
    assert sum(s.startswith('FRONT %d submit 200 '%port) for s in t)==expected
    assert sum(s.startswith('FRONT %d reserve 503 '%port) for s in t)==1
assert [s.split()[-1] for s in t if s.startswith('Ready on original TEST tip ')]==['7','9']
assert [s.split()[1] for s in t if s.startswith('Renewed ')]==['7','8','9','9','10','11']
assert t.index('PAUSED-BALANCE-HIDDEN '+held)<t.index('Ready on original TEST tip 9')
output.mkdir(mode=0o700)
for k,v in files.items():
    (output/k).write_bytes(v)
assert set(pins)=={'chain','head','cid','height','pin','tip'}
(output/'pins').write_bytes((folder/'pins').read_bytes())
(output/'root').write_text(root+'\n')
report=dict(scope='Local TEST. One Linux host. Two browser contexts for the same wallet.',
    chain=pins['chain'], first=pins['cid'], root=root, prior_h7=prior['root'], trust=observed['trust'],
    directory=observed['directory'], room=observed['room'], native_h7=observed['native_audit'],
    history=records, fees=accounts['fees'][0], total=10000, pending_tx=held, count=1,
    final_account=accounts[guest], public_objects=len(files), public_bytes=sum(map(len,files.values())))
evidence.mkdir(mode=0o700,exist_ok=True)
(evidence/'ledger.json').write_text(json.dumps(report,indent=2)+'\n')
(evidence/'trace.txt').write_text('\n'.join(s for s in t if s in data)+'\n')
print('Verified h7 to h11',root,'pending',held,'settled once',accounts[guest],len(files),report['public_bytes'])
