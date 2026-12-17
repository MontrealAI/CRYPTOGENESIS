"""Keyless incremental TEST publication. No ingress, signing, head renewal or network."""
import json
import shutil
import time

from follow import Follower, LIMIT, PARTS, cid, native, publish, raw, require
from proof_mirror import local


class Publisher:
    """One exclusive local writer. Inputs are canonical public bytes from a certified exporter.

    Readers consume only an accepted head and its reachable CIDs. Never expose the
    private staging directory. On any failure discard this process and recover.
    """
    def __init__(self, folder, pins, profile, quota, receipt=None, floor=None):
        require(type(profile) is bytes and len(profile) <= LIMIT, 'Profile bound')
        doc = json.loads(profile)
        require(raw(doc) == profile and set(doc) == {'chain','genesis','pin','policy'} and
                doc['chain'] == pins['chain'] and doc['pin'] == pins['pin'], 'Profile identity')
        self.stopped = True
        self.reader = f = Follower(folder, pins, quota, receipt, floor)
        try:
            if f.marker.exists():
                f.recover()
                require(f.profile_id == cid(profile), 'Wrong recovered profile')
            else:
                require(floor is None, 'Missing retained history')
                f.chain = native.StandardNativeLedger(doc['genesis'], native.c)
                require(native.browser_access.test_network(f.chain) and
                        f.chain.chain_id == pins['chain'], 'Wrong TEST chain')
                native.history.require_dual_family_witnesses(doc['policy'])
                f.profile_id = cid(profile)
            self.profile = profile
            self.doc = doc
            self.stopped = False
        except BaseException:
            self.close()
            raise

    def close(self):
        self.stopped = True
        self.reader.close()

    def append(self, row):
        require(not self.stopped, 'Restart and verify before retry')
        self.stopped = True
        f = self.reader
        start = time.monotonic()
        require(type(row) is dict and set(row) == set(PARTS) and all(
            type(b) is bytes and 0 < len(b) <= LIMIT for b in row.values()), 'Public proof row required')
        values = {k: json.loads(row[k]) for k in PARTS}
        require(all(raw(values[k]) == row[k] for k in PARTS), 'Noncanonical proof')
        height = f.height + 1
        refs = {k: cid(row[k]) for k in PARTS}
        chunk = dict(schema='node-native-chunk-1', height=height, profile=f.profile_id,
                     previous=f.target['root'] if f.target else None, **refs)
        native.check_chunk(chunk, height, f.profile_id)
        objects = [row[k] for k in PARTS] + [raw(chunk)]
        if height == 1:
            first = raw(dict(schema='join-native-history-1', profile=f.profile_id,
                             **{k: [refs[k]] for k in PARTS}))
            require(cid(first) == f.pins['cid'], 'Wrong first root')
            objects.extend((first, self.profile))

        # Only the PRE-block roster may authorize this transition. Native advance
        # checks rounds, signatures, witnesses, ancestry, execution and every
        # settlement. The observed vote list is diagnostic, never authorization.
        before = sorted(f.chain.state['validators'])
        quorum = f.chain.quorum
        with f.seen:
            chain, anchor, ids = native.advance(f.chain, self.doc, f.pins, f.anchor,
                values['seals'], values['checkpoints'], values['receipts'], f.seen)
            votes = sorted(values['seals']['native_block']['certificate'])
            require(set(votes) <= set(before), 'Inactive seat')
            target = dict(schema='node-native-target-1', first=f.pins['cid'], chain=chain.chain_id,
                          height=height, root=cid(raw(chunk)), tip=chain.tip)
            native.validate(target, f.pins)
            match = f.match
            if f.receipt and (f.receipt in ids or f.receipt == refs['receipts']):
                require(match is None, 'Receipt ambiguity')
                match = dict(height=height, ids=ids, cid=refs['receipts'], block=chain.tip, votes=votes)
            # Crashes may leave verified blobs without a head. Reuse only exact
            # content. No partial height or changed head is announced.
            pending = {}
            for data in objects:
                key = cid(data)
                path = f.directory/key
                if path.exists() or path.is_symlink():
                    require(local(f.directory, key) == data, 'Stored object changed')
                else:
                    pending[path] = data
            size = sum(map(len, pending.values()))
            require(f.used + size <= f.quota, 'Archive quota')
            require(shutil.disk_usage(f.directory).free >= f.reserve + size, 'Disk reserve')
            for path, data in pending.items():
                publish(path, data)
        publish(f.marker, raw(dict(binding=f.binding, target=target)))
        f.used += size
        f.height, f.target, f.anchor, f.chain, f.match = height, target, anchor, chain, match
        self.stopped = False
        event = dict(state='verified_history', current_balance=None, writes=False, target=dict(target),
                     executed=1, proof=match, bytes_on_disk=f.used,
                     seconds=round(time.monotonic()-start, 3))
        audit = dict(height=height, prior=before, native_quorum=quorum, votes=votes,
                     roster=sorted(chain.state['validators']), transactions=ids,
                     receipt=refs['receipts'], new_objects=len(pending), new_bytes=size)
        return event, audit
