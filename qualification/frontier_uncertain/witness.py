"""Replay sealed TEST appointments against a literal one-second demand grid.

Independent of the planners, their simulators and the study summarizer. This
checks execution and the nominal gate. It does not regenerate forecasts or time
the planners. Compare the returned seal digest with the pre-score commitment.
"""

from argparse import ArgumentParser
import json
from math import comb
from pathlib import Path
import re

from cryptogenesis.research_storage import read_bounded, sha256

from . import data


FOLDER = Path(__file__).resolve().parents[2] / 'evidence' / 'frontier-uncertain'
METHODS = ('shortest', 'retained', 'learned', 'proposal', 'locked', 'frontier',
           'direct', 'neighbor', 'cautious', 'guard', 'idle')
IDLE = dict(method='idle', kind='idle', stop=720, jobs=[], cpu_ns=0, wall_ns=0)
SHIFTS = {'A': range(70, 112), 'B': range(112, 154)}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')


def _read(path):
    raw = read_bounded(path, 8 * 1024 * 1024)
    obj = json.loads(raw)
    _require(raw == _encode(obj) + b'\n', f'unexpected encoding for {path.name}')
    return obj, sha256(raw)


def score(plan, actual, meter, cap):
    """Treat recorded mean power as constant for each occupied second."""
    _require(len(meter) == 144 and all(type(x) is int and x >= 0 for x in meter), 'invalid demand')
    _require(type(cap) is int and cap > 0, 'invalid cap')
    # Shift-relative seconds. The background includes the maintenance interval.
    base = [w for w in meter[48:96] for _ in range(600)]
    stop = plan['stop']
    _require(type(stop) is int and 600 <= stop <= 840, 'invalid stop')
    planned_end = 480
    clock = 0
    seen = set()
    finished = failed = interrupted = late = clean = delay = core_s = 0
    energy = active = excess = added = 0
    for appointment in plan['jobs']:
        key = appointment['id']
        a, b = appointment['start'], appointment['end']
        _require(type(key) is str and key in actual and key not in seen, 'unoffered or repeated job')
        _require(type(a) is int and type(b) is int and planned_end <= a < b <= 960
                 and (b <= stop or a >= stop + 60), 'invalid appointment or phase')
        seen.add(key)
        planned_end = b
        duration, watts, status, cores = actual[key]
        _require(all(type(v) is int for v in actual[key]) and watts >= 0 and cores > 0,
                 'invalid recorded execution')
        before = b <= stop
        end = 60 * (stop - 480) if before else len(base)
        booked = (a - 480) * 60
        start = max(clock, booked)
        delay += start - booked
        used = min(max(0, duration), end - start)
        clock = start + used
        energy += watts * used
        if duration > used:
            interrupted += before
            late += not before
        # Failure and truncation may coincide. Even a failed attempt consumes
        # power for its occupied seconds. Equality with the cap is permitted.
        eligible = duration > 0 and watts > 0 and status == 1
        failed += not eligible
        if not used:
            continue
        span = base[start:clock]
        peak = max(span) + watts
        active = max(active, peak)
        if peak > cap:
            for background in span:
                if background + watts > cap:
                    excess += 1
                    added += background <= cap
        if eligible and duration == used:
            finished += 1
            core_s += cores * used
            clean += peak <= cap
    baseline = max(base)
    return dict(accepted=len(seen), finished=finished, failed=failed, interrupted=interrupted,
                late=late, delayed_s=delay, core_s=core_s, job_ws=energy, base_ws=sum(base),
                base_peak=baseline, peak=max(baseline, active), active_peak=active, excess_s=excess,
                base_over_s=sum(1 for w in base if w > cap), added_over_s=added, clean=clean)


