"""Independent of Ledger, Journal, exercise and its owner gate. Shares codec/OpenSSL."""
import sys,itertools,hashlib,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from cryptogenesis.codec import canonical,digest
from cryptogenesis.crypto import OpenSSLCrypto
c=OpenSSLCrypto()
def ck(x,t):
    if not x:raise ValueError(t)
def verify(p,s,data):
    ck(p['threshold']==2 and set(s)==set(p['keys'])=={'ml-dsa-65','slh-dsa-sha2-128f'},'policy')
    for family,key in p['keys'].items():ck(c.verify(family,key,s[family],data),'signature')
def run(path):
    tag=path.name
    def get(k):return json.loads((path/(k+'.json')).read_bytes())
    tr=get('trace');v=get('views');g=get('genesis');r=g['base']['validators']
    keys=g['catalog']['continuity']['owners']
    ck(g['catalog']['continuity']['case']==tag,'case')
    zero=digest('necessity-test-genesis',g)
    lost=set('V'+a for a in tag);alive=set(r)-lost
    seat=tr['restored']
    ck(seat in lost and seat in keys and set(tr['lost'])==lost and set(tr['alive'])==alive,'seat')
    ck(set(r)=={'V'+str(i) for i in range(1,8)} and set(keys)=={'V'+str(i) for i in range(1,6)},'roster')
    ck(len({k for p in [*keys.values(),*r.values()] for k in p['keys'].values()})==24,'key reuse')
    ck(len(v)==5 and tr['origin']==zero and tr['unchanged_roster'] is True,'origin')
    ck(len(tr['refusals'])==len(tr['controls'])==7 and tr['refusals'][-1][-1]=='vote locked','controls')
    roster=digest('research-round-roster-v1',dict(validators=r,retired_families=['elliptic-curve']))
    journal=dict(n=0,root=digest('journal-origin',[zero,seat]))
    def event(x):
        journal.update(n=journal['n']+1,root=digest('event',[journal['root'],x]))
    parent=zero
    def signed(body,n,phase,a,sig):
        m=dict(chain_id=zero,parent=parent,height=h,epoch=0,roster=roster,round=n,phase=phase,proposal=digest('block',body))
        verify(r[a],sig,b'CRYPTOGENESIS/round-transcript/research/v1\0'+canonical(m))
    def ballot(b,n,ph,sig,proof):
        event(dict(op='ballot',req=dict(body=b,round=n,phase=ph,proof=proof),sig=sig))
    ck(g['rules']['ceiling']==sum(g['rules']['caps'].values())==10**18,'ceiling')
    for h,x in enumerate(v):
        if h:
            rec=get('%03d'%h);b=rec['body'];tx,=b['transactions']
            ck([b['chain_id'],b['height'],b['parent_hash'],b['epoch'],b['state_root']]==[zero,h,parent,0,x['pin']['root']],'ancestry')
            ck(tx['body']['action']['kind']==['book','deliver','accept','settle'][h-1] and tx['body']['action']['key']=='d','action')
            if h==4:
                old=get('prior-vote');alt=old['body']
                ck(old['previous']==journal and alt!=b and alt['height']==4 and alt['parent_hash']==parent,'previous journal')
                signed(alt,0,'prevote',seat,old['signature'])
                ballot(alt,0,'prevote',old['signature'],None)
                m=get('owner')
                expected=dict(profile='NW05-TEST',seat=seat,origin=zero,parent=v[3]['pin'],validator=r[seat],
                              floor=journal,purpose='exclusive same-seat resume',until=4)
                ck(m['body']==expected,'journal floor or mandate')
                verify(keys[seat],m['proof'],b'NW05/seat/v1\0'+canonical(expected))
                ck(hashlib.sha256(canonical(tx)).hexdigest()==tr['receipt'],'receipt')
            for phase in ('prevote','precommit'):
                p=rec[phase];s=p['signatures'];n=int(h==4)
                ck(len(s)==5 and set(s)<=set(r) and p['phase']==phase and p['proposal']==digest('block',b) and p['round']==n,'quorum')
                if h==4:ck(set(s)==alive|{seat},'substituted voter')
                for a,sig in s.items():signed(b,n,phase,a,sig)
                if h<4 and seat in s:ballot(b,n,phase,s[seat],None if phase=='prevote' else rec['prevote'])
            parent=digest('block',b)
            if h<4:event(dict(op='commit',record=rec))
        ck([x['pin'][k] for k in ['origin','height','tip']]==[zero,h,parent],'pin')
        founder=52200000*10**9;paid=3000000001*int(h==4)
        bal={a:0 for a in g['base']['accounts']};bal.update(personal=founder,worker4=paid)
        ck(bal==x['accounts'] and len(x['receipts'])==int(h==4) and not x['payments'],'ownership')
        money=x['amounts']
        ck(money['issued']==dict(personal=founder,frontier=0,security=0,ecosystem=0,treasury=paid),'issued')
        ck(money['aggregate_unpaid_gross']==3000000001*int(h==3) and sum(bal.values())==money['outstanding']==10**18-sum(money['unissued'].values()),'supply')
    return [tag,seat,zero,tr['receipt'],journal['n'],journal['root']]
base=Path(sys.argv[2])
rows=[run(base/''.join(t)) for t in itertools.combinations('1234567',3)]
for i in [2,3,5]:ck(len(set(r[i] for r in rows))==35,'repeated trial')
print(json.dumps(rows))
