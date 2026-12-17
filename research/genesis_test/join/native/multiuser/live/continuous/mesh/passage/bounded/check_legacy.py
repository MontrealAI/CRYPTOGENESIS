"""Check the separate #204 synthetic receipt through the same read path. No portal."""
from contextlib import closing
import json
import lzma
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bridge import Bridge, cid, raw, sha
from observe import Follower, step
from prefix import recover_link
from source import PARTS, closed


def check(directory, scratch):
    packed = (directory/'history.json.xz').read_bytes()
    report = (directory/'result.json').read_bytes()
    assert sha(packed) == 'f65b0572e1d5db3bbd8d1d53c11e31c4490b2e343f6bb10a225837395e8262cb'
    assert sha(report) == '533f247ce2d4e3bc7366ce379f8040f6aa6bdee9f4879f05270fdf6013b76f41'
    result = json.loads(report)
    doc = json.loads(lzma.decompress(packed))
    pins = result['anchor']['pins']
    room = sha(raw(dict(pins=pins, source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                        launch='pq-only-valueless-v1', rounds='standard-dual-pq-rounds-v2',
                        providers=['https://localhost:8765'], relays=['https://localhost:8765'],
                        direct=False, ice=[], purpose='continuous-test')))
    public, cache, store = (scratch/n for n in ('public','cache','store'))
    for d in (public,cache,store):
        d.mkdir(mode=0o700)
    (public/'pins').write_bytes(raw(pins))

    def put(value):
        data = raw(value)
        key = cid(data)
        (public/key).write_bytes(data)
        return key

    profile = put({k:doc[k] for k in ('chain','genesis','policy','pin')})
    m = dict(schema='join-native-history-1', profile=profile, **{k:[] for k in PARTS})
    entries = []
    for i, seal in enumerate(doc['seals']):
        for k in PARTS:
            m[k].append(put(doc[k][i]))
        tx, = seal['native_block']['body']['transactions']
        entries.append(dict(chain=pins['chain'],height=i+1,cid=put(m),
                            ids=[sha(raw(tx))], requests=[sha(raw(tx['body']))]))
    assert entries[-1]['cid'] == result['anchor']['root']
    (public/'feed').write_bytes(raw(dict(closed(),entries=entries)))
    source = Bridge(public,cache,sha(raw(pins)),room,16<<20)
    claim, payment = result['claim'], result['payment']

    def client():
        return closing(Follower(store,pins,16<<20,claim['tx']))

    with client() as f:
        event = step(f,source)
        assert event['proof']['cid'] == claim['receipt'] and event['proof']['height'] == 2
        assert event['writes'] is False and event['current_balance'] is None
    # Recover with no adapter, source, portal, registry, routing metadata or original runtime.
    shutil.rmtree(public)
    shutil.rmtree(cache)
    with client() as f:
        assert f.recover()['target'] == event['target']
        proof = recover_link(f,entries[1]['cid'])
        assert cid(proof) == entries[1]['cid'] and json.loads(proof)['receipts'][-1] == claim['receipt']
        claims = []
        key = f.target['root']
        while key:
            row = f.get(None,key,4096)
            tx, = f.get(None,row['seals'])['native_block']['body']['transactions']
            if sha(raw(tx)) == payment['tx']:
                assert row['receipts'] == payment['receipt']
                owner = tx['body']['actor']
            if tx['body']['kind'] == 'sponsor_account':
                claims.append(tx)
            key = row['previous']
        award, = claims
        payload = award['body']['payload']
        assert sha(raw(award)) == claim['tx'] and payload['amount'] == claim['reward'] == 100
        assert payload['account'] == owner and owner.startswith('legacy-')
        account = f.chain.state['accounts'][owner]
        assert account['policy'] == payload['policy']
        assert account['balance'] == payment['balance'] == 93 and account['nonce'] == 1
    print('PASS separate #204 history, one 100 TEST grant, native owner policy, later debit, 93 TEST, nonce 1')
    print('PASS original receipt recovered after removing both public source and adapter index')
    print('Synthetic, archived, signer-free. No recognition records or new physical device.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    os.umask(0o077)
    with TemporaryDirectory() as temp:
        check(Path(sys.argv[1]),Path(temp).resolve())
