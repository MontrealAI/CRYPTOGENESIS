"""Clean-client local TEST. Restore in separate processes with new homes. Wallet material is never retained."""
import sys,json,secrets,tempfile,os,subprocess,time
from pathlib import Path
from contextlib import closing
from cryptogenesis import wallet_sdk as sdk,wallet,ledger
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory,seal_reader
from qualification.unified_network import StandardCrypto
def read(root,pin):
 from qualification.tokenogenesis.native_demo import KeylessCrypto
 with closing(NativeHistory(wallet.read_json(root/'genesis.json'),pin['origin'],seal_reader(root/'seals'),backend=KeylessCrypto())) as h:
    l,seq=h.advance(4,pin['tip'])
    balances=dict(self=26,donor=16,network=0,exit=0);rows=[]
    for i,b in enumerate(seq):
        e,=b['body']['transactions']
        tid=transaction_id(e);assert tid==pin['ids'][i]
        a=e['body']['actor'];p=e['body']['payload'];z=p.get('account') or p.get('to')
        assert (a,z,p['amount'],p['fee'])==[('self','exit',10,3),('donor','member',13,3),('member','exit',10,3),('self','exit',10,3)][i]
        balances[a]-=3+p['amount'];balances[z]=balances.get(z,0)+p['amount'];balances['network']+=3
        assert min(balances.values())>=0 and sum(balances.values())==42
        rows.append([i+1,tid,a,z,p['amount'],3,balances.copy()])
    assert balances==pin['balances']=={k:v['balance'] for k,v in l.state['accounts'].items()} and len(set(pin['ids']))==4
    return rows
def child():
 x=json.load(sys.stdin)
 with tempfile.TemporaryDirectory() as d:
    v=sdk.Vault(Path(d))
    if x['mode']=='create':
        v.create('local',x['p'])
        return dict(capsule=v.extract('local'),policy=v.policy('local'))
    v.restore('restored',x['capsule'],x['p'])
    root=Path(x['root'])
    with closing(NativeHistory(wallet.read_json(root/'genesis.json'),x['chain'],seal_reader(root/'seals'),backend=StandardCrypto())) as obs:
        if x['h']:l,blocks=obs.advance(x['h'],x['tip'])
        else:l,blocks=obs.ledger,[]
        assert l.state['accounts']['self']['policy']==v.policy('restored')
        history=[transaction_id(pkt) for b in blocks for pkt in b['body']['transactions']]
        if x['prior']:assert history.count(x['prior'])==1
        if x['mode']=='return':return dict(ids=history)
        a=sdk.prepare(l,'transfer','self',dict(to='exit',amount=10),valid_for=1)
        q=a['review']['request_id']
        assert a['review']['transaction']['payload']==dict(amount=10,to='exit',fee=3)
        return sdk.assemble(l,a['request'],q,v.prove('restored',x['p'],l,a['request'],q,'authorize'))
def start(mode,**more):
 t=time.monotonic()
 with tempfile.TemporaryDirectory() as home:
    reply=subprocess.check_output([sys.executable,'-B',str(Path(__file__).resolve()),'child'],cwd=home,
       input=json.dumps(dict(mode=mode,**more)).encode(),env={**os.environ,'HOME':home})
 return json.loads(reply),round(time.monotonic()-t,3)
def trial(root):
 from pair import Trial
 p=secrets.token_urlsafe()
 first,t0=start('create',p=p)
 class Fresh(Trial):
    def policy(self,k):return first['policy'] if k=='self' else super().policy(k)
 t=Fresh(root,'return',dict(donor=16,network=0,exit=0,self=26))
 def call(kind,prior):
    return start(kind,p=p,capsule=first['capsule'],root=str(t.root.resolve()),chain=t.l.chain_id,h=t.l.height,tip=t.l.tip,prior=prior)
 def include(z):
    t.f.include(z['envelope'])
    wallet.write_json(t.root/'seals'/f'{t.l.height:08}.json',t.f.seals[-1])
 a,t1=call('spend',None);include(a)
 t.send('donor','sponsor_account',dict(account='member',policy=t.policy('member'),amount=13))
 t.send('member','transfer',dict(to='exit',amount=10))
 b,t2=call('spend',a['id']);assert a['id']!=b['id'];include(b);t.seal()
 status,t3=call('return',a['id'])
 l,ids=t.replay()
 assert ids==status['ids'] and len(set(ids))==4
 try:t.l.prepare_block([a['envelope']])
 except ledger.LedgerError:pass
 else:raise AssertionError
 bal={k:r['balance'] for k,r in l.state['accounts'].items()}
 assert bal==dict(donor=0,network=12,exit=30,self=0,member=0)
 return dict(origin=l.chain_id,height=4,tip=l.tip,balances=bal,ids=ids,original=a['id'],new=b['id'],seconds=[t0,t1,t2,t3],independent_device=False)
if __name__=='__main__':
 assert __debug__
 if sys.argv[1]=='child':print(json.dumps(child()))
 elif len(sys.argv)==2:print(json.dumps(trial(Path(sys.argv[1])),indent=1))
 else:print(json.dumps(read(Path(sys.argv[1])/'return',json.load(open(sys.argv[2]))),indent=1))
