"""One disposable TEST chain. Exercise native journals and timeouts with no network signer."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
LIVE = HERE.parents[3]
CONT = LIVE/'continuous'
MESH = CONT/'mesh'
sys.path[:0] = list(map(str, [LIVE/'restart', CONT, LIVE, LIVE.parent, LIVE.parents[1]/'web', LIVE.parents[5]]))
from exchange import Exchange
from intake import request_id
from service import write
from proof_mirror import cid, raw, publish, PARTS, require, LIMIT
from port import SEATS, Seat, policy, digest, submission, transaction_id, history, c
from qualification.distributed_peer import leader

QUOTA = 64 << 20


def step(group, frames):
    out = {s.identity: s.step([f for n, f in frames.items() if n != s.identity]) for s in group}
    frames.update({n: r['frame'] for n, r in out.items()})
    return next((r['seal'] for r in out.values() if r['seal']), None)


class Trial:
    def __init__(self, root, fronts, app):
        self.root, self.app = root, app
        self.link = Exchange(root/'spool', Path.cwd(), write)
        self.roles = runpy.run_path(str(MESH/'passage/native/build.py'))['load_roles'](fronts/'web')
        self.seats = {n: Seat(n) for n in SEATS}
        parties = {n: self.roles['Party'](n) for n in sorted(self.roles['PARTIES'])}
        self.sponsor = parties['sponsor']
        self.council = self.roles['StagedCouncil'](
            {n: policy(s.keys) for n, s in self.seats.items()},
            {n: policy(p.keys) for n, p in parties.items()})
        self.profile = {k: v for k, v in self.council.profile().items() if k not in ('seals','checkpoints')}
        require(self.roles['browser_access'].test_network(self.council.current), 'TEST only')
        self.doc = dict(self.profile, seals=[], receipts=[], checkpoints=[])
        for seat in self.seats.values():
            seat.bind(self.profile)
        self.manifest = dict(schema='join-native-history-1', profile=cid(raw(self.profile)),
                             seals=[], checkpoints=[], receipts=[])
        self.export = None

    def close(self):
        self.link.close()
        for s in self.seats.values():
            if s.db is not None:
                s.db.close()
            s.store.close()
            s.queue.close()
        if self.export:
            self.export.stdin.close()
            require(self.export.wait(timeout=30) == 0, 'Stopped publisher')

    def certify(self, item, missing, gap=False, incoming=None):
        lab = self.council
        ch = lab.current
        h, start = ch.height + 1, time.monotonic()
        roster = sorted(ch.state['validators'])
        require(sorted(self.seats) == roster and len(roster) == 4 and ch.quorum == 3, 'Wrong roster')
        excluded = self.seats[missing]
        active = [self.seats[n] for n in roster if n != missing]
        require(all(s.ledger.tip == ch.tip and s.db is None for s in self.seats.values()), 'Missing prefix')
        # Exclude the seat before intent admission. Reopen only its own store after decision.
        excluded.queue.close()
        excluded.store.close()
        group = active[:2] if gap else active
        for s in group:
            s.start(item)
        frames = {}
        if gap:
            state = ch.state_commitment()
            self.link.emit('feed', raw(dict(self.link.pulse, online=2, pending=transaction_id(item))))
            for _ in range(12):
                require(step(group, frames) is None and all(s.ledger.tip == ch.tip and
                        s.ledger.state_commitment() == state and s.peer.decision is None
                        for s in group), 'Decision below quorum')
                time.sleep(.2)
            require(all(('prevote', 0) in s.peer.own for s in group), 'No actual voting attempt')
            publish(self.root/'gap', raw(dict(height=ch.height, tx=transaction_id(item), tip=ch.tip)))
            until = time.monotonic() + 90
            while not (self.root/'recover').is_file():
                require(time.monotonic() < until, 'Missing UI observation')
                time.sleep(.1)
            active[2].start(item)
            self.link.emit('feed', raw(dict(self.link.pulse, beat=int(time.time()*1000),
                                             pending=transaction_id(item))))
        while True:
            seal = step(active, frames)
            if seal:
                break
            require(time.monotonic() - start < 105, 'Quorum unavailable')
            time.sleep(.12)
        block = seal['native_block']
        required = {s.identity for s in active}
        for votes in [block['certificate'], seal['prevotes']['signatures'], seal['precommits']['signatures']]:
            require(set(votes) == required, 'Wrong voting set')
        round_no = int(missing == leader(roster, 0, h))
        require(block['body']['transactions'] == [item] and seal['proposal']['round'] == round_no and
                seal['proposal']['validator'] == leader(roster, round_no, h) and
                len(seal['timeouts']) == round_no, 'Wrong proposal or timeout')
        for s in active:
            s.finish(seal)
        cp = lab.advance(seal)
        require(all(s.ledger.tip == lab.current.tip for s in active), 'Different tips')
        tx = transaction_id(item)
        packet = submission.browser_settlement(lab.current, cp, lambda _: block['body'], tx, h,
                                                at_unix=cp['statement']['issued_at'])
        row = dict(seals=seal, checkpoints=cp, receipts=[dict(packet=packet, certificate=block['certificate'])])
        for k in PARTS:
            self.doc[k].append(row[k])
            self.manifest[k].append(cid(raw(row[k])))
        self.project(row)
        # Never fabricate a round file for an absent voter. Only certified catch-up is legal.
        if incoming:
            require(missing not in lab.current.state['validators'] and
                    incoming.identity in lab.current.state['validators'], 'No authorized replacement')
            del self.seats[missing]
            incoming.bind(self.doc)
            self.seats[incoming.identity] = incoming
            require(incoming.ledger.tip == lab.current.tip, 'Successor did not verify the prefix')
            print('replaced', missing, incoming.identity, h, tx, flush=True)
            return
        excluded._open()
        require(excluded.ledger.tip == ch.tip and not (excluded.path_base/f'round-{h}.db').exists(),
                'Unexpected participation')
        require(excluded.catchup(seal) == lab.current.tip, 'Catch-up failed')
        print('certified', h, missing, 'round', round_no, tx, round(time.monotonic()-start, 3), flush=True)

    def project(self, row):
        """Send only public proofs to the separate signer-free verifier before showing any progress."""
        lab = self.council
        h = lab.current.height
        root = cid(raw(self.manifest))
        if h == 1:
            self.pins = dict(chain=self.profile['chain'], height=1, pin=self.profile['pin'], cid=root,
                             head=digest(row['checkpoints']), tip=lab.current.tip)
            d = self.root/'verified'
            write(d/'pins.json', raw(self.pins))
            write(d/'profile.json', raw(self.profile))
            self.export = subprocess.Popen([sys.executable, '-I', '-B', HERE.parent/'forward.py',
                  self.app, d, d/'pins.json', d/'profile.json', digest(self.pins), '--quota', str(QUOTA)],
                  stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.export.stdin.write(raw(row)+b'\n')
        self.export.stdin.flush()
        event = json.loads(self.export.stdout.readline())
        target = event['target']
        require(target['height'] == h and target['tip'] == lab.current.tip and
                target['chain'] == self.pins['chain'] and event['state'] == 'verified_history' and
                not event['writes'] and event['current_balance'] is None, 'Independent proof mismatch')
        saved = dict(doc=self.doc, pins=self.pins, root=root, manifest=self.manifest)
        blocks = {self.manifest[k][-1]: raw(row[k]).decode() for k in PARTS}
        blocks[root] = raw(self.manifest).decode()
        require(all(len(v.encode()) <= LIMIT for v in blocks.values()), 'Gateway object limit')
        if h == 1:
            blocks[self.manifest['profile']] = raw(self.profile).decode()
            write(Path('reader.json'), raw(dict(root=root, pins=self.pins, blocks=blocks)))
            self.link.certified(saved)
        else:
            self.link.append(saved, blocks)
        self.saved = saved
        self.link.ready(saved, row['checkpoints'])
        write(self.root/'target.json', raw(target))

    def wait(self, path):
        start = last = time.monotonic()
        while not path.is_file():
            if (self.root/'stop').exists():
                return False
            now = time.monotonic()
            require(now - start < 300, 'Idle limit')
            if now - last >= 10:
                lab = self.council
                issued = int(time.time())
                statement = dict(self.doc['checkpoints'][-1]['statement'], issued_at=issued,
                                 valid_until=issued+lab.wp['maximum_age_seconds'])
                bundle = history.assemble([history._sign(n, lab.wk[n], statement, lab.wp, c)
                           for n in list(lab.wk)[:lab.wp['witness_threshold']]])
                history.authenticate(lab.wp, self.profile['pin'], bundle, at_unix=int(time.time()),
                                     minimum_height=lab.current.height, backend=c)
                self.link.ready(self.saved, bundle)
                last = now
            time.sleep(.1)
        return True

    def run(self):
        self.certify(self.council.stage('compute', dict(scope='disposable quorum TEST')), 'seat-d')
        # Three grants, four missing proposers, then an actual two-voter interruption.
        for h, missing in enumerate(('a','b','c', *'abcd', 'd', None, 'a'), 2):
            if h == 10:
                require(self.wait(self.root/'replace'), 'Missing handoff')
                new = Seat('seat-e')
                motion = self.council.motion('seat-e', 'seat-d', policy(new.keys))
                self.certify(self.council.approve(motion, new.prove(motion)), 'seat-d', incoming=new)
                continue
            if not self.wait(self.link.inbox):
                return
            require(self.link.take(), 'No browser request')
            data = Path('inbox').read_bytes()
            rec = json.loads(data)
            key = 'request' if h <= 4 else 'intent'
            require(raw(rec) == data and set(rec) == {'id','key','item'} and rec['key'] == key and
                    rec['id'] == request_id(key, rec['item']) and
                    rec['item']['body']['kind'] == ('sponsor_account' if h <= 4 else 'transfer'), 'Scope')
            self.sponsor.current = self.council.current
            self.roles['actor'] = self.sponsor
            item = self.roles['dispatch']('admission', key, rec['item'])
            require(item is not None, 'Native admission refused')
            self.link.respond(raw(dict(status='pending', tx=transaction_id(item))))
            self.certify(item, 'seat-'+missing, gap=h == 9)
            Path('inbox').unlink()
            self.link.inbox.unlink()
        self.wait(self.root/'stop')


if __name__ == '__main__':
    os.umask(0o077)
    require(__debug__, 'Run with assertions')
    root, fronts, app = map(Path, sys.argv[1:])
    os.chdir(root/'private')
    fixture = Trial(root, fronts, app)
    try:
        fixture.run()
    finally:
        fixture.close()
