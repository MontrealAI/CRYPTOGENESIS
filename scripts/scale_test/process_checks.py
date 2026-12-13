"""Unarmed installed TEST control. Pipeline only read-only worker exit checks.

No signal, observation, status, voting, signing, evidence or deadline batching.
Used on one synchronous controller thread with one private launcher pipe.
"""
from contextlib import contextmanager
import json
import os
from unittest.mock import patch


def groups(entries, bound):
    # One entire request bundle fits in an empty atomic pipe write. Replies
    # are shorter than the requests. Drain them all before the next bundle.
    batch = []
    size = 0
    for role, worker in entries:
        pid = worker.pid
        if type(pid) is not int or pid <= 0:
            raise ValueError("invalid child identity")
        line = '{"operation":"poll","pid":%d}\n' % pid
        if len(line) > bound:
            raise ValueError("a single check exceeds the atomic write bound")
        if size + len(line) > bound:
            yield batch
            batch = []
            size = 0
        batch.append((role, line))
        size += len(line)
    if batch:
        yield batch


def check(campaign, peers, reason):
    entries = tuple(peers.peers.items())
    if not entries:
        return
    pool = entries[0][1].pool
    if any(worker.pool is not pool for _, worker in entries):
        raise campaign.LedgerError("mixed TEST launchers")
    server = pool.server
    bound = min(os.fpathconf(f.fileno(), "PC_PIPE_BUF") for f in (server.stdin, server.stdout))
    for batch in groups(entries, bound):
        payload = "".join(line for _, line in batch)
        if server.stdin.write(payload) != len(payload):
            raise campaign.LedgerError("short TEST launcher write")
        server.stdin.flush()
        answers = [server.stdout.readline() for _ in batch]
        # Any missing/malformed response invalidates this pass, including
        # responses after the first worker that exited.
        failures = []
        for (role, _), line in zip(batch, answers, strict=True):
            if not line.endswith("\n"):
                raise campaign.LedgerError("the private TEST worker launcher stopped")
            status = json.loads(line)
            if status is not None:
                if type(status) is not int or not -127 <= status <= 255:
                    raise campaign.LedgerError("invalid TEST exit code")
                failures.append((role, status))
        if failures:
            role, status = failures[0]
            diagnostic = (peers.private / f"{role}.log").read_text().splitlines()[-1:]
            raise campaign.LedgerError(f"{role} exited with {status} at {reason}: {diagnostic}")


@contextmanager
def installed(campaign):
    """Scope to a matched experiment. Install inside the TEST launcher binding,
    before the diagnostic wait wrapper. All other launchers use the original.
    """
    original = campaign.Peers.wait

    def waiting(peers, predicate, reason):
        workers = tuple(peers.peers.values())
        if not workers or any(type(w) is not campaign.SharedOperator or
                              type(w.pool) is not campaign.OperatorPool or
                              w.pool is not workers[0].pool for w in workers):
            return original(peers, predicate, reason)
        now = campaign.monotonic()
        while campaign.monotonic() - now < 100:
            check(campaign, peers, reason)
            result = predicate()
            if result:
                return result
            campaign.sleep(.07)
        raise campaign.LedgerError(f"TEST operators did not complete {reason}")

    with patch.object(campaign.Peers, "wait", waiting):
        yield
