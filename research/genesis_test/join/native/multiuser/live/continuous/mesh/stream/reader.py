"""Station extension for immutable native TEST proofs. No wallet, keys or write admission."""
import argparse
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import tempfile
import time
from urllib.parse import urlsplit

from proof_mirror import LIMIT, PARTS, RAW, cid, raw, require, publish, local
from port import (StandardNativeLedger, verify_certified, c, browser_access, history,
                  transaction_id, submission, digest)
from crosscheck import engine


def number(n):
    return type(n) is int and 0 < n < 2**63


def ref(key):
    return isinstance(key, str) and RAW.fullmatch(key)


def bounded(path, limit=16384):
    require(path.is_file() and not path.is_symlink(), 'Missing or unsafe metadata')
    with path.open('rb') as f:
        buf = f.read(limit+1)
    require(len(buf) <= limit, 'Metadata bound')
    return buf


def pinned(path, expected):
    data = bounded(path)
    require(sha256(data).hexdigest() == expected, 'Independent digest mismatch')
    return json.loads(data)


def validate(t, pins):
    require(set(t) == {'schema','chain','first','height','root','tip'} and
            t['schema']=='node-native-target-1' and number(t['height']) and ref(t['root']) and
            t['chain']==pins['chain'] and t['first']==pins['cid'] and pins['height']==1,
            'Target or network mismatch')


class Source:
    def __init__(self, directory, source):
        self.directory = directory
        self.source = source
        self.transferred = self.calls = self.reused = self.largest = 0
        self.session = None
        if source.startswith('https://'):
            import aiohttp
            u = urlsplit(source)
            require(u.hostname and u.username is None and u.password is None and
                    source == 'https://'+u.netloc, 'HTTPS origin required')
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15),
                auto_decompress=False, cookie_jar=aiohttp.DummyCookieJar(), trust_env=False)
        else:
            require(os.path.isabs(source) and Path(source).is_dir(), 'Absolute store path required')

    async def close(self):
        if self.session:
            await self.session.close()

    async def get(self, key, limit=LIMIT):
        require(ref(key), 'Invalid CID')
        path = self.directory/key
        if path.exists():
            data = local(self.directory, key)
            self.reused += 1
        else:
            require(shutil.disk_usage(self.directory).free >= 16*LIMIT, 'Disk reserve exhausted')
            if self.session:
                async with self.session.get(self.source+'/ipfs/'+key, allow_redirects=False) as response:
                    require(response.status==200, 'Unavailable object')
                    buf = bytearray()
                    async for piece in response.content.iter_chunked(65536):
                        require(len(buf)+len(piece)<=limit, 'Response bound')
                        buf.extend(piece)
                    data = bytes(buf)
            else:
                data = bounded(Path(self.source)/key, limit)
            require(cid(data)==key, 'CID mismatch')
            publish(path, data)
            self.calls += 1
            self.transferred += len(data)
            self.largest = max(self.largest, len(data))
        require(len(data)<=limit, 'Object bound')
        value = json.loads(data)
        require(raw(value)==data, 'Noncanonical proof')
        return value


def check_chunk(row, height, profile):
    require(set(row)=={'schema','height','previous','profile',*PARTS} and
            row['schema']=='node-native-chunk-1' and number(row['height']) and
            row['height']==height and row['profile']==profile and ref(profile) and
            all(ref(row[k]) for k in PARTS) and
            (row['previous'] is None if height==1 else ref(row['previous'])), 'Malformed chunk')


def advance(chain, profile, pins, previous, seal, cp, proofs, seen):
    block = seal['native_block']
    at = cp['statement']['issued_at']
    height = chain.height+1
    anchor, keys = history.authenticate(profile['policy'], profile['pin'], cp,
        at_unix=at, minimum_height=height, previous=previous, backend=c)
    if previous is None:
        history._observes_history(keys)(chain, None)
    nxt = verify_certified(chain, seal, witness_keys=keys)
    history._observes_history(keys, anchor)(nxt, block)
    receipt = chain.fork().commit(block)
    require(nxt.state_commitment()==receipt['state_root'] and nxt.height==height==anchor['height']
            and nxt.tip==anchor['block_id'], 'Native execution or ancestry mismatch')
    if height==1:
        require(nxt.tip==pins['tip'] and digest(cp)==pins['head'], 'First witness differs')
    ids = []
    require(type(proofs) is list, 'Receipt list')
    for tx, proof in zip(block['body']['transactions'], proofs, strict=True):
        txid = transaction_id(tx)
        seen.execute('INSERT INTO seen VALUES(?)', (txid,))
        packet = submission.browser_settlement(nxt, cp, lambda h:block['body'], txid,
                                               height, at_unix=at)
        require(digest(proof)==digest(dict(packet=packet, certificate=block['certificate'])),
                'Native settlement differs')
        ids.append(txid)
    return nxt, anchor, ids


