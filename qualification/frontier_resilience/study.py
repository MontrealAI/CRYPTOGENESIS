"""Matched, offline study. The correctness receipt excludes host timing noise."""

from hashlib import sha256
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import retain, retained
from qualification import frontier_dispatch as dispatch

from . import alternatives, lifecycle, oracle, solver

observe = dispatch.observed


def load():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'index.json'
        _, build = observe(lambda: dispatch.rebuild_index(path))
        (profiles, pins), auth = observe(lambda: dispatch.inputs(path))
        size = path.stat().st_size

    def read():
        samples, compressed, decoded = {}, 0, 0
        for date in profiles:
            body, count = dispatch.parent._raw_date(date, pins)
            samples[date] = dispatch.parent.readings(body, date)
            compressed += count
            decoded += len(body)
        return samples, compressed, decoded

    (samples, compressed, decoded), raw = observe(read)
    return profiles, samples, {'index_rebuild_ns': build, 'index_verify_ns': auth, 'raw_rows_ns': raw,
                                'index_bytes': size, 'compressed_bytes': compressed, 'raw_bytes': decoded}


def count_first(profile, rows, queue, points):
    plan = dispatch.plan(queue, dispatch.bitmap_route(profile, queue))
    dispatch.verify_schedule(rows, queue, plan)
    weights = {j['id']: p for j, p in zip(queue['jobs'], points, strict=True)}
    return sum(weights[key] for key, _, _ in plan)


def result_record(result):
    return {'base': result[0], 'curve': list(result[1])}


def witness(profile, rows, queue, points, optimum, start=0, minutes=0):
    plan = solver.schedule(profile, queue, points, start, minutes)
    solver.verify(rows, queue, points, plan, optimum, start, minutes)
    return plan


def checked(profile, rows, queue, points, minutes):
    solver.validate(profile, queue, points, minutes)
    expected = oracle.optimum(rows, queue, points, minutes)
    for kernel in (solver.solve, alternatives.conventional, alternatives.assisted):
        for m in (0, minutes):
            output = kernel(profile, queue, points, m)
            lifecycle.exact(result_record(output), result_record(expected if m else (expected[0], ())))
    return expected


def ablate(profile, queue, points, minutes):
    """Resolve every maintenance start separately with the unmodified G1 planner."""
    return tuple(solver.solve(solver.exclude(profile, s, minutes), queue, points, 0)[0]
                 for s in range(solver.DAY + 1 - minutes))


def transfer(root, records, cases, profiles, samples):
    """Consume retained curves, then independently check the common decision."""
    results = []
    for record in records:
        stored = retained(root, record['curve_receipt'])
        results.append((stored['base'], stored['curve']))
    worst, total, start = solver.recurring(results)
    losses = [[base - value for value in curve] for base, curve in results]
    gold = [(max(row), sum(row), i) for i, row in enumerate(zip(*losses, strict=True))]
    if min(gold) != (worst, total, start):
        raise ValueError('suboptimal recurring choice')
    plans = []
    for (date, queue, points, duration), (_, curve) in zip(cases, results, strict=True):
        plans.append(witness(profiles[date], samples[date], queue, points, curve[start], start, duration))
    return {'minutes': cases[0][-1], 'start': start, 'worst_loss': worst, 'total_loss': total,
            'noon_worst_loss': gold[720][0], 'noon_total_loss': gold[720][1], 'plans': plans}


def cohort(root, profiles, samples, seed, measure=None):
    inputs = list(oracle.cases(seed))
    fingerprint = sha256()
    records, costs, timings = [], [], []
    for date, queue, points, minutes in inputs:
        profile, rows = profiles[date], samples[date]
        result, verify_ns = observe(lambda: checked(profile, rows, queue, points, minutes))
        base, curve = result
        if measure:
            timings.append(measure(profile, queue, points, minutes, result))
        count, count_ns = observe(lambda: count_first(profile, rows, queue, points))
        if base < count or max(curve) > base or min(curve) < 0:
            raise ValueError('objective regression')
        ablation_ns = None
        if measure:
            separate, ablation_ns = observe(lambda: ablate(profile, queue, points, minutes))
            if separate != curve:
                raise ValueError('repeated priority planner disagrees with maintenance')
        record = result_record(result)
        fingerprint.update(canonical(record) + b'\n')
        request = {'date': date, 'queue': queue, 'points': list(points), 'minutes': minutes}
        records.append({'date': date, 'jobs': len(points), 'minutes': minutes, 'count_first': count,
                        'priority': base, 'request': retain(root, request),
                        'curve_receipt': retain(root, record), 'outages': len(curve)})
        costs.append({'raw_oracle_and_cross_checks_ns': verify_ns, 'verified_count_route_ns': count_ns,
                      'repeated_g1_ns': ablation_ns})
    inputs_id = lifecycle.discovery()
    g1_evidence = {'study': inputs_id, 'seed': seed, 'cases': [
        {k: r[k] for k in ('request', 'priority', 'count_first')} for r in records]}

    def priority():
        return {'plans': [witness(profiles[d], samples[d], q, p, r['priority'])
                          for (d, q, p, _), r in zip(inputs, records, strict=True)]}

    g1 = lifecycle.exercise(root, 'priority', g1_evidence, priority)
    # Re-read actual retained G1 results, reject any degradation by its successor.
    parent = retained(root, retained(root, g1)['evidence'])
    for before, after in zip(parent['cases'], records, strict=True):
        lifecycle.exact(before, {k: after[k] for k in before})
        lifecycle.exact(after['priority'], retained(root, after['curve_receipt'])['base'])
    g2_evidence = {'study': inputs_id, 'seed': seed, 'cases': records, 'priority_receipt': g1}

    def maintenance():
        return {'groups': [transfer(root, group, tasks, profiles, samples)
                           for group, tasks in zip(batched(records, 3), batched(inputs, 3), strict=True)]}

    g2 = lifecycle.exercise(root, 'maintenance', g2_evidence, maintenance, g1, priority())
    groups = retained(root, retained(root, g2)['output'])['groups']
    gain = [r['priority'] - r['count_first'] for r in records]
    saved = [g['noon_worst_loss'] - g['worst_loss'] for g in groups]
    decision = {'seed': seed, 'results_sha256': fingerprint.hexdigest(),
                'priority_receipt': g1, 'maintenance_receipt': g2, 'cases': records,
                'groups': [{k: v for k, v in g.items() if k != 'plans'} for g in groups],
                'strict_priority_wins': sum(v > 0 for v in gain), 'strict_recurring_wins': sum(v > 0 for v in saved),
                'planning_gain': min(gain + saved) >= 0 and max(gain) > 0 and max(saved) > 0}
    return decision, {'case_costs': costs, 'timings': timings}
