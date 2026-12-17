"""Read-only native verification. Controller-specific restart policy stays in restart/service.py."""
import json
from exercise import raw, cid


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify_archive(doc, pins, manifest, root):
    from port import digest, replay
    require(__debug__ and set(doc) == {'chain','genesis','pin','policy','seals','receipts','checkpoints'},
            'Unexpected TEST archive')
    # Native verify_certified checks each vote against the roster in force at that
    # height, including a certified transition. Never infer authority from a feed.
    chain, _, rows = replay(doc, False, recover=True)
    require(chain.chain_id == pins['chain'] == doc['chain'] and pins['height'] == 1 and
            pins['pin'] == doc['pin'] and pins['tip'] == rows[0]['receipt']['block_hash'] and
            pins['head'] == digest(doc['checkpoints'][0]), 'Anchor mismatch')
    require(len({tx for r in rows for tx in r['ids']}) == chain.height, 'Duplicate or missing transaction')
    blocks = {}

    def put(obj):
        buf = raw(obj)
        key = cid(buf)
        blocks[key] = buf.decode()
        return key

    profile = put({k: doc[k] for k in ('chain','genesis','pin','policy')})
    m = dict(schema='join-native-history-1', profile=profile, receipts=[], seals=[], checkpoints=[])
    for i in range(chain.height):
        for part in ('seals','receipts','checkpoints'):
            m[part].append(put(doc[part][i]))
        computed = put(m)
        require(i or computed == pins['cid'], 'Wrong first root')
    require(computed == root and m == manifest, 'Wrong manifest')
    return rows, blocks
