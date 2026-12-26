"""In-memory matched FRONTIER controls and a separate raw-reading verifier.

Use the CRYPTOGENESIS checkout on PYTHONPATH. No scenario calls the evidence
loader, performs file I/O or retains results for another request.
"""

from bisect import bisect_right

from cryptogenesis.codec import canonical
from qualification import frontier_dispatch as dispatch
from qualification.frontier_resilience import alternatives, field, margin, margin_ref, oracle, solver, sparse


METHODS = {'dense': alternatives.conventional, 'packed': alternatives.assisted, 'sparse': sparse.solve}


def _parse(raw, request):
    if type(request) is not dict:
        raise ValueError('expected a request object')
    fields = request.copy()
    reserve = fields.pop('reserve_watts', None)
    window = field._validate(fields)
    queue = fields['queue']
    if type(reserve) is not int or not 0 <= reserve < queue['import_limit_watts']:
        raise ValueError('reserve must be whole watts below the import limit')
    points = fields['points']
    if (type(points) is not list or len(points) != len(queue['jobs'])
            or any(type(p) is not int or not 1 <= p <= 100 for p in points)):
        raise ValueError('expected one integer priority from 1 to 100 per job')
    samples = field.readings(raw, fields['date'])
    if any(w is not None and w > 1_000_000_000 for w in samples):
        raise ValueError('reading exceeds one billion watts')
    return samples, queue, points, reserve, window


def _headrooms(samples):
    """One cumulative bitmap index per day, including later peak queries."""
    levels = sorted(set(samples) - {None})
    eligible = dispatch.parent._bitmap_profiles(samples, levels)

    def masks(queue):
        thresholds = {queue['import_limit_watts'] - job['load_watts'] for job in queue['jobs']}
        result = {}
        for limit in thresholds:
            index = bisect_right(levels, limit)
            result[limit] = eligible[levels[index - 1]] if index else 0
        return result

    return masks


def _place(masks, jobs, peak, start, minutes):
    """At a feasible peak, earliest finish leaves every later option open."""
    fixed = {'jobs': jobs, 'import_limit_watts': peak}
    first = dispatch.bitmap_route(solver.exclude(masks(fixed), start, minutes), fixed)
    plan = []
    free = 0
    for job in jobs:
        length = job['duration']
        a = first((peak - job['load_watts'], length), max(free, job['ready']))
        if a is None or a + length > job['deadline']:
            raise ValueError('admitted job no longer fits at computed peak')
        free = a + length
        plan.append({'id': job['id'], 'start': a, 'end': free})
    return plan


