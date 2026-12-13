"""Local TEST processes. The node has a liveness ticket, never a consensus key."""
import fcntl
import hmac
import os
import sqlite3
from types import SimpleNamespace

from common import (LIB, PHASES, ComponentCrypto, StandardNativeLedger, check,
                    c, encode, loads, ledger, pin, proposal, leader)
from cryptogenesis import wallet
from qualification.distributed_peer import signed_message
from qualification.unified_network import verify_certified
from qualification.unified_rules import Routes


def ticket(secret, anchor, tip):
    return hmac.digest(secret, encode([anchor,tip]), 'sha256').hex()


class Node:
    def __init__(self, index, root, secret):
        self.index, self.root, self.secret = index, root, secret
        self.chain = StandardNativeLedger(c.read(root/'genesis'),ComponentCrypto(LIB))
        self.db = sqlite3.connect(root/f'node-{index}.sqlite')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS seals(h INTEGER PRIMARY KEY, hash TEXT, tip TEXT)')
        for h, digest, tip in self.db.execute('SELECT * FROM seals ORDER BY h'):
            self.install(h,digest,replay=True)
            check(self.chain.tip == tip,'restart tip')
        self.pending = None

    def status(self):
        return [self.index,os.getpid(),self.chain.height,self.chain.tip]

    def install(self,h,digest,replay=False):
        check(h == self.chain.height+1, 'stale seal')
        seal = c.read(self.root/f'seal-{h}')
        check(pin(seal) == digest, 'seal mutation')
        child = verify_certified(self.chain,seal)
        if not replay:
            check(child.tip == self.pending,'unapproved head')
            with self.db:
                self.db.execute('INSERT INTO seals VALUES (?,?,?)',(h,digest,child.tip))
        self.chain, self.pending = child, None
        return self.status()

    def call(self, op, *args):
        if op=='prepare':
            h, = args
            item = c.read(self.root/f'intent-{h}')
            # Execute from local certified state, including the native state root.
            body = self.chain.prepare_block(item['body']['transactions'])
            rules = Routes(self.chain,[body],prepared_timeouts=True)
            check(body == item['body'] and rules.anchor == item['anchor']
                  and sorted(self.chain._state['validators']) == item['roles'],'candidate disagreement')
            self.pending = ledger.block_id(body)
            return [self.status(),ticket(self.secret,rules.anchor,self.pending)]
        if op=='install':
            return self.install(*args)
        check(op=='status','unsupported node command')
        return self.status()


