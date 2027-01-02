"""Adapter for ephemeral, no-socket TEST runs. All authorization remains in the selected TEST ledger."""
from pathlib import Path
import os,sys,hashlib,json,fcntl
FOLDER=Path(__file__).resolve().parent
BASE=FOLDER.parent/'base'
PROFILES={'historical-study': BASE/'protocol', 'successor': FOLDER.parent/'native'}
PROFILE=sys.argv[1]
assert __debug__ and PROFILE in PROFILES
sys.path[0:0]=[str(PROFILES[PROFILE]),str(BASE/'protocol')]
import rehearse
assert Path(rehearse.__file__).resolve()==PROFILES[PROFILE]/'rehearse.py'
from rehearse import *
from cryptogenesis import node,archive,wallet

def need(ok,reason):
    if not ok: raise ValueError(reason)

def signed_pair(keys,c,data):
    return wallet.sign_message(c,keys,data)
def public(keys):
    return L.make_policy(keys.values())

# A Store indexes body.height, while a Potential packet nests body in block.
# Persist witnesses as an additional top-level member in the Store's flat envelope.
# Exactly one reversible rearrangement. No substitution of vote, quorum or lock rules.
class Framed(Potential):
    def commit(self,flat):
        L._object(flat,{'body','certificate','witnesses'})
        return super().commit(dict(block=dict(body=flat['body'],certificate=flat['certificate']),
                                   witnesses=flat['witnesses']))

class Peer(node.Store):
    _ledger_type=Framed
    def __init__(self,directory,seal,**kw):
        self.opening=deepcopy(seal)
        super().__init__(directory,seal,**kw)
    def export(self):
        # Never expose a bare, unsigned native Genesis as a restorable export.
        d=super().export()
        return dict(format='field.test.v1',seal=self.opening,frames=d['blocks'])
    def witness(self,person,keys,certified):
        need(person in WS,'not a witness')
        L._object(certified,{'body','certificate'})
        b=certified['body']
        # Validate both the proposal and its full validator quorum on a discarded fork.
        # The real commit path below still requires the separate witness quorum.
        trial=self.ledger.fork()
        L.Ledger.commit(trial,certified)
        pin=checkpoint(b)
        need(trial.tip==pin['id'] and trial.state_commitment()==pin['root'],'provisional mismatch')
        self.db.execute('CREATE TABLE IF NOT EXISTS field_locks(height INTEGER PRIMARY KEY, id TEXT, data TEXT)')
        prior=self.db.execute('SELECT id,data FROM field_locks WHERE height=?',(pin['height'],)).fetchone()
        data=message('checkpoint',pin)
        if prior:
            need(prior[0]==pin['id'],'witness already locked')
            pair=loads(prior[1])
            self.ledger._authorize(self.ledger.public[person],pair,data,self.ledger.state['retired_families'],all_keys=True)
            return pair
        sig=signed_pair(keys,self.crypto,data)
        # A single autocommit INSERT under the exclusive store lock. SQLite synchronous FULL inherited.
        self.db.execute('INSERT INTO field_locks VALUES (?,?,?)',(pin['height'],pin['id'],canonical(sig).decode()))
        return sig

def status(l):
    s=l.state
    b={k:v['balance'] for k,v in s['accounts'].items()}
    m=s['potential']
    return dict(origin=l.chain_id,head=l.tip,height=l.height,root=l.state_commitment(),
                owners=b,created=sum(m['issued'].values()),reserved=sum(m['reserved'].values()),
                escrow=sum(m['escrow'].values()),destroyed=m['destroyed'])

def head(l):
    return dict(schema=1,chain_id=l.chain_id,height=l.height,block_id=l.tip)
def archive_pin(path,n):
    return dict(digest=hashlib.sha256(Path(path).read_bytes()).hexdigest(),height=n,size=Path(path).stat().st_size)
def open_archive(c,path,checkpoint0,tip,pin=None,observe=None):
    return archive.verify_archive(Path(path),expected_chain_id=checkpoint0['chain_id'],
        expected_tip=tip,checkpoint=checkpoint0,crypto=c,ledger_type=Framed,
        snapshot=archive.ArchivePin(**pin) if pin is not None else None,observe_state=observe)

# Each member is a different OS process with a separate, disposable TEST identity.
# A restart uses the same anonymous descriptor, available only for this rehearsal.
# The common supervising account can access every descriptor. No independent custody.
def disposable(fd,c):
    if not os.fstat(fd).st_size:
        keys=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS)
        raw=canonical(wallet.wallet_document(keys))
        need(os.write(fd,raw)==len(raw),'incomplete disposable wallet')
        fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
    need(fcntl.fcntl(fd,getattr(fcntl,'F_GET_SEALS',1034))&8,'wallet storage not sealed')
    return wallet.validate_wallet(loads(os.pread(fd,os.fstat(fd).st_size,0)),c)

