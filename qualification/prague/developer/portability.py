"""Disposable local TEST only. Run after Hardhat compilation."""
import json
import os
from pathlib import Path
from subprocess import check_output

from cryptogenesis import ledger, sdk, submission
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import native_sdk, prague
from cryptogenesis.codec import canonical
from .rpc import Index, ReplayReads, rpc, serving

from .rpc import HERE, OWNER, SECOND, account_alias, need, open_test, put, state_head


def plan(client):
    env = dict(os.environ, TEST_FROM='0x'+'ff'*11+'01'+'00'*7+'07', TEST_TO='0x'+'ff'*11+'01'+'00'*7+'08')
    result = json.loads(check_output(['node',client,'--plan'], cwd=HERE, env=env))
    return env, result


def run(root, client):
    env, allowed = plan(client)
    allowed.pop('steps')
    library = os.getenv('LIBCRYPTO','/lib/x86_64-linux-gnu/libcrypto.so.3')
    with open_test(root, library, allowed, review_only=True) as (url, service):
        chain = service.history.ledger()
        need(service.account == env['TEST_FROM'] and account_alias(chain,SECOND) == env['TEST_TO'], 'wrong actors')
        env.update(TEST_CHAIN=chain.chain_id, TEST_RUNTIME=chain.compute_config()['evm'], TEST_RPC=url)
        denied = service.dispatch(canonical(dict(jsonrpc='2.0', id=1, method='eth_sendTransaction', params=[{}])))
        need(denied['error']['message'] == 'reviewed native intent required', 'unreviewed route available')
        from .stream import subscriptions
        with subscriptions(service.index) as stream:
            env.update(TEST_STREAM=stream)
            result = json.loads(check_output(['node',client], cwd=HERE, env=env, timeout=900))
        put(root,'client.json',result)
        put(root,'head.json',state_head(service.history.ledger()))


def verify(root, pin, client):
    env, manifest = plan(client)
    steps = manifest['steps']
    genesis = read_json(root/'genesis.json')
    need('financial_authority' not in genesis and pin['height'] == 2+len(steps), 'wrong TEST pin')
    seals = seal_reader(root/'seals')
    history = NativeHistory(genesis, pin['chain_id'], seals)
    supply = sdk.native_supply(history.ledger)['total']
    records, index = [], Index()
    try:
        for height in range(1, pin['height']+1):
            seal = seals(height)
            block = seal['native_block']['body']
            before = history.ledger
            chain, _ = history.advance(height, ledger.block_id(block))
            need(sdk.native_supply(chain)['total'] == supply, 'supply mismatch')
            if height < 2:
                continue
            index.add(chain, seal)
            need(chain.compute_config()['evm'] == prague.PROFILE, 'unexpected profile')
            if height == 2:
                need(state_head(chain) == read_json(root/'opening.json'), 'opening mismatch')
                need(account_alias(chain, OWNER) == env['TEST_FROM'] and
                     account_alias(chain, SECOND) == env['TEST_TO'], 'actor mismatch')
                continue
            step = steps[height-3]
            packet, = block['transactions']
            body = packet['body']
            payload = body['payload']
            inputs = payload['input']
            key = submission.transaction_id(packet)
            exported = read_json(root/(key+'.json'))
            proof = native_sdk.verify_record_proof(exported['proof'], chain.state_commitment(), 'receipts', key)
            need(exported['head'] == state_head(chain) and proof == chain.state['compute']['receipts'][key]
                 and proof['status'] == 'committed', 'wrong proof or outcome')
            need(set(packet['signatures']) == set(ledger.PQ_ONLY_ALGORITHMS)
                 and body == before.transaction('compute', OWNER, payload, valid_for=1)
                 and body['nonce'] == height-3 and inputs['runtime'] == prague.PROFILE
                 and inputs['value'] == 0 and inputs['gas'] == 2_000_000, 'wrong native intent')
            fee = before.state['accounts'][OWNER]['balance'] - chain.state['accounts'][OWNER]['balance']
            need(fee == proof['fee'] == payload['fee'], 'fee mismatch')
            address = proof['evm']['address']
            runtime = chain.state['compute']['evm'][address]['code']
            need('0x'+inputs['data'] == step['data'] and '0x'+address == (step.get('to') or step.get('address')).lower(),
                 'wrong target or bytecode')
            if 'to' in step:
                need(payload['action'] == 'evm_call' and inputs['to'] == address
                     and inputs['data'] in manifest['calls'][runtime], 'wrong call')
            else:
                need(payload['action'] == 'evm_create', 'wrong creation')
                if step['name'] not in ('MinimalForwarder','DefaultReserveInterestRateStrategy'):
                    need('0x'+runtime == step['code'], 'runtime mismatch')
            records.append(dict(contract=address, transaction=index.transactions['0x'+key],
                                receipt=index.receipts['0x'+key], runtime=runtime))
        need(state_head(chain) == pin, 'terminal pin mismatch')
        summaries = [dict(hash=r['transaction']['hash'], height=int(r['receipt']['blockNumber'],16),
                          blockHash=r['receipt']['blockHash']) for r in records]
        with rpc.LoopbackRPC(0, ReplayReads(index, chain)) as server:
            with serving(server) as url:
                env.update(TEST_CHAIN=chain.chain_id, TEST_RUNTIME=prague.PROFILE, TEST_RPC=url)
                reads = json.loads(check_output(['node',client,'--replay'], input=canonical(summaries),
                                                cwd=HERE, env=env, timeout=120))
        return dict(reads=reads, scope='disposable OZ portability' if client == 'portability.cjs' else 'market components', pin=pin, records=records,
                    supply=supply, recipient=env['TEST_TO'])
    finally:
        history.close()


if __name__ == '__main__':
    from argparse import ArgumentParser
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('--pin', type=Path)
    cli.add_argument('--markets', action='store_true')
    args = cli.parse_args()
    client = 'markets/client.cjs' if args.markets else 'portability.cjs'
    if args.pin:
        print(json.dumps(verify(args.root.resolve(), read_json(args.pin), client)))
    else:
        run(args.root.resolve(), client)
