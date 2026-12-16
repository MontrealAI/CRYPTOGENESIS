"""Verify only the original grant prefix from the offline IPFS readback. No signer or network."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

import reader as native
from proof_mirror import PARTS, cid, local, raw, require

PINS = '43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c'
LINK = 'bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu'
RECEIPT = 'bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri'
TX = '2e4e536e16de5c2f5e9844fa6ad8606e6b55cd9cef687edd0084d808304e7680'


def check(folder, anchor):
    require(__debug__, 'Checks required')
    native.engine.keyless()
    pins = native.pinned(anchor, PINS)
    def read(key):
        data = local(folder,key)
        value = json.loads(data)
        require(data == raw(value) and cid(data) == key, 'Object mismatch')
        return value
    m = read(LINK)
    require(m['schema'] == 'join-native-history-1' and all(len(m[k]) == 2 for k in PARTS),
            'Expected original receipt root')
    first = dict(m, **{k:m[k][:1] for k in PARTS})
    require(first == read(pins['cid']) and m['receipts'][1] == RECEIPT, 'Wrong prefix')
    profile = read(m['profile'])
    chain = native.StandardNativeLedger(profile['genesis'],native.c)
    require(chain.chain_id == pins['chain'] == profile['chain'] and
            native.browser_access.test_network(chain) and profile['pin'] == pins['pin'],
            'Valueless TEST binding required')
    native.history.require_dual_family_witnesses(profile['policy'])
    prior = None
    with closing(sqlite3.connect(':memory:')) as seen:
        seen.execute('CREATE TABLE seen(id TEXT PRIMARY KEY)')
        for i in range(2):
            seal = read(m['seals'][i])
            chain,prior,ids = native.advance(chain,profile,pins,prior,seal,read(m['checkpoints'][i]),
                                              read(m['receipts'][i]),seen)
        require(chain.height == 2 and ids == [TX], 'Unknown grant')
        body = seal['native_block']['body']['transactions'][0]['body']
        require(body['kind'] == 'sponsor_account' and body['payload']['amount'] == 100 and
                chain.state['accounts'][body['payload']['account']]['balance'] == 100,
                'Wrong original settlement')
    print('PASS native archived TEST grant verified from 9 retrieved objects, height 2, amount 100')
    print('Receipt',RECEIPT,'transaction',TX)
    print('Votes',sorted(seal['native_block']['certificate']),'current balance unavailable')


if __name__ == '__main__':
    check(*map(Path,sys.argv[1:]))
