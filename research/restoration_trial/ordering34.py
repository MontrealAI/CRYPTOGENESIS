"""Discrete event TEST model. Visibility, priority eligibility and randomness are inputs."""
import hashlib
import json
import random
from statistics import median
from typing import NamedTuple


class Request(NamedTuple):
    serial: int
    sent: int
    seen: tuple
    urgent: bool
    fee: int
    tenant: int
    targeted: bool


def workload(seed, demand, failed):
    rng = random.Random(seed)
    out = []
    for tick in range(60):
        for _ in range(demand * (3 if 24 <= tick < 30 else 1)):
            tenant = int(rng.random() ** 2 * 50)
            victim = tenant in (2, 5, 9)
            arrivals = [tick + rng.choice((0, 0, 1, 2, 4)) for _ in range(4)]
            seen = tuple(None if victim and route < failed else t for route, t in enumerate(arrivals))
            out.append(Request(len(out), tick, seen, rng.random() < .05,
                               min(100, int(rng.paretovariate(1.6))), tenant, victim))
    return out


def admission(r):
    # Third independent observation. Two lost paths cannot be repaired by one observer.
    times = sorted(t for t in r.seen if t is not None)
    return times[2] if len(times) >= 3 else float("inf")


def order(requests, policy, seed):
    def key(r):
        arrival = admission(r)
        tie = hashlib.sha256(f"{seed}/{r.serial}".encode()).digest()
        return (not r.urgent, {"fee": (-r.fee, arrival), "fifo": (arrival, r.serial),
                               "batch": (arrival, tie)}[policy])
    return sorted(requests, key=key)


def audit(eligible, proposed, capacity, seed):
    # Reconstruct the policy without using the proposer ordering function.
    ranks = {}
    for row in eligible:
        times = [t for t in row.seen if t is not None]
        if len(times) < 3 or row.serial in ranks:
            raise ValueError("missing or duplicate receipt")
        token = ("%s/%s" % (seed, row.serial)).encode()
        ranks[row.serial] = (0 if row.urgent else 1, sorted(times)[2], hashlib.sha256(token).hexdigest())
    expected = sorted(eligible, key=lambda row: ranks[row.serial])[:capacity]
    if expected != proposed:
        raise ValueError("hold proposal for review, preserve certified history")


def run(seed, demand, failed, policy):
    rows = workload(seed, demand, failed)
    pending = sorted(rows, key=admission, reverse=True)
    pool, done = [], []
    for tick in range(64):
        while pending and admission(pending[-1]) <= tick:
            pool.append(pending.pop())
        pool = order(pool, policy, seed)
        batch, pool = pool[:32], pool[32:]
        done.extend((tick, r) for r in batch)
    waits = sorted(t - r.sent for t, r in done)
    return dict(policy=policy, seed=seed, demand=demand, suppressed_routes=failed, offered=len(rows),
                included=len(done), targeted=sum(r.targeted for r in rows),
                targeted_included=sum(r.targeted for _, r in done), unseen=len(pending),
                median=median(waits), p95=waits[int(.95*len(waits))], fees=sum(r.fee for _, r in done),
                largest_tenant=max(sum(r.tenant == k for _, r in done) for k in range(50)),
                urgent_included=sum(r.urgent for _, r in done))


if __name__ == "__main__":
    print(json.dumps([run(seed, demand, failed, policy) for seed in (17, 43, 99)
                      for demand in (16, 32, 48) for failed in (0, 1, 2)
                      for policy in ("fifo", "fee", "batch")], indent=2))