def net(metrics, stop, tariff=15, kw=50, value=100, penalty=20, move=5):
    """Net before planning cost, in units of 1/3,600,000 CAD cent."""
    clean = metrics['clean']
    credits = clean * value
    fees = penalty * (metrics['accepted'] - clean) + (move if stop != 720 else 0)
    peak = kw * (metrics['peak'] - metrics['base_peak']) * 3600
    return (credits - fees) * 3_600_000 - tariff * metrics['job_ws'] - peak


def _total(rows):
    # At C$1 per hour plus 100 W at 15 cents/kWh, each nanosecond costs
    # 1000 + 15 units, with exactly 3,600,000,000,000,000 units per CAD.
    money = sum(r['net'] * 10_000_000 - r['wall_ns'] * 1015 for r in rows)
    m = [r['metrics'] for r in rows]
    return dict(after_compute=money, clean=sum(x['clean'] for x in m),
                excess_s=sum(x['excess_s'] for x in m), added_over_s=sum(x['added_over_s'] for x in m),
                active_over_days=sum(x['excess_s'] > 0 for x in m), peak=max(x['peak'] for x in m))


def _comparison(index, days):
    totals = {name: _total([index[d, name] for d in days]) for name in METHODS}
    # max retains the first equal entry. Idle is eligible, with zero overhead.
    best = max((k for k in METHODS if k != 'guard'), key=lambda k: totals[k]['after_compute'])
    delta = {k: v - totals[best][k] for k, v in totals['guard'].items()}
    # Weekly signs exclude only the computation charge. Keep the movement fee.
    daily = [index[d, 'guard']['net'] - index[d, best]['net'] for d in days]
    blocks = [sum(daily[i:i+7]) for i in range(0, len(daily), 7)]
    wins, ties = sum(b > 0 for b in blocks), blocks.count(0)
    n = len(blocks) - ties
    numerator = sum(comb(n, i) for i in range(wins, n + 1))
    weeks = dict(deltas=blocks, wins=wins, ties=ties, losses=n - wins,
                 tail_numerator=numerator, tail_denominator=2**n)
    checks = dict(higher_net=delta['after_compute'] > 0, clean=delta['clean'] >= 0,
                  active_seconds=delta['excess_s'] <= 0, added_seconds=delta['added_over_s'] <= 0,
                  active_days=delta['active_over_days'] <= 0, peak=delta['peak'] <= 0,
                  weekly=20 * numerator < 2**n)
    return dict(best=best, totals=totals, delta=delta, weeks=weeks, checks=checks, gate=all(checks.values()))


def _plans(folder, seal):
    names = [f'week-{i:02d}.json' for i in range(1, 13)]
    _require(seal['schedules'] == 840 and set(seal['weeks']) == set(names), 'missing or extra week')
    packets = []
    for name in names:
        group, digest = _read(folder / name)
        _require(digest == seal['weeks'][name] and len(group) == 7, f'changed or incomplete {name}')
        packets.extend(group)
    _require([p['d'] for p in packets] == list(range(70, 154)), 'unexpected shift order')
    return packets


def _check_summary(archived, index, cohorts):
    """Reprice each fixed schedule before matching any recorded grid result."""
    _require(set(archived['cohorts']) == set(SHIFTS), 'cohort mismatch')
    count = 0
    for name, days in SHIFTS.items():
        saved = archived['cohorts'][name]
        for key, value in cohorts[name].items():
            claimed = saved[key]
            if key == 'totals':
                _require(set(claimed) == set(METHODS), 'unexpected total methods')
                claimed = {k: {metric: claimed[k][metric] for metric in value[k]} for k in METHODS}
            _require(_encode(claimed) == _encode(value), f'cohort {name} {key} differs')
        expected = {(v, t, k, 5) for v in [25, 100, 300] for t in [5, 15, 40] for k in [0, 50, 200]}
        expected.add((100, 15, 50, 0))
        for scenario in saved['prices']:
            terms = tuple(scenario[k] for k in ('value', 'tariff', 'peak', 'move'))
            _require(terms in expected and all(type(v) is int for v in terms), 'unexpected repricing')
            expected.remove(terms)
            v, t, k, fee = terms
            totals = dict.fromkeys(METHODS, 0)
            for d in days:
                for method in METHODS:
                    r = index[d, method]
                    gross = net(r['metrics'], r['stop'], t, k, v, move=fee)
                    totals[method] += gross * 10_000_000 - r['wall_ns'] * (1000 + t)
            best = max((m for m in METHODS if m != 'guard'), key=totals.get)
            expected_price = dict(value=v, tariff=t, peak=k, move=fee, best=best,
                                  after_compute=totals, delta=totals['guard'] - totals[best])
            _require(_encode(scenario) == _encode(expected_price), 'price differs')
            count += 1
        _require(not expected, 'missing price case')
    return count


