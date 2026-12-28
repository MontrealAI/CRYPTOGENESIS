"""Rebuild RPC projections, receipts and application state from public seals, with no signer."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
from subprocess import check_output

from cryptogenesis import ledger, sdk, submission
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import native_sdk
from .rpc import HERE, Index, OWNER, SECOND, account_alias, need, state_head


def verify(root, pin):
    genesis = read_json(root/'genesis.json')
    from sovereign_compute import forks, prague
    need('financial_authority' not in genesis and pin['height'] in (9,11), 'wrong disposable pin')
    opening = pin['height']-7
    profile = forks.OSAKA if opening == 4 else prague.PROFILE
    seals = seal_reader(root/'seals')
    history = NativeHistory(genesis, pin['chain_id'], seals)
    chain = history.ledger
    env = dict(os.environ, TEST_FROM=account_alias(chain, OWNER), TEST_TO=account_alias(chain, SECOND))
    expected = json.loads(check_output(['node','client.cjs','--plan'], env=env, cwd=HERE, timeout=30))
    index = Index()
    records = []
    supply = sdk.native_supply(chain)['total']
    try:
        for height in range(1,pin["height"]+1):
            seal = seals(height)
            block = seal['native_block']['body']
            before = chain
            chain, _ = history.advance(height, ledger.block_id(block))
            need(sdk.native_supply(chain)['total'] == supply, 'native supply changed')
            if height < opening:
                continue
            index.add(chain, seal)
            need(chain.compute_config()["evm"] == profile, "unexpected governed profile")
            if height == opening:
                need(state_head(chain) == read_json(root/'opening.json'), 'different opening')
                continue
            packet, = block['transactions']
            body = packet['body']
            payload = body['payload']
            inputs = payload['input']
            key = submission.transaction_id(packet)
            exported = read_json(root/(key+'.json'))
            need(exported['head'] == state_head(chain), 'wrong proof head')
            proof = native_sdk.verify_record_proof(exported['proof'], chain.state_commitment(), 'receipts', key)
            need(proof == chain.state['compute']['receipts'][key] and proof['status'] == 'committed',
                 'receipt mismatch or failed execution')
            need(set(packet['signatures']) == set(ledger.PQ_ONLY_ALGORITHMS)
                 and body == before.transaction('compute', OWNER, payload, valid_for=1)
                 and body['nonce'] == height-opening-1 and inputs['runtime'] == profile and inputs['value'] == 0 and inputs['gas'] == 2_000_000,
                 'incorrect signature policy, actor, expiry, nonce or budget')
            fee = before.state['accounts'][OWNER]['balance'] - chain.state['accounts'][OWNER]['balance']
            need(fee == proof['fee'] == payload['fee'], 'fee mismatch')
            target = proof['evm']['address']
            runtime = chain.state['compute']['evm'][target]['code']
            if height-opening in (1,3,5):
                need(payload['action'] == 'evm_create' and inputs['data'] == expected['deploy'][(height-opening-1)//2],
                     'creation differs from the local build')
            else:
                need(payload['action'] == 'evm_call' and target == records[0 if height == pin["height"] else -1]['contract']
                     and inputs['data'] == expected['calls'][runtime][int(height == pin["height"])], 'execution differs from intended call')
            records.append({'contract':target, 'transaction':index.transactions['0x'+key],
                            'receipt':index.receipts['0x'+key], 'runtime':runtime})
        need(state_head(chain) == pin, 'incorrect terminal head')
        return {'scope':'disposable native replay', 'pin':pin, 'supply':supply,
                'recipient':env['TEST_TO'], 'records':records}
    finally:
        history.close()


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('pin', type=Path)
    args = cli.parse_args()
    print(json.dumps(verify(args.root, read_json(args.pin)),indent=2))
