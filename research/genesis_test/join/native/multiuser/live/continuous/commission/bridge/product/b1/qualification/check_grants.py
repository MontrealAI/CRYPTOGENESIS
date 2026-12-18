"""Run with reviewed P1 worker and pinned historical h11 fixture only."""
import hashlib,json,lzma,os,sqlite3,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from grant_recovery import provision,stage,pause,reconcile,require
sys.path.insert(0,str(Path(os.environ['NODE_OBSERVER']).parent))
import observe
from port import replay
from cryptogenesis.submission import transaction_id

def refuse(fn):
    try: fn()
    except ValueError: return
    raise RuntimeError('Expected refusal')

blob=Path(sys.argv[1]).read_bytes()
require(hashlib.sha256(blob).hexdigest()=='b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974')
doc=json.loads(lzma.decompress(blob))
history=dict(doc['profile'],**{k:[r[k] for r in doc['rows']] for k in ('seals','receipts','checkpoints')})
chain,_,rows=replay(history,False,recover=True)
cid=chain.chain_id
start={a:v['balance'] for a,v in history['genesis']['accounts'].items()}
require(start==dict(sponsor=9799,alice=100,bob=100,recipient=1,fees=0))
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'intents.db'
    db=sqlite3.connect(path)
    provision(db,cid)
    grants=payments=0
    for h,(seal,row) in enumerate(zip(history['seals'],rows,strict=True),1):
        tx,=seal['native_block']['body']['transactions']
        body=tx['body']
        tid=transaction_id(tx)
        require(row['ids']==[tid])
        if body['kind']=='sponsor_account':
            grants+=1
            def request(): return stage(db,cid,body,tid,h*120)
            require(request()=='HOLD')
            pause(db,False)
            require(request()=='STAGED')
            db.close()
            db=sqlite3.connect(path.as_uri()+'?mode=rw',uri=True)
            reconcile(db,cid,rows[:h-1])
            require(request()=='PENDING')
            refuse(lambda:stage(db,cid,body,'0'*64,h*120))
            pause(db,True)
            reconcile(db,cid,rows[:h])
            reconcile(db,cid,rows[:h])
            require(request()=='VERIFIED')
            refuse(lambda:reconcile(db,cid,rows[:h-1]))
        elif body['kind']=='transfer':
            require(db.execute('SELECT paused FROM control').fetchone()==(1,))
            payments+=1
        require(row['accounts']['sponsor'][0]==9799-114*grants)
        require(row['accounts']['fees'][0]==14*grants+9*payments)
    reconcile(db,cid,rows)
    refuse(lambda:reconcile(db,cid,rows+rows[-1:]))
    require(db.execute('SELECT count(*),count(height) FROM intents').fetchone()==(4,4))
    db.close()
    require(payments==6 and len(rows)==11)
    print('PASS historical 11 heights, 4 grants, 6 transfers, 10000 conserved')

# Arithmetic stress only. These synthetic rows are never sent to native replay.
with sqlite3.connect(':memory:') as db:
    provision(db,cid)
    pause(db,False)
    balances={k:[v,0] for k,v in start.items()}
    simulated=[]
    for i in range(81):
        name='example-'+str(i)
        payload=dict(amount=100,fee=14,account=name,policy={'example':i})
        body=dict(chain_id=cid,actor='sponsor',kind='sponsor_account',payload=payload)
        tx=hashlib.sha256(name.encode()).hexdigest()
        now=86400*(i//10)+60*(i%10)
        if i==80:
            require(stage(db,cid,body,tx,now)=='HOLD')
            break
        if i and i%10==0:
            require(stage(db,cid,body,tx,now-1)=='HOLD')
        require(stage(db,cid,body,tx,now)=='STAGED')
        require(stage(db,cid,body,tx,now)=='PENDING')
        balances['sponsor']=[balances['sponsor'][0]-114,i+1]
        balances['fees']=[balances['fees'][0]+14,0]
        balances[name]=[100,0]
        simulated.append(dict(ids=[tx],accounts=balances.copy()))
        reconcile(db,cid,simulated)
        require(stage(db,cid,body,tx,now)=='VERIFIED')
    require(balances['fees'][0]==1120 and balances['sponsor'][0]==679)
    print('PASS arithmetic only 8000 + 1120 + 679 + 201 = 10000, grant 81 refused')