class Worker:
    def __init__(self,person,root,fd):
        self.name=person
        self.root=Path(root)/person
        self.stop=self.root/'STOP'
        self.root.mkdir(mode=0o700,exist_ok=True)
        self.c=crypto()
        self.keys=disposable(fd,self.c) if fd>=0 else None
        self.peer=None
    def call(self,op,x):
        n=self.name
        if self.stop.exists() and op in ('endorse','act','vote','witness','pay'):
            raise ValueError('signing stopped')
        if op=='policy':return public(self.keys)
        if op=='endorse':
            g=x['genesis']
            pub={**{r:v['policy'] for r,v in g['accounts'].items()},**g['validators'],**x['roles']}
            need(pub[n]==public(self.keys) and canonical(x)==canonical(instrument(pub)),'opening refused')
            return signed_pair(self.keys,self.c,message('seal',x))
        if op=='start':
            need(self.peer is None,'already started')
            signing=n in VS
            self.peer=Peer(self.root/'db',x,validator=n if signing else None,
                           keys=self.keys if signing else None,crypto=self.c)
            l=self.peer.ledger
            if self.keys: need(public(self.keys)==l.public[n],'wrong local member')
            need(self.peer.db.execute('PRAGMA integrity_check').fetchone()==('ok',),'integrity check failed')
            need(self.peer.db.execute('PRAGMA synchronous').fetchone()==(2,),'synchronous FULL required')
            return status(l)
        if op=='restore-observer':
            need(n=='ReadOnly' and self.keys is None and self.peer is None,'observation only')
            recovered=open_archive(self.c,**x['anchor'])
            self.peer=Peer(self.root/'observer',x['seal'],certified_base=recovered,crypto=self.c)
            return status(self.peer.ledger)
        p=self.peer
        l=p.ledger
        if op=='status':return status(l)
        if op=='exclusive':
            try:duplicate=Peer(self.root/'db',x,crypto=self.c)
            except BlockingIOError:return True
            duplicate.close()
            raise RuntimeError('a second Store obtained the same local lock')
        if op=='act':
            a=x['action'];ref=x['payload']['ref']
            need(ref in ('SEC','RISK'),'unexpected order')
            body=dict(reserve=(terms,BORDER),earn=(delivery,VERIFY),settle=(settle,EXEC))
            f,roles=body[a]
            need(n in roles and canonical(x)==canonical(reqbody(l,a,f(ref))),'unrecognized act')
            return signed_pair(self.keys,self.c,message('act',x))
        if op=='propose':return p.prepare_live_block([x])
        if op=='vote':return p.vote(x)
        if op=='pending':return p.pending_vote(x)
        if op=='witness':return p.witness(n,self.keys,x)
        if op=='commit':
            result=p.commit(x)
            return dict(state=status(p.ledger),prior=bool(result.get('already_committed')))
        if op=='stop':
            wallet.write_json(self.stop,{'head':head(l)})
            return True
        if op=='archive':
            record=p.export()
            archive.write_archive(Path(x),record['seal'],record['frames'],crypto=self.c,ledger_type=Framed)
            return archive_pin(x,l.height)
        if op=='pay':
            need(n in ('Supplier','Buyer'),'inactive payer')
            # Fixed instructions stand in for a customer's deliberate device-side confirmation.
            allowed={'first':('Supplier','Buyer',2300),'spare':('Supplier','Saver',179),
                     'save':('Buyer','Saver',300),'repay':('Buyer','Supplier',100)}
            actor,to,amount=allowed[x]
            need(actor==n,'payer differs')
            target=self.root/(x+'.intent')
            need(not target.exists(),'already authorized by this wallet')
            tx=l.transaction('transfer',n,dict(amount=amount,to=to))
            need(tx['payload']==dict(amount=amount,to=to,fee=1),'terms differ')
            item=L.envelope(tx,signed_pair(self.keys,self.c,L.tx_message(tx)))
            l.validate_proposal(l.prepare_block([item]))
            # Intent made durable before returning any signed instruction.
            wallet.write_json(target,dict(issued=head(l),intent=item))
            return item
        if op=='locate':
            anchor=dict(x['anchor'])
            intent=wallet.read_json(self.root/(x['id']+'.intent'))
            h=intent['issued'];found=[]
            need(h==anchor['checkpoint0'],'wrong wallet checkpoint')
            def look(tr,frame):
                if frame is not None and tr.height>h['height']:
                    if any(canonical(item)==canonical(intent['intent']) for item in frame['body']['transactions']):
                        found.append([tr.height,tr.tip,tr.state_commitment()])
            result=open_archive(self.c,**anchor,observe=look)
            need(len(found)==1,'no unique confirmed receipt')
            item=intent['intent']
            receipt=dict(account=n,origin=result.chain_id,transaction=digest('field.intent',item),
                         amount=item['body']['payload']['amount'],height=found[0][0],
                         block_id=found[0][1],root=found[0][2])
            target=self.root/(x['id']+'.receipt')
            if target.exists():need(wallet.read_json(target)==receipt,'receipt changed')
            else:wallet.write_json(target,receipt)
            return receipt
        if op=='probe':return status(open_archive(self.c,**x))
        raise ValueError('unsupported test operation')

def main():
    os.umask(0o077)
    actor=Worker(sys.argv[2],sys.argv[3],int(sys.argv[4]))
    for line in sys.stdin.buffer:
        operation,payload,crash=json.loads(line)
        if operation=='exit':break
        try:
            value=actor.call(operation,payload)
            if crash:os._exit(19)  # process terminated between durable storage and receipt
            response={'ok':value}
        except (ValueError,KeyError,TypeError) as exc:
            response={'refusal':type(exc).__name__+': '+str(exc)}
        print(json.dumps(response,separators=(',',':')),flush=True)
    if actor.peer:actor.peer.close()
if __name__=='__main__':main()
