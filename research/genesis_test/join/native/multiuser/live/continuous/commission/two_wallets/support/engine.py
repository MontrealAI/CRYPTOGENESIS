"""Valueless TEST observer. Trust comes from a pinned profile and signed checkpoints."""
import hashlib
import os
from pathlib import Path
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from cryptogenesis import browser_access, codec, crypto, history, submission, wallet, wallet_network
from cryptogenesis.peer_tls import Credentials, PeerClient, certificate_pin, read_topology
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger


class Stale(ValueError):
    pass


class NoPeer(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(obj):
    return sha(codec.canonical(obj))


def readonly(*args, **kwargs):
    raise RuntimeError('observer cannot sign or generate keys')


def keyless():
    StandardCrypto.sign = crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = readonly


def private(path):
    info = path.lstat()
    require(path.is_absolute() and path.resolve()==path and path.is_dir() and
            info.st_uid==os.getuid() and not info.st_mode & 0o077, 'private absolute directory required')


def data(path,limit=codec.MAX_BYTES):
    if not path.exists():
        raise FileNotFoundError('evidence absent')
    require(not path.is_symlink() and path.is_file() and path.stat().st_size<=limit,'missing or oversized evidence')
    with path.open('rb') as f:
        raw=f.read(limit+1)
    require(len(raw)<=limit,'limit')
    return raw


def read(path):
    return codec.loads(data(path))


class Peers:
    """Outbound mutual TLS, with an independently agreed topology and an enrolled observer leaf."""
    def __init__(self,directory,pin,chain):
        private(directory)
        topo=read_topology(directory/'topology.json',pin,chain)
        leaf=directory/'observer.pem'
        key=directory/'observer-key.pem'
        require(certificate_pin(leaf) in topo.observer_pins,'observer enrollment')
        require(not key.is_symlink() and key.stat().st_uid==os.getuid() and
                not key.stat().st_mode & 0o077,'private transport key')
        self.topology=pin
        self.client=PeerClient(Credentials(directory/'ca.pem',leaf,key))
        self.members=topo.endpoints
        self.health={}
        self.received=0
        self.checked=0
        self.probed=None

    def fetch(self,h,budget,expected):
        key=(h,digest(expected))
        if key==self.probed and time.monotonic()-self.probed_at<300:
            return expected
        self.probed=None
        def request(pair):
            name,remote=pair
            return name,self.client.fetch(remote,f'/certified/{h}',round_budget=budget)
        chosen=None
        self.health={}
        with ThreadPoolExecutor(min(6,len(self.members))) as pool:
            for name,obj in pool.map(request,self.members.items()):
                self.health[name]='no response'
                if obj is None:
                    continue
                self.received+=len(codec.canonical(obj))
                # Require the same sealed evidence as the operator-approved publication.
                if obj!=expected:
                    self.checked=int(time.time())
                    self.health[name]='conflict'
                    raise ValueError('conflicting peer evidence')
                self.health[name]='matched'
                chosen=obj
        self.checked=int(time.time())
        if chosen is None:
            raise NoPeer('no matching peer response')
        self.probed=key
        self.probed_at=time.monotonic()
        return chosen


def connect(path,create=False):
    if not create:
        require(path.is_file() and not path.is_symlink(),'missing observer state')
    db=sqlite3.connect(path)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA synchronous=FULL')
    if create:
        db.executescript('''
            CREATE TABLE config(slot INTEGER PRIMARY KEY CHECK(slot=1), identity BLOB, head BLOB, watch BLOB);
            CREATE TABLE blocks(height INTEGER PRIMARY KEY, cp BLOB, seal BLOB);
            PRAGMA user_version=2;
        ''')
    require(db.execute('PRAGMA user_version').fetchone()==(2,), 'incompatible observer version')
    return db


def scope(profile,pin):
    require(wallet_network.inspect_profile(profile,pin)=='research','wrong network profile')
    g=profile['genesis']
    chain=StandardNativeLedger(g,StandardCrypto())
    require(browser_access.test_network(chain) and 'founder_authority' not in g and
        g['native_asset']==dict(symbol='TEST',decimals=0) and profile['minimum_height']==1 and
        g['validator_membership']=='fixed-cardinality-replacement-v1' and
        len(g['validators'])==len(g['governors'])==4,'four-seat TEST only')
    return chain


class Node:
    def __init__(self,db,identity,watch=None):
        self.db=db
        self.identity=dict(identity)
        profile=identity['profile']
        self.chain=scope(profile,identity['pin'])
        self.policy=profile['witness_policy']
        self.pin=profile['witness_pin']
        self.seen={}
        self.recent=[]
        self.moves={}
        self.watch=watch
        self.anchor=None
        self.last=None
        self.head=None
        self.nbytes=0

    @classmethod
    def load(cls,db):
        ident,raw,pending=db.execute('SELECT identity,head,watch FROM config WHERE slot=1').fetchone()
        node=cls(db,codec.loads(ident),codec.loads(pending))
        head=codec.loads(raw)
        tip,keys=node.authenticate(head,archived=True)
        history._observes_history(keys)(node.chain,None)
        for h,cp,seal in db.execute('SELECT height,cp,seal FROM blocks ORDER BY height'):
            node.advance(h,codec.loads(cp),codec.loads(seal),keys)
        node.finish(head,tip)
        return node

    def authenticate(self,bundle,*,archived):
        at=bundle['statement']['issued_at'] if archived else int(time.time())
        return history.authenticate(self.policy,self.pin,bundle,at_unix=at,
            previous=self.anchor,minimum_height=1)

    def advance(self,h,cp,seal,keys):
        require(h==self.chain.height+1,'gap')
        if h==1:
            require(digest(cp)==self.identity['first'],'wrong first checkpoint')
        anchor,_=history.authenticate(self.policy,self.pin,cp,at_unix=cp['statement']['issued_at'],
                previous=self.last,minimum_height=h)
        chain=verify_certified(self.chain,seal,witness_keys=keys)
        require(anchor['height']==chain.height==h and chain.tip==anchor['block_id'] and
                chain.state_commitment()==anchor['state_root'],'seal and witness disagree')
        # Only the verified pre-state can attribute a counted vote. A block
        # authorizing a replacement cannot be the entrant's first duty.
        pre=set(seal['precommits']['signatures'])
        cert=set(seal['native_block']['certificate'])
        prior=self.chain.state
        require(not set(prior['retired_validators']) & (pre|cert),'retired vote')
        for seat in pre & cert:
            move=self.moves.get(seat)
            if move and move['first_vote'] is None:
                require(move['policy']==digest(prior['validators'][seat]),'changed entrant policy')
                move['first_vote']=h
        actions=[]
        for item in seal['native_block']['body']['transactions']:
            tx=submission.transaction_id(item)
            require(tx not in self.seen,'duplicate settlement')
            self.seen[tx]=h
            body=item['body']
            entry=dict(kind=body['kind'],tx=tx)
            if body['kind']=='transfer':
                entry.update(amount=body['payload']['amount'],fee=body['payload'].get('fee',0))
            if body['kind']=='replace_validator':
                p=body['payload']
                entry.update(outgoing=p['outgoing'],incoming=p['incoming'])
                self.moves[p['incoming']]=dict(incoming=p['incoming'],outgoing=p['outgoing'],
                    policy=digest(p['policy']),authorized=h,transaction=tx,first_vote=None,
                    request=digest(dict(body=body,approvals=item['approvals'])))
            if len(actions)<4:
                actions.append(entry)
        self.recent=(self.recent+[dict(height=h,items=actions)])[-6:]
        self.chain,self.last=chain,anchor

    def finish(self,head,tip):
        require(self.chain.height==tip['height'] and self.chain.tip==tip['block_id'] and
                self.chain.state_commitment()==tip['state_root'] and
                self.last['issued_at']<=tip['issued_at'],'terminal commitment')
        self.head,self.anchor=head,tip

    def sync(self,feed,*,expected=None,peers=None,progress=None,observations=(),fetch=read,before_commit=None):
        archive=self.identity['archive']
        enrolled=self.identity.get('peer')
        if enrolled is not None:
            require(peers is not None and peers.topology==enrolled,'original peer topology required')
        binding=peers is not None and enrolled is None
        head=fetch(feed/'head.json')
        if expected is not None:
            require(digest(head)==expected,'wrong checkpoint pin')
        if archive:
            require(digest(head)==self.identity['origin'] and peers is None,'archive is immutable')
        tip,keys=self.authenticate(head,archived=True)
        if not archive:
            if head['statement']['valid_until']<=int(time.time()):
                raise Stale('expired signed checkpoint')
            self.authenticate(head,archived=False)
        require(fetch(feed/'profile.json')==self.identity['profile'],'changed profile')
        if self.chain.height:
            require(fetch(feed/'1.json')==codec.loads(self.db.execute(
                'SELECT cp FROM blocks WHERE height=1').fetchone()[0]),'changed first checkpoint')
            h=self.chain.height
            cp,seal=self.db.execute('SELECT cp,seal FROM blocks WHERE height=?',(h,)).fetchone()
            require(codec.canonical(fetch(feed/f'{h}.json'))==cp and
                    codec.canonical(fetch(feed/f'seal-{h}.json'))==seal,'retained boundary changed')
        else:
            history._observes_history(keys)(self.chain,None)
        # Check a peer even when the witness renewed the same tip. Never
        # accept a new binding until actual certified bytes have matched.
        if peers and self.chain.height and tip['height']==self.chain.height:
            peers.fetch(h,self.chain.round_envelope_budget,codec.loads(seal))
        def compare():
            if before_commit:
                before_commit()
            for height,a in observations:
                row=self.db.execute('SELECT cp FROM blocks WHERE height=?',(height,)).fetchone()
                require(row is not None,'missing common prefix')
                b=codec.loads(row[0])['statement']
                require((a['block_id'],a['state_root'])==(b['block_id'],b['state_root']),
                        'conflicting historical commitment')
        if self.head==head and not binding:
            compare()
            require(head==fetch(feed/'head.json'),'head changed during peer check')
            if not archive:
                self.authenticate(head,archived=False)
            return
        # Callers discard this object on any exception. No partial checkpoint is published.
        with self.db:
            for h in range(self.chain.height+1,tip['height']+1):
                if progress:
                    progress(h-1,tip['height'])
                cp=fetch(feed/f'{h}.json')
                seal=fetch(feed/f'seal-{h}.json')
                if peers:
                    seal=peers.fetch(h,self.chain.round_envelope_budget,seal)
                self.advance(h,cp,seal,keys)
                raw=codec.canonical(seal)
                self.nbytes+=len(raw)
                self.db.execute('INSERT INTO blocks VALUES (?,?,?)',(h,codec.canonical(cp),raw))
            require(head==fetch(feed/'head.json'),'head changed during sync')
            if not archive:
                self.authenticate(head,archived=False)
            compare()
            self.finish(head,tip)
            if binding:
                self.identity['peer']=peers.topology
            self.db.execute('INSERT OR REPLACE INTO config VALUES (1,?,?,?)',
                tuple(map(codec.canonical,(self.identity,head,self.watch))))

    def floor(self):
        fields=dict(profile=self.identity['pin'],first=self.identity['first'],head=digest(self.head),
                           watch=self.watch,archive=self.identity['archive'],chain=self.chain.chain_id)
        # Preserve the exact recovery pin for existing unbound v2 volumes.
        if 'peer' in self.identity:
            fields['peer']=self.identity['peer']
        if 'discovery' in self.identity:
            fields['discovery']=self.identity['discovery']
        return digest(fields)

    def report(self):
        chain=self.chain
        state=chain.state
        return dict(handover=list(self.moves.values())[-1:] or [],peer_required='peer' in self.identity,recent=self.recent,
                    first=self.identity['first'],chain=chain.chain_id,height=chain.height,block=chain.tip,root=chain.state_commitment(),
                    checkpoint=digest(self.head),expires=self.head['statement']['valid_until'],floor=self.floor(),
                    eligible=sorted(state['validators']),retired=sorted(state['retired_validators']),
                    epoch=state['epoch'],archive=self.identity['archive'],signing=False,watch=self.watch,
                    included=self.seen.get(self.watch),payload_bytes=self.nbytes)

    def receipt(self,txid):
        h=self.seen.get(txid)
        require(h,'transaction not verified')
        cp,seal=self.db.execute('SELECT cp,seal FROM blocks WHERE height=?',(h,)).fetchone()
        block=codec.loads(seal)['native_block']
        return codec.canonical(dict(certificate=block['certificate'],packet=dict(
            schema=submission.SETTLEMENT_SCHEMA,id=txid,blocks=[block['body']],checkpoint=codec.loads(cp))))


def migrate(node,old,old_sha,pending,txid):
    # Import only the public native observer journal, never signer or relay databases.
    private(old)
    path=old/'certificates.sqlite3'
    require(sha(data(path,256*1024**2))==old_sha,'journal pin')
    require(not any(old.glob('certificates.sqlite3-*')),'stop and checkpoint the old observer first')
    db=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        require(db.execute('PRAGMA user_version').fetchone()==(0,) and
                db.execute('SELECT slot,id FROM chain').fetchall()==[(1,node.chain.chain_id)],'old chain')
        rows=db.execute('SELECT height,tip,seal FROM proofs ORDER BY height')
        chain=scope(node.identity['profile'],node.identity['pin'])
        for h,tip,raw in rows:
            require(h==chain.height+1,'incomplete or quarantined journal')
            chain=verify_certified(chain,codec.loads(raw))
            require(chain.tip==tip,'journal tip')
        require(chain.height==node.chain.height and chain.tip==node.chain.tip and
            chain.state_commitment()==node.chain.state_commitment(),'migration requires exact same state')
        item=read(pending)
        require(item['body']['kind']=='transfer' and submission.transaction_id(item)==txid
                and node.watch==txid and txid not in node.seen,'pending identity')
        chain.prepare_block([item])
    finally:
        db.close()


def validate_archive(directory):
    """Independently match round certificates, native archive, economic effects and proof responses."""
    from cryptogenesis import archive
    pins=read(directory/'pins.json')
    profile=read(directory/'profile.json')
    identity=dict(profile=profile,pin=pins['profile'],first=pins['first'],archive=True,origin=pins['head'])
    db=connect(':memory:',True)
    node=Node(db,identity,pins['before'])
    node.sync(directory,expected=pins['head'])
    require(node.chain.chain_id==pins['chain'],'wrong chain')
    path=directory/'history.jsonl'
    require(sha(data(path,64*1024**2))==pins['history'],'archive hash')
    replay=archive.verify_archive(path,expected_chain_id=node.chain.chain_id,
        expected_tip=node.chain.tip,crypto=StandardCrypto())
    require(replay.state_commitment()==node.chain.state_commitment(),'ledger replay')
    rows=path.read_bytes().splitlines()
    require(len(rows)==node.chain.height+2,'history size')
    balances={k:v['balance'] for k,v in profile['genesis']['accounts'].items()}
    old,new,joined=(pins[k] for k in ('outgoing','incoming','returning'))
    duties,changes={},[]
    for h,raw in db.execute('SELECT height,seal FROM blocks ORDER BY height'):
        s=codec.loads(raw)
        block=s['native_block']
        require(codec.canonical(block)==rows[h],'history and native block')
        votes,cert=set(s['precommits']['signatures']),set(block['certificate'])
        duties[h]=votes & cert
        if changes:
            require(old not in votes|cert,'retired signer')
        for item in block['body']['transactions']:
            tx=item['body']
            p=tx['payload']
            if tx['kind']=='replace_validator':
                require(p['outgoing']==old and p['incoming']==new and old in duties[h] and
                    sha(codec.canonical(p['policy'])+b'\n')==pins['entrant'] and
                    submission.transaction_id(item)==pins['change'],'replacement')
                changes.append(h)
            else:
                require(tx['kind']=='transfer' and p['fee']==9 and 'fee_sponsor' not in p,'payment')
                balances[tx['actor']]-=p['amount']+p['fee']
                balances[p['to']]+=p['amount']
                balances[profile['genesis']['native_fees']['collector']]+=p['fee']
    before,after=node.seen[pins['before']],node.seen[pins['after']]
    require(len(changes)==1 and before<changes[0]<after and old in duties[before] and
            new in duties[after] and old in node.chain.state['retired_validators'],'authority')
    a,b,c=pins['duty_heights']
    require(a<b<c and joined in duties[a]&duties[c] and joined not in duties[b],'duty sequence')
    for name in ('before','change','after'):
        require(node.receipt(pins[name])==data(directory/(name+'.json')),'receipt mismatch')
    require(balances=={k:v['balance'] for k,v in replay.state['accounts'].items()}
            and sum(balances.values())==10000,'TEST settlement')
    db.close()
    return node.report(),balances