def solve(raw: bytes, request: dict, method: str):
    """Parse, optimize and build all three checked witnesses for one method."""
    if method not in METHODS:
        raise ValueError('expected dense, packed or sparse')
    samples, queue, points, reserve, (a, b, minutes, proposed) = _parse(raw, request)
    masks = _headrooms(samples)
    cap = queue['import_limit_watts']
    allowed = range(a, b - minutes + 1)
    sweep = {}
    for r in sorted({0, reserve, min(cap - 1, reserve + (cap + 9) // 10)}):
        effective = queue | {'import_limit_watts': cap - r}
        profile = masks(effective)
        base, curve = METHODS[method](profile, effective, points, minutes)
        best = min(allowed, key=lambda t: (-curve[t], abs(t - proposed), t))
        sweep[r] = (best, curve)
        if r == reserve:
            chosen, scores, normal = best, curve, base
            selected, headroom = effective, profile
    by_id = {job['id']: job for job in queue['jobs']}

    def scenario(start, length, score):
        initial = solver.schedule(headroom, selected, points, start, length)
        solver.verify(samples, selected, points, initial, score, start, length)
        admitted = [by_id[item['id']] for item in initial]
        peak, plan = None, []
        if admitted:
            peak = margin_ref.minimum(samples, admitted, start, length)
            if peak > cap - reserve:
                raise ValueError('computed peak exceeds the reserved capacity')
            plan = _place(masks, admitted, peak, start, length)
            solver.verify(samples, selected | {'import_limit_watts': peak}, points, plan, score, start, length)
        return {'start': start if length else None, 'end': start + length if length else None,
                'score': score, 'peak_watts': peak, 'initial_jobs': initial, 'jobs': plan}

    return {
        'without_maintenance': scenario(0, 0, normal),
        'proposed': scenario(proposed, minutes, scores[proposed]),
        'recommended': scenario(chosen, minutes, scores[chosen]),
        'scores_by_start_from_ready': list(scores[a:b - minutes + 1]),
        'sensitivity': [{'reserve_watts': r, 'start': t, 'score': curve[t],
                         'score_at_selected_start': curve[chosen]} for r, (t, curve) in sweep.items()],
    }


def _admissions(samples, queue, points, start, length):
    """Independent dense reconstruction. Rows are scores by latest finish.

    For each maximum, select its earliest finish. At that finish skip the
    last job on ties, otherwise record it and unwind the preceding row.
    """
    rows = [[0] * (len(samples) + 1)]
    cap = queue['import_limit_watts']
    for job, value in zip(queue['jobs'], points, strict=True):
        previous = rows[-1]
        row = previous.copy()
        run = 0
        size = job['duration']
        for t in range(job['ready'], job['deadline']):
            w = samples[t]
            if w is None or w + job['load_watts'] > cap or start <= t < start + length:
                run = 0
            else:
                run += 1
                if run >= size:
                    row[t + 1] = max(row[t + 1], previous[t + 1 - size] + value)
        for t in range(job['ready'] + size, len(row)):
            if row[t - 1] > row[t]:
                row[t] = row[t - 1]
        rows.append(row)
    final = rows.pop()
    current = score = final[-1]
    end = final.index(score)
    plan = []
    for job, value, previous in zip(reversed(queue['jobs']), reversed(points), reversed(rows), strict=True):
        if previous[end] == current:
            continue
        plan.append({'id': job['id'], 'start': end - job['duration'], 'end': end})
        current -= value
        end = previous.index(current)
    return score, plan[::-1]


def _raw_plan(samples, jobs, peak, start, length):
    plan = []
    free = 0
    for job in jobs:
        run = 0
        for t in range(max(free, job['ready']), job['deadline']):
            w = samples[t]
            if w is None or w + job['load_watts'] > peak or start <= t < start + length:
                run = 0
                continue
            run += 1
            if run == job['duration']:
                free = t + 1
                plan.append({'id': job['id'], 'start': free - run, 'end': free})
                break
        else:
            raise ValueError('raw readings do not support the minimum-peak witness')
    return plan


def verify(raw: bytes, request: dict, result: dict):
    """Check all outputs outside timing using raw rows and separate algorithms."""
    samples, queue, points, reserve, (a, b, minutes, proposed) = _parse(raw, request)
    cap = queue['import_limit_watts']
    effective = queue | {'import_limit_watts': cap - reserve}
    levels = {0, reserve, min(cap - 1, reserve + 1 + (cap - 1) // 10)}
    curves = {r: oracle.optimum(samples, queue | {'import_limit_watts': cap - r}, points, minutes)
              for r in sorted(levels)}
    base, curve = curves[reserve]

    def choice(values):
        return max((values[t], -abs(t - proposed), -t) for t in range(a, b + 1 - minutes))

    selected = -choice(curve)[2]
    expected = {'sensitivity': [], 'scores_by_start_from_ready': list(curve[a:b + 1 - minutes])}
    for r, (_, values) in curves.items():
        score, _, negative = choice(values)
        expected['sensitivity'].append({'reserve_watts': r, 'start': -negative,
                                        'score': score, 'score_at_selected_start': values[selected]})
    lookup = {job['id']: job for job in queue['jobs']}
    for name, start, length, score in (('without_maintenance', 0, 0, base),
                                       ('proposed', proposed, minutes, curve[proposed]),
                                       ('recommended', selected, minutes, curve[selected])):
        actual, initial = _admissions(samples, effective, points, start, length)
        if actual != score:
            raise ValueError('independent admission score disagrees with the raw oracle')
        jobs = [lookup[item['id']] for item in initial]
        peak = margin.minimum(samples, jobs, start, length) if jobs else None
        plan = _raw_plan(samples, jobs, peak, start, length)
        expected[name] = {'start': start if length else None, 'end': start + length if length else None,
                          'score': score, 'peak_watts': peak, 'initial_jobs': initial, 'jobs': plan}
    if canonical(result) != canonical(expected):
        raise ValueError('result disagrees with independent calculation')