class Journal:
    def __init__(self, root, role, keys):
        self.role, self.keys = role, keys
        self.path = root/(role+'.sqlite')
        self.guard = open(root/(role+'.lock'),'xb')
        fcntl.flock(self.guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.open(True)

    def open(self, fresh=False):
        if not fresh:
            self.db.close()
        check(self.path.is_file() != fresh and not self.path.is_symlink(), 'journal state')
        self.db = sqlite3.connect(self.path)
        self.db.execute('PRAGMA synchronous=FULL')
        if fresh:
            with self.db:
                self.db.execute('CREATE TABLE decisions(h INTEGER, phase INTEGER, tip TEXT, sig BLOB, PRIMARY KEY(h,phase))')
                self.db.execute('CREATE TABLE absent(h INTEGER PRIMARY KEY, tip TEXT, proof TEXT)')
                self.db.execute('CREATE TABLE binding(id INTEGER PRIMARY KEY, digest TEXT)')
                self.db.execute('CREATE TABLE approvals(parent TEXT, purpose TEXT, alg TEXT, body TEXT, sig TEXT, PRIMARY KEY(parent,purpose,alg))')
        else:
            check(self.db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'journal integrity')
            check(self.db.execute('SELECT * FROM binding').fetchall()==[(1,self.bound)],'lost binding')
            check(self.inventory() == self.saved, 'reconnect journal mismatch')

    def bind(self,digest):
        self.bound = digest
        with self.db:
            self.db.execute('INSERT INTO binding VALUES (1,?)',(digest,))

    def inventory(self):
        return [[h,phase,tip,pin(loads(sig))] for h,phase,tip,sig in self.db.execute(
            'SELECT * FROM decisions ORDER BY h,phase')]

    def decide(self,h,kind,tip,sign):
        phase = PHASES.index(kind)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            check(not self.db.execute('SELECT 1 FROM absent WHERE h>=?',(h,)).fetchone(),'missed round closed')
            latest = self.db.execute('SELECT h,phase,tip,sig FROM decisions ORDER BY h DESC,phase DESC LIMIT 1').fetchone()
            if latest:
                height,last,previous,raw = latest
                check(h>=height and (h!=height or tip==previous), 'stale or conflicting request')
                if h==height:
                    check(phase>=last,'stale phase')
                    if phase==last:
                        return loads(raw)
                    check(phase==last+1,'missing phase')
                else:
                    check(last==3 and phase<=1,'unfinished parent')
            else:
                check(phase<=1,'missing prevote')
            pair = sign()
            self.db.execute('INSERT INTO decisions VALUES (?,?,?,?)',(h,phase,tip,encode(pair)))
        return pair


class Signer:
    def __init__(self,index,root,roles):
        self.crypto = ComponentCrypto(LIB)
        self.index,self.root = index,root
        self.books = {r:Journal(root,r,wallet.new_keys(self.crypto,ledger.PQ_ONLY_ALGORITHMS))
                      for r in roles}
        self.keys = {r:ledger.make_policy(b.keys.values()) for r,b in self.books.items()}
        self.bound = False
        self.chain_id = None

    def approve(self,role,alg,text):
        # Setup-only, purpose-separated committee admission, never an arbitrary signing RPC.
        check(not self.bound,'setup closed')
        domain,raw = text.split('\0',1)
        purpose = domain.split('/')[-1]
        check(domain == 'SOVEREIGN/dynamic-native-roster/v1/'+purpose
              and purpose in ('possession','handoff'),'approval purpose')
        data = loads(raw)
        tx = data['transaction']
        change = tx['payload']['change']
        from cryptogenesis import native_committee_handoff as election, validator_registry_governance as registry
        check(tx['kind']==ledger.SOV_DYNAMIC_ROSTER_OPERATION and tx['actor']=='governance'
              and tx['policy_version']==data['epoch'] and encode(data).decode()==raw,'approval scope')
        if change['kind']==registry.REGISTER:
            check(purpose=='possession' and change['role']==role and
                  change['signing_policy']==self.keys[role],'registration role')
        elif change['kind']==election.ROTATE:
            check(change['members'][role]['policy']==self.keys[role],'handoff policy')
        else:
            check(change['kind']==election.COMMIT and purpose=='handoff','unexpected operation')
        if self.chain_id is None:
            self.chain_id = tx['chain_id']
        check(tx['chain_id']==self.chain_id,'cross-chain governance')
        b = self.books[role]
        with b.db:
            old = b.db.execute('SELECT body,sig FROM approvals WHERE parent=? AND purpose=? AND alg=?',
                               (data['parent'],purpose,alg)).fetchone()
            if old:
                check(old[0]==pin(text),'conflicting approval')
                return old[1]
            sig = self.crypto.sign(b.keys[alg],text.encode('ascii'))
            b.db.execute('INSERT INTO approvals VALUES (?,?,?,?,?)',(data['parent'],purpose,alg,pin(text),sig))
        return sig

    def bind(self,policies,routes,secrets,duties,chain):
        check(not self.bound and self.chain_id in (None,chain),'repeat binding')
        self.chain_id = chain
        self.policies,self.routes,self.secrets = policies,routes,secrets
        self.duties = {x[0]:x[1:] for x in duties}
        self.remaining = {r:[h for h,(_,_,members) in self.duties.items() if r in members]
                          for r in self.books}
        for r,b in self.books.items():
            check(policies[r]==self.keys[r] and routes[r][1]==self.index,'custody drift')
            b.bind(pin([chain,r,policies[r],routes[r],duties]))
        self.bound = True
        return [os.getpid(),sorted(self.books),pin(duties)]

    def verify(self, member, signatures, message):
        keys = self.policies[member]['keys']
        check(set(signatures)==set(keys)==set(ledger.PQ_ONLY_ALGORITHMS) and
              all(self.crypto.verify(a,keys[a],s,message) for a,s in signatures.items()), 'invalid proof')

    def sign(self,h,kind,tip,permits,prior,roles):
        check(self.bound and type(h) is int and h in self.duties and kind in PHASES,'unknown duty')
        anchor,expected,members = self.duties[h]
        check(tip==expected and anchor['height']==h,'unapproved commitment')
        proposer = leader(members,0,h)
        check(roles and len(roles)==len(set(roles)) and all(r in members and r in self.books
              and self.remaining[r][:1]==[h] for r in roles),'stale or foreign duty')
        for r in roles:
            node = str(self.routes[r][0])
            check(hmac.compare_digest(permits.get(node,''),ticket(bytes.fromhex(self.secrets[node]),anchor,tip)),
                  'no verifying node')
        rules = SimpleNamespace(anchor=anchor,body=lambda rnd,phase,t:dict(**anchor,round=rnd,phase=phase,proposal=t))
        if kind=='proposal':
            check(roles==[proposer] and not prior,'out of turn')
            message = signed_message(rules,proposal(proposer,tip))
        else:
            if kind=='prevote':
                check(set(prior)=={proposer},'wrong proposer')
                self.verify(proposer,prior[proposer],signed_message(rules,proposal(proposer,tip)))
            else:
                check(len(prior)==2*len(members)//3+1 and set(prior)<=set(members),'exact quorum required')
                phase = 'prevote' if kind=='precommit' else 'precommit'
                msg = signed_message(rules,dict(kind=phase,round=0,proposal=tip))
                for member,sig in prior.items():
                    self.verify(member,sig,msg)
            if kind=='application':
                body = c.read(self.root/f'intent-{h}')['body']
                check(ledger.block_id(body)==tip,'application substitution')
                message = ledger.block_message(body)
            else:
                message = signed_message(rules,dict(kind=kind,round=0,proposal=tip))
        result = {}
        for role in roles:
            b = self.books[role]
            if kind=='prevote' and role==proposer:
                check(b.db.execute('SELECT 1 FROM decisions WHERE h=? AND phase=0',(h,)).fetchone(),
                      'leader did not propose')
            result[role] = b.decide(h,kind,tip,lambda:wallet.sign_message(self.crypto,b.keys,message))
        return result

    def call(self,op,*args):
        if op=='public':
            return self.keys
        if op=='approve':
            return self.approve(*args)
        if op=='bind':
            return self.bind(*args)
        if op=='sign':
            return self.sign(*args)
        if op=='reopen':
            for b in self.books.values():
                b.saved = b.inventory()
                b.open()
            return self.call('inventory')
        if op=='inventory':
            return {r:b.inventory() for r,b in self.books.items()}
        if op=='catchup':
            h,role = args
            check(self.bound and self.remaining[role][:1]==[h],'stale catchup')
            anchor,tip,members = self.duties[h]
            # Independently authenticate the complete chain and exact approved
            # commitment before closing a missed duty. No new vote is produced.
            chain = StandardNativeLedger(c.read(self.root/'genesis'),ComponentCrypto(LIB))
            for k in range(1,h+1):
                seal=c.read(self.root/f'seal-{k}')
                chain=verify_certified(chain,seal)
            check(chain.tip==tip and chain.chain_id==self.chain_id and seal['anchor']==anchor
                  and role in members and seal['proposal']['validator']!=role
                  and all(role not in votes for votes in (seal['prevotes']['signatures'],
                      seal['precommits']['signatures'],seal['native_block']['certificate'])),'invalid missed duty')
            book=self.books[role]
            with book.db:
                book.db.execute('BEGIN IMMEDIATE')
                check(not book.db.execute('SELECT 1 FROM decisions WHERE h>=?',(h,)).fetchone(),'already voted')
                book.db.execute('INSERT INTO absent VALUES (?,?,?)',(h,tip,pin(seal)))
            self.remaining[role].pop(0)
            return list(book.db.execute('SELECT * FROM absent WHERE h=?',(h,)).fetchone())
        if op=='accepted':
            h,roles = args
            for r in roles:
                check(self.remaining[r][0]==h and self.books[r].db.execute(
                    'SELECT 1 FROM decisions WHERE h=? AND phase=3',(h,)).fetchone(),'premature advance')
                self.remaining[r].pop(0)
            return True
        raise ValueError('unsupported signer command')
