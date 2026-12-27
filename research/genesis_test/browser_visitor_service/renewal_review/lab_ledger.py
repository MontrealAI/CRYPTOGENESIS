"""Disposable seven-block local qualification only. No signing input from real accounts."""
import hashlib, json, os, sys, secrets, time, threading, zipfile, tempfile
from pathlib import Path

RUNTIME=Path(os.environ["FIXTURE_RUNTIME"]).resolve(strict=True)
def require(cond,msg):
    if not cond:
        raise ValueError(msg)
def sha(b):
    return hashlib.sha256(b).hexdigest()
manifest={'runtime/'+p.relative_to(RUNTIME).as_posix():sha(p.read_bytes()) for p in RUNTIME.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
require(sha(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode())=='28127a09e839495dc194dc3f56b635df5aae52c7eeab5077d8125891ec00aa72','Runtime digest mismatch')
# This archive has namespace packages without explicit directory records, so
# extract into a private, self-cleaning directory after full runtime pinning.
_temp=tempfile.TemporaryDirectory(prefix='disposable-wallet-core-')
CORE=Path(_temp.name)
with zipfile.ZipFile(RUNTIME/'core.zip') as archive:
    archive.extractall(CORE)
    for f in archive.infolist():
        if not f.is_dir():
            require((CORE/f.filename).read_bytes()==archive.read(f),'Core differs from pinned archive')
sys.dont_write_bytecode=True
os.environ.setdefault('CRYPTOGENESIS_BUNDLED_LIBCRYPTO','/usr/lib/x86_64-linux-gnu/libcrypto.so.3')
sys.path[0:0]=[str(CORE),str(RUNTIME)]
import port
from port import c, ledger, history, wallet, canonical
from qualification.wallet_journey import SealingFixture
require(Path(port.__file__).resolve()==RUNTIME.resolve()/'port.py' and Path(ledger.__file__).resolve().is_relative_to(CORE),'Unpinned module')

def fresh():
    return wallet.new_keys(c, ledger.PQ_ONLY_ALGORITHMS)
def name(policy):
    return 'wallet-'+port.digest(policy)[:40]
def signed(keys,body,proof=None):
    return ledger.envelope(body,wallet.sign_message(c,keys,ledger.tx_message(body)),proof)
def wire(record):
    return canonical(record,max_bytes=ledger.EXPANDED_TEST_ROUND_BYTES).decode()
def readback(payload,pins,txid):
    return port.payment_receipt(payload,pins,txid)

class Lab:
    def __init__(self):
        self._lock=threading.RLock()
        funds={'demo-a':100,'demo-b':100,'fees':0,'sponsor':9799,'demo-dest':1}
        roles=tuple('lab-validator-'+str(n) for n in range(4))
        votes={role:fresh() for role in roles}
        accounts={n:fresh() for n in funds}
        g=ledger.make_genesis(
            {n:dict(balance=b,policy=port.policy(accounts[n])) for n,b in funds.items()},
            {n:port.policy(votes[n]) for n in roles},
            name='Disposable LIGHT test '+secrets.token_hex(12), pq_only=True,
            validator_replacement=True,validator_capacity=ledger.EXPANDED_TEST_PROFILE,
            native_rounds=True,sustained_rounds=True,
            governors={'lab-governor-'+str(n):port.policy(fresh()) for n in range(4)},
            native_asset=dict(symbol='TEST',decimals=0),
            native_fees=dict(collector='fees',transfer=9,registration=14))
        initial=port.StandardNativeLedger(g,c)
        self.chain=initial.chain_id
        self._work=SealingFixture(initial,roles,votes)
        self._witnesses={'lab-witness-'+str(n):fresh() for n in range(3)}
        wp=dict(schema=history.POLICY,chain_id=self.chain,version=1,witness_threshold=2,
            minimum_height=1,maximum_age_seconds=3600,witnesses={n:dict(threshold=2,keys=port.policy(k)['keys']) for n,k in self._witnesses.items()})
        self._profile=dict(genesis=g,chain=self.chain,policy=wp,pin=history.policy_digest(wp))
        history.require_dual_family_witnesses(wp)
        history._observes_history(history.validate_policy(wp,self._profile['pin'],c))(initial,None)
        self._checkpoints=[]
        self._receipts=[]
        self._sponsor=accounts['sponsor']
        self.visitor=None
        for actor,other in [('demo-a','demo-b'),('demo-b','demo-a')]:
            self._include(signed(accounts[actor],self.head.transaction('transfer',actor,dict(to=other,fee=9,amount=7))))
        demo=[]
        for _ in range(2):
            k=fresh()
            p=port.policy(k)
            demo.append((name(p),k))
            body=self._registration(p,100)
            self._include(signed(self._sponsor,body,wallet.sign_message(c,k,ledger.proof_message(body))))
        self.recipient=demo[0][0]
        actor,k=demo[1]
        self._include(signed(k,self.head.transaction('transfer',actor,dict(to=self.recipient,fee=9,amount=7))))
        self._setpins()
        require(self.history()['rows'][-1]['accounts']['sponsor']==[9571,2],'Bad sponsor balance')
    @property
    def head(self):
        return self._work.ledger
    def _setpins(self):
        self.pins=dict(chain=self.chain,height=5,tip=self.head.tip,pin=self._profile['pin'],head=port.digest(self._checkpoints[4]))
        self.floor=dict(self.pins)
    def _registration(self,policy,amount):
        return self.head.transaction('sponsor_account','sponsor',dict(account=name(policy),amount=amount,fee=14,policy=policy),valid_for=12)
    def _checkpoint(self):
        h=self.head
        wp,pin=self._profile['policy'],self._profile['pin']
        now=int(time.time())
        statement=dict(schema=history.STATEMENT,chain_id=h.chain_id,policy_digest=pin,policy_version=1,height=h.height,
            block_id=h.tip,state_root=h.state_commitment(),issued_at=now,valid_until=now+1800)
        cp=history.assemble([history._sign(n,k,statement,wp,c) for n,k in list(self._witnesses.items())[:2]])
        anchor,keys=history.authenticate(wp,pin,cp,at_unix=int(time.time()),minimum_height=h.height,backend=c)
        history._observes_history(keys,anchor)(h,self._work.seals[-1]['native_block'])
        return cp
    def _settlements(self,cp):
        block=self._work.seals[-1]['native_block']
        body=block['body']
        return [dict(packet=port.submission.browser_settlement(self.head,cp,lambda h:body,
            port.transaction_id(item),self.head.height,at_unix=cp['statement']['issued_at']),
            certificate=block['certificate']) for item in body['transactions']]
    def _include(self,item):
        self._work.include(item)
        self._checkpoints.append(self._checkpoint())
        self._receipts.append(self._settlements(self._checkpoints[-1]))
        require(sum(a['balance'] for a in self.head.state['accounts'].values())==10000,'Supply differs')
        return port.transaction_id(item)
    def renew(self):
        with self._lock:
            require(self.head.height==5,'H5 renewal only')
            old=self._checkpoints[-1]['statement']
            while int(time.time())<=old['issued_at']:
                time.sleep(.05)
            cp=self._checkpoint()
            history.authenticate(self._profile['policy'],self._profile['pin'],cp,at_unix=int(time.time()),previous=history.retained_anchor(old),backend=c)
            self._receipts[-1]=self._settlements(cp)
            self._checkpoints[-1]=cp
            self._setpins()
            return dict(self.pins)
    def _payload(self):
        return dict(profile=wire(self._profile),seals=list(map(wire,self._work.seals)),checkpoints=list(map(wire,self._checkpoints)),receipts=list(map(wire,self._receipts)))
    def payload(self):
        with self._lock:
            return self._payload()
    def reader_pins(self):
        with self._lock:
            return dict(self.pins,height=self.head.height,tip=self.head.tip,head=port.digest(self._checkpoints[-1]))
    def history(self):
        with self._lock:
            payload=self._payload()
            replay=port.replay(port.decode_parts(payload),False)
            require(replay['tip']==self.head.tip,'Tip mismatch')
            return dict(payload=payload,rows=replay['rows'])
    def grant(self,item):
        with self._lock:
            require(self.head.height==5 and self.visitor is None,'Grant already consumed')
            require(type(item) is dict and set(item)=={'body','proof'},'Unexpected grant fields')
            body,proof=item['body'],item['proof']
            policy=body['payload']['policy']
            require(canonical(body)==canonical(self._registration(policy,25)),'Grant scope mismatch')
            require(set(policy['keys'])==set(ledger.PQ_ONLY_ALGORITHMS) and policy['threshold']==2,'Wrong grant suites')
            h=self.head
            state=h.state
            h._policy(policy,state['retired_families'],expected_version=1,admitted=h._admitted_algorithms(state))
            h._ensure_distinct_keys(state,policy)
            h._authorize(policy,proof,ledger.proof_message(body),state['retired_families'],all_keys=True)
            txid=self._include(signed(self._sponsor,body,proof))
            self.visitor=name(policy)
            return txid
    def pay(self,signed_wire):
        with self._lock:
            require(self.head.height==6 and self.visitor,'Not awaiting payment')
            item=port.loads(signed_wire)
            require(wire(item)==signed_wire,'Noncanonical envelope')
            body=item['body']
            expected=self.head.transaction('transfer',self.visitor,dict(to=self.recipient,fee=9,amount=body['payload']['amount']))
            require(canonical(expected)==canonical(body),'Payment scope mismatch')
            return self._include(item)
    def payment(self,txid):
        with self._lock:
            return readback(self._payload(),dict(self.pins),txid)
