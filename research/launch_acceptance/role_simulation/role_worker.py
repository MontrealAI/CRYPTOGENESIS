"""One isolated TEST role. No network, no export of key material, only framed public evidence."""
import sys,os,json,time,sqlite3
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,'/code')
from cryptogenesis import codec,ledger as L,wallet,crypto
from cryptogenesis.node import Store
from qualification.distributed_peer import Peer,leader
from qualification.round_transcript import _Rules
from qualification.chained_peer import SEAL_FORMAT,verify_seal
D=Path('/data');ROLE=sys.argv[1];MODE=sys.argv[2];os.umask(0o077)
def need(ok,msg):
 if not ok:raise ValueError(msg)
def head(l):return dict(origin=l.chain_id,height=l.height,tip=l.tip,state=l.state_commitment())
def send(x):sys.stdout.buffer.write(codec.canonical(x)+b'\n');sys.stdout.flush()
def main():
 c=crypto.OpenSSLCrypto()
 if MODE=='new':
  need(not any(D.iterdir()),'nonempty new role')
  keys=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS);wallet.save_wallet(D/'wallet.json',keys)
 else:
  need(MODE=='resume','unknown mode');keys=wallet.load_wallet(D/'wallet.json',c)
 policy=L.make_policy(keys.values())
 send({'policy':policy,'role':ROLE,'private_mode':oct((D/'wallet.json').stat().st_mode&0o777),
       'namespaces':{k:os.readlink('/proc/self/ns/'+k) for k in ('user','pid','mnt','uts','net')},
       'sibling_paths_not_mounted':not Path('/roles').exists() and not Path('/workspace').exists() and not Path('/host').exists(),
       'own_data_only':all(p.name in ('wallet.json','store','stale','round-1.db','round-2.db') for p in D.iterdir())})
 store=None;peer=None;db=None;parent=None;genesis=None;candidate=None;server=None
 try:
  for raw in sys.stdin.buffer:
   q=codec.loads(raw);op=q['op']
   try:
    if op=='attach':
     need(store is None and ROLE.startswith('v'),'attach scope')
     genesis=q['genesis'];need(genesis['validators'][ROLE]==policy,'role policy mismatch')
     opened=Store(D/('stale' if q.get('stale') is True else 'store'),genesis,validator=ROLE,keys=keys,crypto=c)
     if head(opened.ledger)!=q['floor']:
      opened.close();raise ValueError('external certified predecessor mismatch')
     store=opened
     val=head(store.ledger)
    elif op=='intent':
     need(ROLE=='alice' and q['to']=='bob' and q['amount'] in (17,23),'wallet scope')
     l=L.Ledger(q['genesis'],crypto=c)
     need(l.genesis['accounts']['alice']['policy']==policy,'wallet owner policy')
     for h in q['history']:l=verify_seal(l,h,[h['native_block']['body']])
     need(head(l)==q['floor'],'wallet predecessor mismatch')
     b=l.transaction('transfer','alice',{'to':'bob','amount':q['amount']})
     item=L.envelope(b,wallet.sign_message(c,keys,L.tx_message(b)))
     l.prepare_block([item]);val=item
    elif op=='snapshot':
     need(store is not None and not (D/'stale').exists(),'snapshot scope')
     (D/'stale').mkdir(mode=0o700)
     dst=sqlite3.connect(D/'stale'/'ledger.sqlite3')
     try:store.db.backup(dst)
     finally:dst.close()
     (D/'stale'/'ledger.sqlite3').chmod(0o600);val=head(store.ledger)
    elif op=='duplicate':
     need(store is not None,'duplicate scope')
     try:second=Store(D/'store',genesis,validator=ROLE,keys=keys,crypto=c)
     except (OSError,ValueError) as e:val={'refused':True,'type':type(e).__name__}
     else:second.close();raise RuntimeError('duplicate signer admitted')
    elif op=='wrong-role':
     need(store is not None and q['role']!=ROLE,'wrong role scope')
     try:second=Store(D/'wrong-role',genesis,validator=q['role'],keys=keys,crypto=c)
     except (OSError,ValueError) as e:val={'refused':True,'type':type(e).__name__}
     else:second.close();raise RuntimeError('foreign authority admitted')
    elif op=='start':
     need(store is not None and head(store.ledger)==q['floor'],'certified parent mismatch')
     if db:db.close()
     parent=store.ledger.fork();candidate=q['candidate'];rules=_Rules.from_certified_parent(parent,[candidate])
     dbpath=D/f'round-{rules.anchor["height"]}.db'
     need(not dbpath.exists(),'existing round requires separately qualified retained journal; refuse blind restart')
     db=sqlite3.connect(dbpath,isolation_level=None);dbpath.chmod(0o600)
     server=SimpleNamespace(wire=b'[]')
     peer=Peer(ROLE,store,db,rules,[candidate],keys,server,None,round_wait=8)
     val=head(store.ledger)
    elif op=='step':
     need(peer is not None,'no admitted round')
     for packet in q['inbox']:peer.receive(packet)
     peer.consensus();peer.apply();peer.publish()
     val={'head':head(store.ledger),'round':peer.number,'messages':codec.loads(server.wire),'completed':peer.completed}
     if peer.completed:
      f=peer.finality;n=f['round'];v=f['proposal']
      proposal=peer.inbox.get(('proposal',n,v,leader(peer.roster,n,parent.height+1)))
      prevotes=peer.proof('prevote',n,v);timeouts=[peer.quorum('timeout',r) for r in range(n)]
      need(proposal and prevotes and all(timeouts),'incomplete phase evidence')
      seal={'format':SEAL_FORMAT,'anchor':peer.rules.anchor,'proposal':proposal,'timeouts':timeouts,
        'prior_prevotes':None if proposal['prior']==-1 else peer.proof('prevote',proposal['prior'],v),
        'prevotes':prevotes,'precommits':f,'native_block':store.block(parent.height+1)}
      verified=verify_seal(parent,seal,[candidate]);need(head(verified)==val['head'],'sealed head mismatch');val['seal']=seal
    elif op=='install':
     need(store is not None and head(store.ledger)==q['floor'],'rejoin predecessor mismatch')
     seal=q['seal'];v=verify_seal(store.ledger,seal,[seal['native_block']['body']])
     store.commit(seal['native_block']);need(head(store.ledger)==head(v),'catch-up mismatch')
     val=head(store.ledger)
    elif op=='stale':
     need(store is not None,'stale scope')
     stale=Store(D/'stale',genesis,validator=ROLE,keys=keys,crypto=c)
     try:need(head(stale.ledger)!=q['floor'],'stale fixture unexpectedly equals retained floor');val={'refused':True,'height':stale.ledger.height,'reason':'external certified predecessor mismatch'}
     finally:stale.close()
    elif op=='head':val=head(store.ledger)
    else:raise ValueError('unknown operation')
    send({'ok':True,'result':val})
   except (ValueError,KeyError,TypeError,OSError,sqlite3.Error) as e:send({'ok':False,'type':type(e).__name__,'error':str(e)[:130]})
 finally:
  if db:db.close()
  if store:store.close()
if __name__=='__main__':main()
