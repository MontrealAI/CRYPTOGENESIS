"""Read the long-history TEST fixture without a website or signer.

Supply an independently authenticated ZIP digest. This is historical native
block and checkpoint verification, without live freshness or round seals.
"""
import argparse
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile

from cryptogenesis import browser_access, codec, history, submission, wallet_network
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


class Reader(StandardCrypto):
    def sign(self, *args, **kwargs):
        raise RuntimeError('no signing')

    generate = sign


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replay(path, expected):
    with path.open('rb') as source:
        require(0 < path.stat().st_size <= 256*1024**2, 'archive size')
        require(file_digest(source, 'sha256').hexdigest() == expected, 'archive digest')
        with ZipFile(source) as z:
            def read(name):
                with z.open(name) as stream:
                    raw = stream.read(2**21+1)
                    require(len(raw) <= 2**21, 'record size')
                    return codec.loads(raw)

            meta = read('receipt.json')
            require(meta['format'] == 'sovereign.test.certified-pages.v1', 'format')
            profile, first, head = (read(k+'.json') for k in ('profile', 'first', 'head'))
            require(wallet_network.inspect_profile(profile, meta['profile']) == 'research', 'profile')
            chain = StandardNativeLedger(profile['genesis'], Reader())
            require(browser_access.test_network(chain) and chain.chain_id == profile['chain_id']
                    and chain.genesis['native_asset'] == dict(symbol='TEST', decimals=0), 'TEST only')
            policy, pin = profile['witness_policy'], profile['witness_pin']
            origin, _ = history.authenticate(policy, pin, first, minimum_height=1,
                                             at_unix=first['statement']['issued_at'])
            tip, keys = history.authenticate(policy, pin, head, previous=origin,
                                            minimum_height=1, at_unix=head['statement']['issued_at'])
            n = tip['height']
            require(origin['height']==1 and 1 < n <= 16384 and len(z.infolist())==n+4, 'length')
            observe = history._observes_history(keys, origin, tip)
            observe(chain, None)
            for h in range(1, n+1):
                block = read(f'block-{h}.json')
                chain.commit(block)
                observe(chain, block)
                if h == 1:
                    tx, = block['body']['transactions']
                    require(tx['body']['kind']=='transfer' and submission.transaction_id(tx)==meta['id']
                            and chain.tip==origin['block_id'] and chain.state_commitment()==origin['state_root'],
                            'first receipt')
            require(chain.height==n and chain.tip==tip['block_id']
                    and chain.state_commitment()==tip['state_root'], 'final checkpoint')
            print('Historical TEST receipt', meta['id'], 'verified through', n, chain.tip)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sha256')
    args = parser.parse_args()
    replay(args.archive, args.sha256)
