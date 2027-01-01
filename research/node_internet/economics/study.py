"""Conditional research, no network, custody, authorization or ledger effects."""
from service import example
from functools import lru_cache
from hashlib import sha256
import json
from math import ceil, comb, expm1, fsum, log1p
from pathlib import Path

BASE = Path(__file__).resolve().parent
PINS = {"inputs.json": "5863f77ef6405c33ad83a1cc87afc40ce9bc88c333fd8487d551fe815ec861ba",
        "sources.json": "6bd9a682fb1a5eef2f1d0506bf3c78b77323b501dea5964a369fa55d3cb93e90"}


def load(directory=BASE):
    for name, pin in PINS.items():
        raw = (directory / name).read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError(name)
        if name == "inputs.json":
            inputs = json.loads(raw)
    return inputs


@lru_cache(None)
def distribution(n, p):
    return tuple(comb(n, k) * p**k * (1-p)**(n-k) for k in range(n+1))


def exceed(n, p, threshold):
    return fsum(distribution(n, p)[max(0, threshold):])


def any_loss(p, draws):
    return -expm1(draws * log1p(-p)) if p < 1 else 1.0


def risk(n, control, domain, extra, term, horizon=360, shock=.01, down=.02):
    """One dependency shared by a fixed subset. Daily disruptions, periodic redraw."""
    if n < 1 or term < 1 or horizon % term or not (0 <= extra <= n):
        raise ValueError("term or size")
    q = 2*n//3 + 1
    bad = distribution(n, control)

    def lapse(k, disabled):
        online = n-k-disabled
        return exceed(online, down, online-q+1)

    def term_lapse(k, days):
        healthy = n-k
        no_event = lapse(k, 0)
        return fsum(weight * any_loss((1-shock)*no_event + shock*lapse(k, lost), days)
                    for lost, weight in enumerate(distribution(healthy, domain)))

    # One targeted defection persists through the term, selected before hosting is drawn.
    def integrated(days):
        return fsum(w * term_lapse(min(n, k+extra), days) for k, w in enumerate(bad))

    failure = any_loss(integrated(term), horizon//term)
    expected = horizon * integrated(1)
    no_guarantee = exceed(n, control, 2*q-n-extra)
    return dict(n=n, q=q, term=term, draws=horizon//term,
                horizon_shortfall=round(failure, 12),
                mean_days_short=round(expected, 12),
                mean_days_given_shortfall=round(expected/failure, 8) if failure else None,
                horizon_intersection_exposed=round(any_loss(no_guarantee, horizon//term), 12),
                assigned_seats=n*(horizon//term))


def committee():
    profiles = {"spread": (.10, .05, 0), "shared": (.10, .35, 0),
                "concentrated_votes": (.20, .05, 0), "one_defection": (.10, .05, 1)}
    return {name: [risk(n, *params, d) for n in (19, 20, 22, 32, 49, 77, 115)
                   for d in (1, 30, 360)] for name, params in profiles.items()}


def schedule(counts, mode, cap, outage=(), price=8):
    """FIFO whole-batch service, at most one slot per tick, one tick of voluntary slack."""
    if cap < 1 or any(type(x) is not int or x < 0 for x in counts):
        raise ValueError("load")
    arrival = [t for t, n in enumerate(counts) for _ in range(n)]
    total = len(arrival)

    @lru_cache(None)
    def step(t, done):
        if done == total:
            return 0, ()
        if t in outage:
            return step(t+1, done)
        take = min(cap, sum(at <= t for at in arrival[done:]))
        if not take:
            return step(t+1, done)
        end = done+take
        wait = tuple(t-at for at in arrival[done:end])
        rest, waits = step(t+1, end)
        dispatch = 1+rest, (wait,)+waits
        if wait[0] >= 1 or mode == "immediate":
            return dispatch
        if mode == "full_or_due":
            return dispatch if take == cap else step(t+1, done)
        if mode == "adaptive":
            # Predict one more burst of the current size. Never hold a backlog.
            # A saved future block is worth at most price delay units.
            if 2*take <= cap and take < price:
                return step(t+1, done)
            return dispatch
        if mode == "deadline":
            return step(t+1, done)
        if mode == "lookahead":
            def loss(x):
                return price*x[0]+sum(map(sum, x[1]))
            return min(dispatch, step(t+1, done), key=loss)
        raise ValueError(mode)

    return step(0, 0)


def queues(orders, cap, stress=True):
    rows = []
    for scale, lost in ([(1, ()), (1, (3, 4)), (2, ()), (2, (3, 4))] if stress else [(1, ())]):
        for policy in ("immediate", "deadline", "full_or_due", "adaptive", "lookahead"):
            samples, blocks = [], 0
            for series in orders:
                b, waits = schedule([x*scale for x in series], policy, cap, lost)
                blocks += b
                samples.extend(w for group in waits for w in group)
            samples.sort()
            rows.append(dict(scale=scale, outage=list(lost), policy=policy,
                             served=len(samples), blocks=blocks, delay=sum(samples),
                             p95=samples[ceil(.95*len(samples))-1], maximum=max(samples),
                             late=sum(w > 1 for w in samples),
                             score=8*blocks+sum(samples)))
    return rows


def demand(paths, cap):
    out = {}
    for case, p in paths.items():
        r = {}
        for period in ("century", "millennium"):
            h = p[period]
            minimum = (h["instructions"]+cap-1)//cap
            r[period] = dict(**h, same_size_min_blocks=minimum,
                             additional_blocks_if_required=max(0, minimum-h["blocks"]))
        tail = p["tail"]
        r["tail"] = dict(**tail,
                         quote_gap_at_1pct=max(0, tail["quote"]-tail["cash"]//100),
                         quote_gap_at_all=max(0, tail["quote"]-tail["cash"]),
                         uncovered_service_months=tail["months"]-tail["verified"])
        out[case] = r
    return out


def report(d):
    native = d["native"]
    cap = native["direct"]["native_max"]
    seal = sum(map(sum, native["frames"]))
    recovery = native["recovery"]
    rows = d["orders"]["demand"]
    return dict(scope="Offline comparison only. No new finality, funding or authorization.",
                assumptions=dict(time="360 daily trials", term_days=[1,30,360],
                    shared_failure_per_day=.01, independent_failure_per_day=.02,
                    default_withholding_weight=.10, concentrated_weight=.20,
                    default_dependency_share=.05, shared_dependency_share=.35,
                    one_defection_extra_seats=1, queue_price_per_batch=8, queue_cap=cap,
                    queue_timeout_ticks=1, sparse_arrivals=[1,1,0,1,0,1,1,0]),
                historical=dict(proof_bytes=seal, recovered_copies=recovery["total_replicas"],
                                http_response_bytes=recovery["total_http_bytes"],
                                distinct_original_transfers=recovery["receipt_count"]),
                matched_http={key: d[key] for key in ("delta", "reclaim")},
                queue=queues(rows, cap), sparse=queues([[1,1,0,1,0,1,1,0]], cap, False),
                coverage=example(), committees=committee(), FAST=demand(d["fast"], cap))


if __name__ == "__main__":
    print(json.dumps(report(load()), indent=2, sort_keys=True))
