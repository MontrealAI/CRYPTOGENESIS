"""Disposable quorum reservation rehearsal. No access to a ledger or real signing service."""
import json,sqlite3,sys,tempfile
from pathlib import Path
from cryptogenesis import codec,ledger,wallet,crypto
C=crypto.OpenSSLCrypto()
mode,domain,seat,folder=sys.argv[1:]
root=Path(folder)
def require(ok):
    if not ok: raise ValueError('invalid TEST reservation')
def message(label,obj):
    return b'SOVEREIGN/disposable-reservation/v1\0'+codec.canonical([domain,label,obj])
def verify(proof,label):
    p=proof['policy']
    require(p['threshold']==2 and set(proof['signatures'])==set(p['keys'])==set(ledger.PQ_ONLY_ALGORITHMS))
    for k,s in proof['signatures'].items():
        require(C.verify(k,p['keys'][k],s,message(label,proof['body'])))
    return proof['body']
def emit(label,body):
    s=wallet.sign_message(C,keys,message(label,body))
    out=dict(policy=ledger.make_policy(keys.values()),signatures=s,body=body)
    (root/(label+seat+'.json')).write_bytes(codec.canonical(out))
def load(name):return codec.loads((root/(name+'.json')).read_bytes())
def request(name):
    proof=load('request'+name)
    r=verify(proof,'request')
    require(r==dict(scope='TEST',candidate=name,generation=1,term=1,installation=domain))
    return codec.digest('reservation-request',proof)
def reserve(path,slot,claim):
    db=sqlite3.connect(path,isolation_level=None)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS votes(slot TEXT PRIMARY KEY, claim TEXT NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        db.execute('INSERT OR IGNORE INTO votes VALUES (?,?)',(slot,claim))
        selected=db.execute('SELECT claim FROM votes WHERE slot=?',(slot,)).fetchone()[0]
        db.commit()
        return claim==selected
    finally:db.close()
if mode in ('request','vote'):
    keys=wallet.new_keys(C,ledger.PQ_ONLY_ALGORITHMS)
if mode=='request':
    require(seat in ('A','B'))
    emit(mode,dict(scope='TEST',candidate=seat,generation=1,term=1,installation=domain))
elif mode=='vote':
    options=[request('A'),request('B')]
    require(options[0]!=options[1] and seat in ('0','1','2','3'))
    records={}
    with tempfile.TemporaryDirectory() as tmp:
        path=str(Path(tmp)/'lock')
        for case,cut in [('available',3),('split',2),('other',1)]:
            slot=codec.digest('TEST-slot',[domain,case,1,1])
            first=int(int(seat)>=cut)
            require(reserve(path,slot,options[first]))
            require(not reserve(path,slot,options[1-first]))
            require(reserve(path,slot,options[first]))
            records[case]=options[first]
    emit('vote',dict(seat=seat,records=records))
elif mode=='check':
    options=[request('A'),request('B')]
    rows=[]
    for i in range(4):
        r=verify(load('vote'+str(i)),'vote')
        require(r['seat']==str(i))
        rows.append(r['records'])
    for alg in ledger.PQ_ONLY_ALGORITHMS:
        require(len({load(n)['policy']['keys'][alg] for n in ('requestA','requestB','vote0','vote1','vote2','vote3')})==6)
    for case,want in [('available',[0]),('split',[]),('other',[1])]:
        result=[i for i,k in enumerate(options) if sum(row[case]==k for row in rows)>=3]
        require(result==want)
        print('PASS',case,'authorized reservations',result)
    print('PASS two requesting jobs, four voting jobs, separate public verification',domain)
else:raise ValueError('mode')
