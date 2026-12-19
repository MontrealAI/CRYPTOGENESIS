"""Local TEST proof of possession with disposable governors. No network or enrollment."""
from pathlib import Path
import os
import tempfile
import time
from types import SimpleNamespace
from cryptogenesis import codec,history,history_renewal,ledger,wallet,wallet_network
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from engine import Node,connect,data,digest,read,sha,require
from enrollment import keys,prove
from test_node import fail


def test():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        home=root/'standby'
        keys(home)
        fail('wallet overwrite',lambda: keys(home),(FileExistsError,))
        require((home/'wallet-1.json').stat().st_mode & 0o777==0o600,'custody mode')
        c=StandardCrypto()
        roles=('a','b','c','d')
        governors=('g1','g2','g3','g4')
        accounts=('alice','bob','fees')
        ids={n:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS) for n in (*roles,*governors,*accounts)}
        def pub(name):
            return ledger.make_policy(ids[name].values())
        g=ledger.make_genesis({n:dict(balance=1000 if n=='alice' else 0,policy=pub(n)) for n in accounts},
            {n:pub(n) for n in roles},name='private TEST possession',pq_only=True,validator_replacement=True,
            native_rounds=True,sustained_rounds=True,governors={n:pub(n) for n in governors},
            native_asset={'symbol':'TEST','decimals':0},native_fees={'collector':'fees','transfer':9,'registration':14})
        chain=StandardNativeLedger(g,c)
        policy,wkeys=history_renewal._fixture_policy(chain.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)
        profile=dict(schema=wallet_network.PROFILE,chain_id=chain.chain_id,genesis=g,
                     witness_policy=policy,witness_pin=history.policy_digest(policy),minimum_height=1)
        node=Node(connect(':memory:',True),dict(profile=profile,pin=wallet_network.profile_pin(profile),
                  first='test',archive=False))
        tx=chain.transaction('transfer','alice',dict(to='bob',amount=7))
        body=chain.prepare_block([ledger.envelope(tx,wallet.sign_message(c,ids['alice'],ledger.tx_message(tx)))])
        block=dict(body=body,certificate={n:wallet.sign_message(c,ids[n],ledger.block_message(body)) for n in roles[:3]})
        chain.commit(block)
        node.chain.commit(block)
        now=int(time.time())
        statement=dict(schema=history.STATEMENT,chain_id=chain.chain_id,policy_digest=profile['witness_pin'],
            policy_version=1,height=1,block_id=chain.tip,state_root=chain.state_commitment(),issued_at=now,valid_until=now+300)
        node.head=history.assemble([history._sign(n,wkeys[n],statement,policy,c) for n in list(wkeys)[:2]])
        node.anchor,_=node.authenticate(node.head,archived=False)
        proposed=chain.transaction('replace_validator','governance',
                 dict(incoming='e',outgoing='d',policy=read(home/'policy-public.json')))
        approvals={n:wallet.sign_message(c,ids[n],ledger.tx_message(proposed)) for n in governors[:3]}
        def request(approval):
            path=root/'change.json'
            wallet.write_json(path,dict(body=proposed,approvals=approval),replace=True)
            return SimpleNamespace(directory=home,proposal=path,proposal_sha=sha(data(path)),floor=node.floor())
        fail('two approvals',lambda:prove(request(dict(list(approvals.items())[:2])),node))
        args=request(approvals)
        prove(args,node)
        proof=read(home/('possession-'+args.proposal_sha+'.json'))['proof']
        chain.prepare_block([ledger.envelope(proposed,proof=proof,approvals=approvals)])
        print('PASS local TEST policy and possession. No enrollment or vote.')


if __name__=='__main__':
    os.umask(0o077)
    test()
