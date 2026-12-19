"""One-host TEST. Exercise the real governed ledger and durable native seal recovery."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import time
import shutil

from cryptogenesis import history, history_renewal, ledger, wallet, wallet_network
from qualification.live_admission import LiveNode, submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto, INTERRUPTED, verify_certified
from qualification.unified_rules import StandardNativeLedger
from engine import Node, connect, digest, read, require
from handover import step
from test_node import fail


class Interrupted(LiveNode):
    def _persist_seal(self,height,record):
        super()._persist_seal(height,record)
        if self.identity=='e' and height==2:
            os._exit(INTERRUPTED)


class Network(LiveNetwork):
    peer_type=Interrupted

    def stage_wallet(self,name,version,keys):
        # Reserve transport only. Standby generates its own key in place.
        if name!='e':
            super().stage_wallet(name,version,keys)


def exercise(root):
    c=StandardCrypto()
    roles=('a','b','c','d')
    governors=('g1','g2','g3','g4')
    accounts=('alice','bob','fees')
    ids={n:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS) for n in (*roles,*governors,*accounts)}
    def pub(n):
        return ledger.make_policy(ids[n].values())
    g=ledger.make_genesis({n:dict(balance=1000 if n=='alice' else 0,policy=pub(n)) for n in accounts},
        {n:pub(n) for n in roles},name='private TEST move',pq_only=True,validator_replacement=True,
        native_rounds=True,sustained_rounds=True,governors={n:pub(n) for n in governors},
        native_asset={'symbol':'TEST','decimals':0},native_fees={'collector':'fees','transfer':9,'registration':14})
    initial=StandardNativeLedger(g,c)
    policy,wkeys=history_renewal._fixture_policy(initial.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)
    profile=dict(schema=wallet_network.PROFILE,chain_id=initial.chain_id,genesis=g,
                 witness_policy=policy,witness_pin=history.policy_digest(policy),minimum_height=1)
    wallet.write_json(root/'profile.json',profile)
    path=root/'observer.sqlite'
    home=root/'roles/e'
    with Network(root/'roles',initial,{**{n:ids[n] for n in roles},'e':None},tls=True,governed=True) as net:
        def include(item,h,seats):
            if item:
                require(submit(net.root/'a',item,standard=True)['accepted'],'submission failed')
            seal=net.collect(h,seats)
            chain=net.ledger
            now=int(time.time())
            statement=dict(schema=history.STATEMENT,chain_id=chain.chain_id,policy_digest=profile['witness_pin'],
                policy_version=1,height=h,block_id=chain.tip,state_root=chain.state_commitment(),issued_at=now,valid_until=now+300)
            cp=history.assemble([history._sign(n,wkeys[n],statement,policy,c) for n in list(wkeys)[:2]])
            wallet.write_json(root/f'{h}.json',cp)
            wallet.write_json(root/f'seal-{h}.json',seal)
            wallet.write_json(root/'head.json',cp,replace=True)
            with closing(connect(path,h==1)) as db:
                node=Node(db,dict(profile=profile,pin=wallet_network.profile_pin(profile),
                     first=digest(cp),archive=False,discovery='local-test')) if h==1 else Node.load(db)
                node.sync(root)
            return seal
        def visit(action='inspect',approval=None):
            with closing(connect(path)) as db:
                return step(Node.load(db),home,action,approval)
        def payment():
            tx=net.ledger.transaction('transfer','alice',dict(to='bob',amount=7))
            return ledger.envelope(tx,wallet.sign_message(c,ids['alice'],ledger.tx_message(tx)))
        net.start(roles)
        include(payment(),1,roles)
        require(visit('prepare')['phase']=='prepared','preparation')
        fail('reusing existing standby',lambda:visit('prepare'),(FileExistsError,))
        replacement=net.ledger.transaction('replace_validator','governance',
            dict(outgoing='d',incoming='e',policy=read(home/'policy-public.json')))
        approvals={n:wallet.sign_message(c,ids[n],ledger.tx_message(replacement)) for n in governors[:3]}
        request=dict(body=replacement,approvals=approvals)
        wallet.write_json(home/'proposal.json',request)
        pin=visit()['proposal']
        fail('unconfirmed request',lambda:visit('prove','0'*64))
        require(visit('prove',pin)['phase']=='awaiting','possession')
        proof=read(home/('possession-'+pin+'.json'))['proof']
        item=ledger.envelope(replacement,proof=proof,approvals=approvals)
        net.stop('b')
        net.stop('c')
        require(submit(net.root/'a',item,standard=True)['accepted'],'admission')
        time.sleep(1)
        require(not net.fetch('a','/certified/2') and visit()['phase']=='awaiting','premature activation')
        net.stop('d')
        net.start(['d'])
        require(net.status('d',1)['active'],'incorrect pre-certificate retirement')
        net.start(['b'])
        include(None,2,('a','b','d'))
        require(visit()['phase']=='active' and not net.status('d',2)['active'],'handover')
        net.stop('d')
        net.start(['d'])
        require(not net.status('d',2)['active'],'restart')
        net.stop('d')
        (net.root/'d').rename(root/'retired')
        shutil.copytree(root/'retired',net.root/'d')
        net.start(['d'])
        require(not net.status('d',2)['active'],'retired restore')
        net.stop('d')
        net.start(['e'])
        net.members['e'].join(timeout=30)
        require(net.members['e'].exitcode==INTERRUPTED,'missing cut after seal persistence')
        net.stop('e')
        net.start(['e'])
        require(net.status('e',2)['active'],'recovery did not follow durable seal')
        prior=net.ledger
        seal=include(payment(),3,('a','b','e'))
        status=visit()
        require(status['phase']=='counted' and status['first_vote']==3 and status['authorized']==2
                and status['policy']==digest(read(home/'policy-public.json')),'wrong first vote')
        cert=seal['native_block']['certificate']
        cert.pop('e')
        cert['d']=wallet.sign_message(c,ids['d'],ledger.block_message(seal['native_block']['body']))
        fail('retired key counted',lambda:verify_certified(prior,seal))
        wallet.write_json(home/'proposal.json',dict(request,approvals={}),replace=True)
        fail('ambiguous replacement',visit)
        print('PASS local TEST before certification, durable seal interruption, retired restart and restore, first duty at 3')


if __name__=='__main__':
    os.umask(0o077)
    with TemporaryDirectory() as directory:
        exercise(Path(directory))
