"""Unarmed combined TEST only. Numeric observations never feed consensus."""
from contextlib import contextmanager
from contextvars import ContextVar
import os
from struct import Struct
from time import thread_time_ns
from unittest.mock import patch

from exact_ladder import require

# Each process writes only its own slot before advertising its new status.
# Driver reads after full convergence and before the next duty submission.
ROW = Struct("<4Q")
_channel = ContextVar("phase_channel")
_observation = ContextVar("follower_poll", default=None)


@contextmanager
def channel(n):
    fd = os.memfd_create("TEST-poll", os.MFD_CLOEXEC)
    token = _channel.set(fd)
    try:
        os.ftruncate(fd, n * ROW.size)
        yield fd
    finally:
        _channel.reset(token)
        os.close(fd)


def descriptor():
    return _channel.get()


def offset(role, n):
    i = int(role.removeprefix("seat-"))
    require(0 <= i < n and role == f"seat-{i}", "wrong TEST role")
    return i * ROW.size


def read(fd, n, followers):
    return {role: ROW.unpack(os.pread(fd, ROW.size, offset(role, n))) for role in sorted(followers)}


@contextmanager
def instrument(base, store_type, fd, stage):
    from qualification import live_admission
    verify = live_admission.verify_certified
    commit = store_type.commit
    n = stage["operators"]
    require(os.fstat(fd).st_size == n * ROW.size, "wrong TEST channel")

    def checked(ledger, *args, **kwargs):
        sample = _observation.get()
        if sample is None or sample[0].ledger is not ledger:
            return verify(ledger, *args, **kwargs)
        start = thread_time_ns()
        result = verify(ledger, *args, **kwargs)
        # Only the successful verification feeding the installation is timed.
        sample[1] = thread_time_ns() - start
        return result

    def stored(store, *args, **kwargs):
        sample = _observation.get()
        if sample is None or sample[0].store is not store:
            return commit(store, *args, **kwargs)
        start = thread_time_ns()
        result = commit(store, *args, **kwargs)
        sample[2] = thread_time_ns() - start
        return result

    class Metered(base):
        def poll(self):
            h = self.ledger.height + 1
            if self.active or not stage["first"] <= h <= stage["last"]:
                return super().poll()
            token = _observation.set([self, 0, 0, h])
            try:
                return super().poll()
            finally:
                _observation.reset(token)

        def _report(self):
            sample = _observation.get()
            if (sample is not None and sample[0] is self and self.ledger.height == sample[3]
                    and not self.active):
                raw = ROW.pack(self.ledger.height, os.getpid(), sample[1], sample[2])
                require(os.pwrite(fd, raw, offset(self.identity, n)) == ROW.size, "short phase write")
            return super()._report()

    with patch.object(live_admission, "verify_certified", checked), patch.object(store_type, "commit", stored):
        yield Metered


def account(rows, h, pids, adjacent, served, elapsed):
    """Check only against independently reconstructed committees and runtime PIDs."""
    require(type(rows) is dict and rows.keys() == pids.keys() - adjacent, "wrong follower set")
    verified = committed = stores = 0
    for role, row in rows.items():
        require(type(row) is list and len(row) == 4 and all(type(v) is int for v in row)
                and row[:2] == [h, pids[role]], "wrong phase identity")
        v, c = row[2:]
        require(v > 0 and c >= 0 and v+c <= elapsed and (role not in served or c > 0),
                "invalid follower CPU or missing enrolled commit")
        verified += v
        committed += c
        stores += int(c > 0)
    return len(rows), verified, stores, committed
