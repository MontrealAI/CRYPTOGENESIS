"""Explicit local TEST registration. Generates neither votes nor transport credentials."""
import os
from cryptogenesis import ledger,wallet
from qualification.unified_network import StandardCrypto
from engine import codec,data,private,require,sha


def keys(path):
    private(path.parent)
    path.mkdir(mode=0o700)
    crypto=StandardCrypto()
    pairs=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
    wallet.save_wallet(path/'wallet-1.json',pairs)
    restored=wallet.load_wallet(path/'wallet-1.json',crypto)
    policy=ledger.make_policy(restored.values())
    require(policy==ledger.make_policy(pairs.values()),'key round trip')
    for suite,key in restored.items():
        msg=b'local valueless TEST registration self-check'
        require(crypto.verify(suite,key.public_key,crypto.sign(key,msg),msg),'local key check')
    public=path/'policy-public.json'
    wallet.write_json(public,policy)
    print('Public policy / Politique publique · SHA256',sha(public.read_bytes()))


def review(a,node):
    private(a.directory)
    wire=data(a.proposal)
    require(sha(wire)==a.proposal_sha and node.floor()==a.floor,'proposal or floor pin')
    request=codec.loads(wire)
    require(set(request)=={'body','approvals'},'proposal fields')
    body=request['body']
    chain=node.chain
    p=body['payload']
    require(set(p)=={'incoming','outgoing','policy'} and p['outgoing'] in chain.state['validators']
            and p['incoming'] not in chain.state['validators'] and
            p['incoming'] not in chain.state['retired_validators'],'replacement scope')
    require(body==chain.transaction('replace_validator','governance',p,
                                    valid_for=body['valid_until']-chain.height),'wrong request')
    chain._quorum(chain.state,request['approvals'],ledger.tx_message(body),governance=True)
    require(p['policy']==codec.loads(data(a.directory/'policy-public.json')),'different public policy')
    node.authenticate(node.head,archived=False)
    return request


def prove(a,node):
    request=review(a,node)
    chain=node.chain
    body=request['body']
    p=body['payload']
    pair=wallet.load_wallet(a.directory/'wallet-1.json',chain.crypto)
    require(p['policy']==ledger.make_policy(pair.values()),'wrong entrant keys')
    node.authenticate(node.head,archived=False)
    proof=wallet.sign_message(chain.crypto,pair,ledger.proof_message(body))
    chain.prepare_block([ledger.envelope(body,proof=proof,approvals=request['approvals'])])
    dest=a.directory/('possession-'+a.proposal_sha+'.json')
    wallet.write_json(dest,dict(request=a.proposal_sha,proof=proof))
    print('Public proof / Preuve publique · SHA256',sha(dest.read_bytes()))