def verify(folder=FOLDER):
    seal, seal_sha256 = _read(folder / 'seal.json')
    packets = _plans(folder, seal)
    rows, rows_sha256 = _read(folder / 'rows.json')
    _require(len(rows) == 924, 'expected 840 policy calls and 84 idle rows')
    index = {(r['d'], r['method']): r for r in rows}
    _require(len(index) == len(rows), 'duplicate scored row')
    source = data.load()
    appointments = 0
    for packet in packets:
        day = packet['d']
        q = data.request(source, day)
        _require(sha256(_encode(q)) == packet['request_sha256'], 'request commitment differs')
        offers = [s.split(',')[0] for s in q['jobs'].splitlines()[1:]]
        actual, meter = data.outcome(source, day)
        _require(len(offers) == len(actual) and set(offers) == set(actual), 'outcome coverage differs')
        _require([j[0] for j in packet['jobs']] == offers and len(packet['meter']) == 48,
                 'forecast coverage differs')
        plans = packet['results']
        order = METHODS[:-1]
        offset = (day - 70) % len(order)
        _require(tuple(p['method'] for p in plans) == order[offset:] + order[:offset], 'invalid method order')
        stops = {p['method']: p['stop'] for p in plans}
        _require(stops['retained'] == stops['locked'] and
                 all(stops[k] == 720 for k in ('proposal', 'direct', 'neighbor', 'cautious')),
                 'mismatched maintenance constraints')
        for plan in plans + [IDLE]:
            name = plan['method']
            if name != 'idle':
                _require(re.fullmatch('[0-9a-f]{64}', plan['hash']) is not None, 'invalid decision digest')
                _require(type(plan['wall_ns']) is int and plan['wall_ns'] > 0 and
                         type(plan['cpu_ns']) is int and plan['cpu_ns'] >= 0, 'invalid planner timing')
            m = score(plan, actual, meter, q['cap'])
            appointments += m['accepted']
            expected = dict(d=day, offered=len(offers), metrics=m, net=net(m, plan['stop']),
                            **{k: plan[k] for k in ('method', 'kind', 'stop', 'cpu_ns', 'wall_ns')})
            _require(_encode(index.get((day, name))) == _encode(expected), f'day {day} {name} differs')
    cohorts = {k: _comparison(index, days) for k, days in SHIFTS.items()}
    summary, summary_sha256 = _read(folder / 'summary.json')
    gate = all(c['gate'] for c in cohorts.values())
    _require(summary['rows_sha256'] == rows_sha256 and summary['seal_sha256'] == seal_sha256
             and summary['gate'] is gate, 'summary digests or gate differ')
    prices = _check_summary(summary, index, cohorts)
    return dict(status='PASS', schedules=840, rows=len(rows), shifts=len(packets), appointments=appointments,
                seal_sha256=seal_sha256, rows_sha256=rows_sha256, cohorts=cohorts,
                summary_sha256=summary_sha256, prices_checked=prices, gate=gate)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=FOLDER)
    args = parser.parse_args()
    try:
        print(_encode(verify(args.folder)).decode('ascii'))
    except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
