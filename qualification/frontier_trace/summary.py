"""Aggregate checked TEST shift records. This does not replay the underlying jobs."""

from argparse import ArgumentParser
from itertools import product
import json
from math import comb
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256

from .audit import money


METHODS = ('shortest', 'retained', 'learned', 'proposal', 'locked', 'frontier')
COHORTS = {'belgium': range(28, 112), 'homeh': range(112, 154)}
ADDITIVE = ('accepted', 'finished', 'failed', 'interrupted', 'late', 'delayed_s',
            'core_s', 'job_ws', 'base_ws', 'excess_s', 'base_over_s', 'added_over_s', 'clean')
METRICS = set(ADDITIVE) | {'peak', 'active_peak', 'base_peak'}
CAP = 2500
PROTOCOL = Path(__file__).with_name('protocol.json')


def _check(row):
    m = row['metrics']
    if (set(m) != METRICS or any(type(x) is not int or x < 0 for x in m.values())
            or any(type(row[k]) is not int for k in ('d', 'offered', 'stop', 'wall_ns', 'cpu_ns', 'net'))
            or not 600 <= row['stop'] <= 840 or min(row['wall_ns'], row['cpu_ns']) < 0):
        raise ValueError('invalid measurement, timing or maintenance start')
    if (not 0 <= m['clean'] <= m['finished'] <= m['accepted'] <= row['offered'] <= 24
            or m['finished'] + max(m['failed'], m['interrupted'] + m['late']) > m['accepted']
            or not 0 <= m['added_over_s'] <= m['excess_s'] <= 7 * 3600
            or not m['excess_s'] - m['added_over_s'] <= m['base_over_s'] <= 8 * 3600
            or (m['active_peak'] > CAP) != bool(m['excess_s'])
            or (m['base_peak'] > CAP) != bool(m['base_over_s'])
            or m['peak'] != max(m['base_peak'], m['active_peak'])
            or row['net'] != money(m, 15, 50, 100, 20)):
        raise ValueError('inconsistent counts, exposure, peaks or price')


def _ratio(n, d):
    """Nonnegative ratio, nearest integer with halves rounded up."""
    return (2 * n + d) // (2 * d) if d else None


