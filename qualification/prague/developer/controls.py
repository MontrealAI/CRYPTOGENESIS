"""Negative checks using only a saved, independently pinned disposable TEST history."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
import json

from cryptogenesis import ledger
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import ethereum_intent as intent
from .rpc import OWNER, SECOND, account_alias, need, state_head


def check(root, pin):
    read = seal_reader(root/'seals')
    history = NativeHistory(read_json(root/'genesis.json'),pin['chain_id'],read)
    refusals = []
    try:
        need(pin['height'] in (9,11),'unexpected history length')
        height = pin['height']-3
        source = read(height)['native_block']['body']
        before, _ = history.advance(height-1,source['parent_hash'])
        packet, = source['transactions']
        original = packet['body']
        args = original['payload']['input']
        msg = dict(nonce='0x3', gas=hex(args['gas']), to='0x'+args['to'], data='0x'+args['data'])
        msg['from'] = account_alias(before,OWNER)
        fee = original['payload']['fee']

        def review(tx, budget=fee, chain_id=pin['chain_id']):
            return intent.prepare(before,OWNER,tx,chain_id=chain_id,max_fee=budget)[1]

        def reject(name, action):
            try:
                action()
            except ValueError:
                refusals.append(name)
            else:
                raise ValueError('unexpected acceptance of '+name)

        need(review(msg) == original, 'reconstructed call differs')
        reject('foreign native chain',lambda: review(msg,chain_id='wrong'))
        reject('over wallet fee cap',lambda: review(msg,fee-1))
        for name, value in [('nonce','0x2'),('from',account_alias(before,SECOND)),('data','0xabc'),
                            ('input','0x00'),('to',account_alias(before,SECOND)),('chainId','0x0'),
                            ('type','0x2'),('gas','0x1e8481'),('gasPrice','0x1'),('accessList',[])]:
            reject(name,lambda: review({**msg,name:value}))
        need(before.prepare_block([packet]) == source, 'valid control failed')
        reject('duplicate sender batch',lambda: before.prepare_block([packet,packet]))
        for name in ('nonce','valid_until','value','data','to','gas','fee','signature family'):
            changed = deepcopy(packet)
            body = changed['body']
            if name == 'signature family':
                changed['signatures'].pop(next(iter(changed['signatures'])))
            elif name in ('nonce','valid_until'):
                body[name] += 1
            elif name == 'fee':
                body['payload']['fee'] += 1
            else:
                inputs = body['payload']['input']
                inputs[name] = {'value':1,'data':'00','to':'ab'*20,'gas':100_000}[name]
            reject('signed '+name,lambda: before.prepare_block([changed]))
        after, _ = history.advance(height,ledger.block_id(source))
        reject('expired transfer',lambda: after.prepare_block([packet]))
        final, _ = history.advance(pin['height'],pin['block_id'])
        need(state_head(final) == pin,'negative checks changed final state')
        return {'rejected':refusals,'unchanged_head':pin}
    finally:
        history.close()


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('pin',type=Path)
    args = cli.parse_args()
    print(json.dumps(check(args.root, read_json(args.pin)),indent=2))
