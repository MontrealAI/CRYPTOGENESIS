"""Signer-free native TEST follower. A route nominates an object, never a balance."""
import argparse
import base64
from collections import Counter
from contextlib import closing
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import selectors
import shutil
import sqlite3
import subprocess
import tempfile
import time

import reader as native
from proof_mirror import LIMIT, PARTS, cid, local, publish, raw, require

HERE = Path(__file__).resolve().parent


class Peer:
    """One in-flight request. Never parse more than one bounded IPC reply."""
    def __init__(self, entry, *args):
        self.proc = subprocess.Popen(['node', HERE/'peer'/entry, *args], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, bufsize=0)
        self.paths = Counter()
        self.sizes = Counter()

    def ask(self, op, **fields):
        request = raw(dict(op=op, **fields)) + b'\n'
        require(len(request) <= 4096, 'Control message too large')
        require(self.proc.stdin.write(request) == len(request), 'Short control message')
        end = time.monotonic()+60
        line = bytearray()
        with selectors.DefaultSelector() as poll:
            poll.register(self.proc.stdout, selectors.EVENT_READ)
            while not line.endswith(b'\n'):
                require(poll.select(max(0, end-time.monotonic())), 'Transport timed out')
                part = os.read(self.proc.stdout.fileno(), 65536)
                require(part and len(line)+len(part) <= 2*LIMIT, 'Transport framing failed')
                line.extend(part)
        reply = json.loads(line)
        require(reply['ok'] is True, 'Peer unavailable')
        return reply

    def fetch(self, key):
        result = self.ask('get', cid=key)
        path = result['path']
        require(path in {'direct','relay'}, 'Unknown path')
        data = base64.b64decode(result['data'], validate=True)
        require(len(data) <= LIMIT and cid(data) == key, 'Peer object mismatch')
        self.paths[path] += 1
        self.sizes[path] += len(data)
        return data

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()