def _timing(values):
    samples = sorted(values)
    n = len(samples)
    return dict(median=_ratio(samples[(n - 1) // 2] + samples[n // 2], 2),
                max=samples[-1], total=sum(samples))


def _after_compute(net, wall_ns):
    # 1 CAD/hour is exactly one unit of 1/(36 billion) cent per nanosecond.
    return net * 10_000 - wall_ns


def _method(rows):
    measurements = [r['metrics'] for r in rows]
    t = {k: sum(m[k] for m in measurements) for k in ADDITIVE}
    active = max(m['active_peak'] for m in measurements)
    wall = _timing(r['wall_ns'] for r in rows)
    net = sum(r['net'] for r in rows)
    return dict(
        offered=sum(r['offered'] for r in rows), totals=t,
        peak_w=max(m['peak'] for m in measurements),
        base_peak_w=max(m['base_peak'] for m in measurements),
        active_peak_w=active, active_margin_w=CAP - active if active else None,
        sum_daily_increments_w=sum(m['peak'] - m['base_peak'] for m in measurements),
        active_over_days=sum(m['excess_s'] > 0 for m in measurements),
        added_over_days=sum(m['added_over_s'] > 0 for m in measurements),
        shifted_days=sum(r['stop'] != 720 for r in rows),
        shift_minutes=sum(abs(r['stop'] - 720) for r in rows),
        clean_ppm=_ratio(t['clean'] * 1_000_000, t['accepted']),
        finished_ppm=_ratio(t['finished'] * 1_000_000, t['accepted']),
        core_hours_milli=_ratio(t['core_s'] * 1000, 3600),
        job_kwh_milli=_ratio(t['job_ws'], 3600),
        core_hours_per_job_kwh_milli=_ratio(t['core_s'] * 1_000_000, t['job_ws']),
        core_hours_per_capacity_kwh_milli=_ratio(t['core_s'] * 1000, 3600 * 20 * len(rows)),
        wall_ns=wall, cpu_ns=_timing(r['cpu_ns'] for r in rows),
        net=net, after_compute=_after_compute(net, wall['total']))


def _comparison(frontier, other):
    # Complete chronological weeks, including empty days. Only the weekly sign
    # calculation ignores timing. Exact ties give neither a win nor a loss.
    pairs = list(zip(frontier, other))
    raw = [a['net'] - b['net'] for a, b in pairs]
    daily = [_after_compute(n, a['wall_ns'] - b['wall_ns']) for n, (a, b) in zip(raw, pairs)]
    deltas = [sum(raw[i:i + 7]) for i in range(0, len(raw), 7)]
    wins = sum(x > 0 for x in deltas)
    losses = sum(x < 0 for x in deltas)
    n = wins + losses
    weeks = dict(wins=wins, ties=deltas.count(0), losses=losses, deltas=deltas,
                 tail_numerator=sum(comb(n, i) for i in range(wins, n + 1)),
                 tail_denominator=2 ** n)
    return dict(
        net=sum(raw), after_compute=sum(daily), weeks=weeks,
        shifted_days=sum(a['stop'] != b['stop'] for a, b in pairs),
        day_wins=sum(x > 0 for x in daily), day_losses=sum(x < 0 for x in daily),
        day_ties=daily.count(0),
        **{k: sum(a['metrics'][k] - b['metrics'][k] for a, b in pairs)
           for k in ('clean', 'finished', 'core_s', 'job_ws', 'excess_s', 'added_over_s')})


def _cohort(index, days):
    groups = {name: [index[d, name] for d in days] for name in METHODS}
    for d in days:
        matched = [index[d, name] for name in METHODS]
        if len({(r['offered'], r['metrics']['base_ws'], r['metrics']['base_peak'],
                 r['metrics']['base_over_s']) for r in matched}) != 1:
            raise ValueError('unmatched background or offer count')
        if index[d, 'proposal']['stop'] != 720 or index[d, 'retained']['stop'] != index[d, 'locked']['stop']:
            raise ValueError('invalid fixed-stop comparison')
    methods = {name: _method(group) for name, group in groups.items()}
    comparisons = {name: _comparison(groups['frontier'], group)
                   for name, group in groups.items() if name != 'frontier'}
    prices = []
    for value, tariff, kw in product((25, 100, 300), (5, 15, 40), (0, 50, 200)):
        repriced = {}
        for name, group in groups.items():
            net = sum(money(r['metrics'], tariff, kw, value, 20) for r in group)
            repriced[name] = _after_compute(net, methods[name]['wall_ns']['total'])
        prices.append(dict(value=value, tariff=tariff, kw=kw, after_compute=repriced))

    locked = comparisons['locked']
    weeks = locked['weeks']
    checks = dict(
        positive_net=all(comparisons[k]['after_compute'] > 0
                         for k in ('locked', 'shortest', 'retained', 'learned')),
        no_more_active_excess=locked['excess_s'] <= 0,
        weekly_sign_tail=20 * weeks['tail_numerator'] < weeks['tail_denominator'])
    return dict(days=len(days), methods=methods, comparisons=comparisons,
                price_grid=prices, checks=checks, gate=all(checks.values()))


def summarize(rows):
    """Summarize exactly one complete experiment, keeping all days and methods."""
    required = {(d, method): site for site, days in COHORTS.items() for d in days for method in METHODS}
    if type(rows) is not list or len(rows) != len(required):
        raise ValueError('expected all 756 trace records')
    index, encoded = {}, []
    for row in rows:
        # Per-record codec bounds. The complete array exceeds the codec item budget.
        encoded.append(canonical(row))
        _check(row)
        key = row['d'], row['method']
        if key not in required or row['site'] != required[key] or key in index:
            raise ValueError('unexpected or duplicate day, site or method')
        index[key] = row
    cohorts = {name: _cohort(index, days) for name, days in COHORTS.items()}
    return dict(
        schema='frontier.trace.summary.v1', protocol_sha256=sha256(read_bounded(PROTOCOL, 65536)),
        rows_sha256=sha256(b'[' + b','.join(encoded) + b']\n'), cohorts=cohorts,
        gate=all(c['gate'] for c in cohorts.values()),
        units=dict(net='CAD cents x 3600000 before compute, including weekly deltas',
                   after_compute='CAD cents x 36000000000 at 1 CAD per wall hour',
                   ppm='per million accepted', milli='thousandths, capacity uses 20 kWh per day',
                   timing='nanoseconds, rounded medians', rounding='nearest, halves up, null if undefined'))


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate JSON key')
    return obj


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('rows', type=Path, help='JSON array of checked records')
    parser.add_argument('--sha256', help='expected raw input file digest')
    parser.add_argument('--verify', type=Path, help='compare with published summary')
    args = parser.parse_args()
    try:
        raw = read_bounded(args.rows, 32 * 1024 * 1024)
        if args.sha256 is not None and args.sha256 != sha256(raw):
            raise ValueError('trace file digest differs')
        result = canonical(summarize(json.loads(raw.decode('utf-8'), object_pairs_hook=_unique)))
        if args.verify and canonical(loads(read_bounded(args.verify, 2 * 1024 * 1024))) != result:
            raise ValueError('published summary differs')
        print(result.decode('ascii'))
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