async def sync(source, pins, target, directory, receipt=None, notify=None):
    """Authenticate a backwards CID chain, then execute forward with constant proof buffering.
    The disposable index and transaction table are never trusted across processes.
    """
    require(__debug__, 'Optimized Python refused')
    engine.keyless()
    validate(target, pins)
    started = time.monotonic()
    marker = directory/'verified.json'
    binding = sha256(raw(pins)).hexdigest()
    prior = None
    if marker.exists():
        saved = json.loads(bounded(marker))
        require(saved['binding']==binding, 'Wrong retained network')
        prior = saved['target']
        validate(prior, pins)
        require(target['height']>=prior['height'], 'Stale target')
    progress = directory/'progress.json'
    floor = None
    if progress.exists():
        floor = json.loads(bounded(progress))
        require(floor['binding']==binding and number(floor['height']) and
                floor['height']<=target['height'], 'Stale progress')
    with tempfile.TemporaryFile(dir=directory) as offsets:
        key = target['root']
        profile = None
        for height in range(target['height'], 0, -1):
            for guard in (prior, floor):
                if guard and guard['height']==height:
                    require(key==guard['root'], 'Conflicting retained prefix')
            row = await source.get(key, 4096)
            if profile is None:
                profile = row['profile']
            check_chunk(row, height, profile)
            offsets.write(key.encode('ascii'))
            key = row['previous']
        first = dict(schema='join-native-history-1', profile=profile, **{k:[row[k]] for k in PARTS})
        require(cid(raw(first))==pins['cid'], 'Wrong first manifest')
        require(await source.get(pins['cid'])==first, 'Missing first manifest')
        doc = await source.get(profile)
        require(set(doc)=={'genesis','chain','policy','pin'} and doc['chain']==pins['chain'] and
                doc['pin']==pins['pin'], 'Wrong profile')
        history.require_dual_family_witnesses(doc['policy'])
        chain = StandardNativeLedger(doc['genesis'], c)
        require(browser_access.test_network(chain) and chain.chain_id==pins['chain'], 'Wrong TEST chain')
        anchor = match = None
        seen = sqlite3.connect('')  # disposable, disk-backed database
        seen.execute('PRAGMA cache_size=-2048')
        seen.execute('CREATE TABLE seen(id TEXT PRIMARY KEY) WITHOUT ROWID')
        try:
            for height in range(1, target['height']+1):
                offsets.seek(-height*59, 2)
                key = offsets.read(59).decode('ascii')
                row = await source.get(key, 4096)
                check_chunk(row, height, profile)
                seal = await source.get(row['seals'])
                cp = await source.get(row['checkpoints'])
                proofs = await source.get(row['receipts'])
                chain, anchor, ids = advance(chain, doc, pins, anchor, seal, cp, proofs, seen)
                if receipt and (receipt in ids or receipt==row['receipts']):
                    require(match is None, 'Ambiguous receipt')
                    match = dict(height=height, ids=ids, cid=row['receipts'], block=chain.tip,
                                 votes=sorted(seal['native_block']['certificate']))
                if prior and height==prior['height']:
                    require(chain.tip==prior['tip'], 'Retained state conflict')
                if height==target['height']:
                    require(chain.tip==target['tip'], 'Target tip mismatch')
                if height>max((x['height'] for x in (prior,floor) if x), default=0):
                    publish(progress, raw(dict(binding=binding, height=height, root=key)))
                if notify:
                    notify(height, key, chain.tip)
            if receipt:
                require(match is not None, 'Receipt not found')
            publish(marker, raw(dict(binding=binding, target=target)))
        finally:
            seen.close()
    return dict(state='historical', signer=False, current_balance=None, height=chain.height,
                first=pins['cid'], root=target['root'], tip=chain.tip, proof=match,
                read_objects=source.calls, read_bytes=source.transferred, max_read=source.largest,
                seconds=round(time.monotonic()-started,3),
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


async def run(args):
    pins = pinned(args.pins, args.pin)
    target = pinned(args.target, args.expected)
    folder = args.store
    stat = folder.lstat()
    require(folder.is_dir() and not folder.is_symlink() and stat.st_uid==os.getuid() and
            not stat.st_mode&0o077, 'Private directory required')
    fd = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = Source(folder, args.source)
        try:
            def report(h, key, tip):
                if h%32==0 or h>=target['height']-3:
                    print(json.dumps(dict(verified_height=h, root=key)), flush=True)
            return await sync(source, pins, target, folder, args.receipt, report)
        finally:
            await source.close()
    finally:
        os.close(fd)


if __name__=='__main__':
    import asyncio
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('store', type=Path)
    parser.add_argument('source')
    parser.add_argument('pins', type=Path)
    parser.add_argument('pin')
    parser.add_argument('target', type=Path)
    parser.add_argument('expected')
    parser.add_argument('--receipt')
    print(json.dumps(asyncio.run(run(parser.parse_args()))))
