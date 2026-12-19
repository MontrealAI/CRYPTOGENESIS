"""Opt-in, local, signer-free admission. Retain the existing publisher and freshness checks."""
import shutil


class Capacity:
    def __init__(self, spool, *, reserve, sponsor_floor):
        if type(reserve) is not int or reserve <= 0 or type(sponsor_floor) is not int or sponsor_floor < 0:
            raise ValueError('Invalid reserve')
        self.spool = spool
        self.reserve = reserve
        self.sponsor_floor = sponsor_floor
        self.snapshot = None

    def refresh(self, primary, replica):
        # Invoke after native replay outside the request handler, under one writer.
        self.snapshot = None
        if (primary.path.samefile(replica.path) or not primary.floor()
                or primary.floor() != replica.floor() or primary.pins != replica.pins):
            raise ValueError('Missing verified replica')
        chain = primary.chain
        accounts = chain.state['accounts']
        balance = accounts['sponsor']['balance']
        grants = min(max(0, balance-self.sponsor_floor)//114,
                     max(0, chain.account_capacity-len(accounts)))
        self.copies = tuple((a, a.identity) for a in (primary, replica))
        if not self.available():
            raise ValueError('Unavailable or changed proof storage')
        self.snapshot = (chain.chain_id, chain.height, primary.legacy_root(), grants)

    def available(self):
        return all(mark is not None and mark == archive.identity == archive.availability()
                   for archive, mark in self.copies)

    def allows(self, rows, grant):
        if self.snapshot is None or not rows:
            return False
        if not self.available():
            self.snapshot = None
            return False
        chain, height, root, grants = self.snapshot
        return (len(rows) == height and rows[-1]['height'] == height and
                rows[-1]['chain'] == chain and rows[-1]['cid'] == root and
                (not grant or grants > 0) and shutil.disk_usage(self.spool).free >= self.reserve)


class RehearsalBinding:
    """Explicit lab composition, never selected by the installed private service."""
    def __init__(self, original, capacity, primary, replica, expected):
        self.original = original
        self.spool = original.spool
        self.capacity = capacity
        self.primary = primary
        self.replica = replica
        self.expected = expected
        self.ceiling = None

    def open(self, session):
        if (not self.expected or self.primary.floor() != self.expected or
                self.primary.pins != session['pins'] or self.capacity.spool != self.spool):
            raise ValueError('Wrong rehearsal boundary')
        self.capacity.refresh(self.primary, self.replica)
        return self.original.open(session)