class Follower:
    """Keep native state only in the live process. Rebuild it from proofs on boot."""
    reserve = 16*LIMIT

    def __init__(self, folder, pins, quota, receipt=None, floor=None):
        require(__debug__ and type(quota) is int and quota > 0, 'Checks and disk quota required')
        native.engine.keyless()
        native.engine.private(folder)
        require(set(pins)=={'chain','cid','tip','pin','height','head'} and
                native.ref(pins['cid']) and type(pins['height']) is int and pins['height']==1,
                'Expected TEST anchors')
        self.directory, self.pins, self.quota, self.receipt = folder, pins, quota, receipt
        self.binding = sha256(raw(pins)).hexdigest()
        self.marker = folder/'beacon.json'
        self.fd = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.floors = []
            if self.marker.exists():
                saved = json.loads(native.bounded(self.marker))
                require(saved['binding']==self.binding, 'Different retained history')
                self.floors.append(saved['target'])
            if floor is not None:
                self.floors.append(floor)
            for t in self.floors:
                native.validate(t, pins)
            self.used = sum(p.lstat().st_size for p in folder.iterdir() if native.ref(p.name))
            require(self.used<=quota, 'Archive already over quota')
            self.seen = sqlite3.connect('')
            self.seen.execute('PRAGMA cache_size=-2048')
            self.seen.execute('CREATE TABLE seen(id TEXT PRIMARY KEY) WITHOUT ROWID')
        except BaseException:
            os.close(self.fd)
            raise
        self.chain = self.target = self.anchor = self.match = self.profile_id = None
        self.height = 0

    def close(self):
        self.seen.close()
        os.close(self.fd)

    def get(self, peer, key, limit=LIMIT):
        require(native.ref(key), 'Invalid CID')
        dest = self.directory/key
        if dest.exists():
            data = local(self.directory, key)
        else:
            require(peer is not None, 'Offline proof absent')
            require(shutil.disk_usage(self.directory).free >= self.reserve+limit, 'Disk reserve')
            data = peer.fetch(key)
            require(len(data)<=limit and cid(data)==key, 'Wrong transport bytes')
            require(self.used+len(data)<=self.quota, 'Increase reserved archive capacity')
            publish(dest, data)
            self.used += len(data)
        require(len(data)<=limit, 'Object size')
        doc = json.loads(data)
        require(raw(doc)==data, 'Noncanonical object')
        return doc

    def accept(self, peer, t):
        start = time.monotonic()
        pins = self.pins
        native.validate(t, pins)
        end, key = t['height'], t['root']
        require(end > self.height and all(end>=x['height'] for x in self.floors), 'Stale head')
        delta = end-self.height
        tip = self.get(peer, key, 4096)
        profile = self.profile_id or tip['profile']
        native.check_chunk(tip, end, profile)
        doc = self.get(peer, profile)
        require(set(doc)=={'chain','genesis','policy','pin'} and doc['chain']==pins['chain']
                and doc['pin']==pins['pin'], 'Different profile')
        native.history.require_dual_family_witnesses(doc['policy'])
        # Authenticate the announced height before following a potentially long list.
        head = self.get(peer, tip['checkpoints'])
        auth, _ = native.history.authenticate(doc['policy'], pins['pin'], head,
            at_unix=head['statement']['issued_at'], minimum_height=end,
            previous=self.anchor, backend=native.c)
        require(auth['height']==end and auth['block_id']==t['tip'], 'Unwitnessed target')
        chain, anchor, match = self.chain, self.anchor, self.match
        width = len(key)
        require(shutil.disk_usage(self.directory).free>=self.reserve+delta*width, 'Index capacity')
        with tempfile.TemporaryFile(dir=self.directory) as index, self.seen:
            for h in range(end, self.height, -1):
                for prior in self.floors:
                    if h == prior['height']:
                        require(key==prior['root'], 'Conflicting prefix')
                row = self.get(peer, key, 4096)
                native.check_chunk(row,h,profile)
                index.write(key.encode('ascii'))
                key = row['previous']
            if self.target:
                require(key==self.target['root'], 'Not an extension')
            else:
                first = dict(schema='join-native-history-1', profile=profile,
                             **{k:[row[k]] for k in PARTS})
                require(cid(raw(first))==pins['cid'] and self.get(peer,pins['cid'])==first,
                        'Wrong first manifest')
                chain = native.StandardNativeLedger(doc['genesis'], native.c)
                require(native.browser_access.test_network(chain) and chain.chain_id==pins['chain'],
                        'Wrong native network')
            for h in range(self.height+1, end+1):
                index.seek(-(h-self.height)*width, 2)
                key = index.read(width).decode('ascii')
                row = self.get(peer,key,4096)
                seal = self.get(peer,row['seals'])
                cp = self.get(peer,row['checkpoints'])
                receipts = self.get(peer,row['receipts'])
                chain, anchor, ids = native.advance(chain,doc,pins,anchor,seal,cp,receipts,self.seen)
                for prior in self.floors:
                    if prior['height']==h:
                        require(chain.tip==prior['tip'], 'Retained tip conflict')
                if self.receipt and (self.receipt in ids or self.receipt==row['receipts']):
                    require(match is None, 'Receipt ambiguity')
                    match = dict(height=h, ids=ids, cid=row['receipts'], block=chain.tip,
                                 votes=sorted(seal['native_block']['certificate']))
            require(chain.height==end and chain.tip==t['tip'] and anchor==auth, 'Wrong native tip')
        # Any filesystem or SQLite failure is fatal for this process. Recovery replays.
        publish(self.marker, raw(dict(binding=self.binding,target=t)))
        self.chain, self.target, self.anchor = chain, dict(t), anchor
        self.height, self.match, self.profile_id = end, match, profile
        self.floors = [self.target]
        return dict(state='verified_history', current_balance=None, writes=False, target=t,
                    executed=delta, proof=match, bytes_on_disk=self.used,
                    seconds=round(time.monotonic()-start,3))

    def recover(self):
        if self.marker.exists():
            return self.accept(None, json.loads(native.bounded(self.marker))['target'])


def emit(row):
    print(json.dumps(row, separators=(',',':')), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('store', type=Path)
    p.add_argument('pins', type=Path)
    p.add_argument('pin')
    p.add_argument('--quota', type=int, required=True)
    p.add_argument('--receipt')
    p.add_argument('--floor', nargs=2, metavar=('TARGET','SHA256'))
    p.add_argument('--observe', nargs=2, metavar=('TRUST','SHA256'))
    a = p.parse_args()
    pins = native.pinned(a.pins,a.pin)
    floor = native.pinned(Path(a.floor[0]),a.floor[1]) if a.floor else None
    with closing(Follower(a.store,pins,a.quota,a.receipt,floor)) as client:
        if client.marker.exists():
            emit(client.recover())
        if not a.observe:
            require(client.height and (not a.receipt or client.match), 'No verified local receipt or history')
            return
        with closing(Peer('observer.mjs', *a.observe, str(a.store), pins['cid'], pins['chain'])) as peer:
            while True:
                try:
                    t = peer.ask('next',after=client.height,wait=10000)['target']
                    if t is None:
                        emit(dict(state='no_new_head',height=client.height,writes=False))
                        continue
                    emit(dict(state='synchronizing',height=client.height,writes=False))
                    emit(client.accept(peer,t))
                except (ValueError,KeyError,TypeError,IndexError,OverflowError,RecursionError) as exc:
                    emit(dict(state='paused',reason=type(exc).__name__,height=client.height,writes=False))
                    if peer.proc.poll() is not None:
                        raise
                    time.sleep(3)


if __name__=='__main__':
    main()
