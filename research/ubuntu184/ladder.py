"""Deterministic open-loop offers and descriptive arithmetic. No protocol verdict."""
import argparse
from fractions import Fraction
from hashlib import sha256, sha384, sha3_384
import json
from math import ceil

NS = 10**9
RUNGS = (7, 25, 37, 64, 100)
SYSTEMS = ('sovereign', 'ethereum')
SECONDS = 1024
DRAIN = 300
DEADLINES = {'payment': 240, 'job': 270, 'refund': 270}
WORK = ('idle', 'payment', 'job', 'refund')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(obj):
    return sha256(encode(obj)).hexdigest()


def digest(domain, value):
    msg = b'CRYPTOGENESIS/digest/v1\0' + domain.encode('ascii') + b'\0' + encode(value)
    return sha384(msg).hexdigest() + ':' + sha3_384(msg).hexdigest()


def offer(name, kind, i, due):
    if kind == 'payment':
        hot = (i // 8) % 2
        return dict(id=name, kind='hot' if hot else 'local', actor=('alice', 'bob')[i % 2],
                    to='carol' if hot else ('carol', 'dave')[(i // 2) % 2],
                    amount=1+int(digest('w1-transfer', name)[:12], 16) % 37, due_ns=due)
    spec = digest('w1-sort-ascending', [name, 20])
    evidence = digest('w1-delivery', [spec, sorted(int(spec[j:j+4], 16) for j in range(0, 96, 4))])
    return dict(id=name, kind='paid' if kind == 'job' else 'refund', actor='sponsor',
                to='worker' if kind == 'job' else 'sponsor', amount=20, spec=spec, due_ns=due,
                evidence=evidence, verdict=digest('w1-accepted', [name, evidence, True]))


def schedule(kind, repeat, step=0, pilot=False):
    check(kind in WORK and type(repeat) is int and 1 <= repeat <= 3, 'case')
    check(type(step) is int and 0 <= step <= 10 and (kind in ('payment', 'job') or step == 0), 'load')
    check(not pilot or (step == 0 and repeat == 1), 'single calibration')
    if kind == 'idle':
        return []
    if pilot:
        count = 34 if kind == 'payment' else 1
    elif kind == 'refund':
        count = 1
    else:
        count = (128 if kind == 'payment' else 32) << step
    # Inputs are identical across systems, roster sizes, topologies and overlapping load prefixes.
    label = 'pilot' if pilot else f'r{repeat}'
    return [offer(f'v184-{label}-{kind}-{i}', kind, i, i*NS if pilot else i*SECONDS*NS//count)
            for i in range(count)]


def order(n, repeat, stacks=1):
    check(n in RUNGS and repeat in (1, 2, 3), 'rung/repeat')
    index = (1, 2, 4, 7, None).index(stacks)
    return list(SYSTEMS[::(-1 if (5*RUNGS.index(n)+index+repeat) % 2 == 0 else 1)])


def outages(n):
    # For the hypothetical equal-weight, full-voting roster only. Recalculate on live power.
    check(n in RUNGS, 'rung')
    block = n - (2*n//3+1) + 1
    eth_block = n - ceil(Fraction(2*n, 3)) + 1
    return dict(degraded=round(Fraction(n, 5)), below_both=max(block, eth_block),
                native_threshold=2*n//3+1, eth_threshold=ceil(Fraction(2*n, 3)))


def manifest():
    traces = []
    for repeat in (1, 2, 3):
        for k in WORK:
            for step in range(5 if k in ('payment', 'job') else 1):
                rows = schedule(k, repeat, step)
                traces.append(dict(repeat=repeat, workload=k, step=step, offers=len(rows),
                                   sha256=pin(rows)))
    return dict(scope='prospective, no dispatch or score', seconds=SECONDS, drain_s=DRAIN,
                deadline_s=DEADLINES, pilot={k: pin(schedule(k, 1, pilot=True)) for k in WORK},
                traces=traces, cells=[dict(n=n, stacks=stacks, mode='matched' if stacks else 'best-supported',
                    status='HOLD_UNMEASURED', order=[order(n, r, stacks) for r in (1, 2, 3)],
                    equal_weight_only=outages(n)) for n in RUNGS for stacks in (1, 2, 4, 7, None)])


def metrics(expected, rows, seconds, cpu_us):
    """Input must come from a recipient replay. Missing final rows remain pending.

    The denominator is the fixed offer interval. CPU is service plus entire drain.
    Timing is local and unsigned. This function can never confer a pass.
    """
    check(type(cpu_us) is int and cpu_us >= 0 and type(seconds) is int and seconds > 0, 'units')
    by_id = {r['id']: r for r in expected}
    check(len(by_id) == len(expected), 'duplicate planned id')
    check(all(type(r['due_ns']) is int and 0 <= r['due_ns'] < seconds*NS for r in expected), 'offer time')
    check(len({{'local':'pay', 'hot':'pay'}.get(o['kind'], o['kind']) for o in expected}) <= 1,
          'separate workloads')
    seen, txs, latency, queue = set(), set(), [], []
    late = cutoff = refunds = timely = in_window = 0
    end = seconds*NS
    for row in rows:
        rid = row['id']
        check(rid in by_id and rid not in seen, 'duplicate or unsolicited outcome')
        o = by_id[rid]
        check(encode({k: row[k] for k in o}) == encode(o), 'schedule mismatch')
        k = o['kind']
        steps = {'paid': 5, 'refund': 2, 'hot': 1, 'local': 1}[k]
        ids = row['txs']
        check(type(ids) is list and len(ids) == len(row['heights']) == steps
              and all(type(t) is str and t and t.lower() not in txs for t in ids)
              and len({t.lower() for t in ids}) == steps, 'transaction reuse or missing steps')
        txs.update(t.lower() for t in ids)
        check(all(type(h) is int and h > 0 for h in row['heights'])
              and sorted(row['heights']) == row['heights'], 'height order')
        due, sent, final = (row[key] for key in ('due_ns', 'sent_ns', 'final_ns'))
        check(all(type(t) is int for t in (due, sent, final))
              and due <= sent < final <= end+DRAIN*NS, 'clock or drain')
        seen.add(rid)
        dt = final - due
        latency.append(dt)
        queue.append(sent-due)
        cutoff += final <= end
        if k == 'refund':
            refunds += 1
        elif dt > DEADLINES['job' if k == 'paid' else 'payment']*NS:
            late += 1
        else:
            timely += 1
            in_window += final <= end
    def p(values, k):
        return sorted(values)[(k*len(values)+99)//100-1]/NS if values else None
    return dict(scoring=False, offered=len(expected), finalized=len(seen), on_time=timely, late=late,
                controls=refunds, backlog_cutoff=len(expected)-cutoff, backlog_drain=len(expected)-len(seen),
                latency_p95_s=p(latency, 95), latency_p99_s=p(latency, 99), queue_p99_s=p(queue, 99),
                timely_in_window=in_window, timely_in_drain=timely-in_window,
                cohort_timely_per_offer_s=timely/seconds if expected and expected[0]['kind'] != 'refund' else None,
                on_time_per_s=in_window/seconds if expected and expected[0]['kind'] != 'refund' else None,
                cpu_s_per_on_time=cpu_us/1e6/timely if timely else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workload', choices=WORK, nargs='?')
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--step', type=int, default=0)
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    if args.workload:
        print(encode(schedule(args.workload, args.repeat, args.step, args.pilot)).decode())
    else:
        print(json.dumps(manifest(), sort_keys=True, indent=2))
