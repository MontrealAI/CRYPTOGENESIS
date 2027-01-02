"""Improve the tightest power margin without changing the admitted work or outage."""

from argparse import ArgumentParser
from collections import deque
import csv
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded

from . import field, lifecycle, margin_ref, oracle, solver


def minimum(samples, jobs, start, minutes):
    """Minimum peak during the given nonempty, feasible sequence of jobs.

    For each possible completion, only the smallest peak of any prefix
    ending by that time matters. Max with the next job's peak is monotone.
    Keep only improvements. Both a moving maximum and the prefix cursor
    advance once through each job window.
    """
    prev = [(0, 0)]
    stop = start + minutes
    for job in jobs:
        length, power = job['duration'], job['load_watts']
        ready = max(job['ready'], prev[0][0])
        recent = deque()
        row = []
        i = 0
        for t in range(ready, job['deadline']):
            watts = samples[t]
            if watts is None or start <= t < stop:
                recent.clear()
                ready = t + 1
                continue
            a = t + 1 - length
            if recent and recent[0] < a:
                recent.popleft()
            while recent and samples[recent[-1]] <= watts:
                recent.pop()
            recent.append(t)
            if a < ready:
                continue
            while i + 1 < len(prev) and prev[i + 1][0] <= a:
                i += 1
            peak = max(prev[i][1], power + samples[recent[0]])
            if not row or row[-1][1] > peak:
                row.append((t + 1, peak))
        if not row:
            raise ValueError('no feasible placement for retained jobs')
        prev = row
    return prev[-1][1]


def _checked(samples, parent):
    """Use only the freshly recomputed field decision. Never load an external plan."""
    before = parent['recommended']
    start, minutes = before['start'], parent['minutes']
    cap = parent['import_limit_watts']
    result = {key: parent[key] for key in ('scope', 'csv_sha256', 'request_sha256', 'index_sha256',
              'date', 'observed_minutes_over_limit', 'unknown_minutes', 'import_limit_watts')}
    result.update(schema='sovereign.frontier-resilience.margin.v1', parent=before,
                  objective='Minimum peak during admitted jobs only. Fixed maintenance and job identities.')
    jobs = before['jobs']
    if not jobs:
        return result | {'schedule': [], 'before_watts': None, 'after_watts': None,
                         'gain_watts': None, 'job_peak_watts': None}
    points = [j['points'] for j in jobs]
    args = samples, jobs, start, minutes
    peak = minimum(*args)
    lifecycle.exact(peak, margin_ref.minimum(*args))
    old_margin = min(j['min_margin_watts'] for j in jobs)
    if not 1 <= peak <= cap - old_margin:
        raise ValueError('invalid or worse margin')

    # Reconstruct with the existing fixed-limit scheduler. All points are
    # positive, so the full sum requires every retained job exactly once.
    fields = ('id', 'ready', 'deadline', 'duration', 'load_watts')
    queue = {'jobs': [{k: job[k] for k in fields} for job in jobs], 'import_limit_watts': peak}
    masks = field._profiles(samples, queue)
    plan = solver.schedule(masks, queue, points, start, minutes)
    solver.verify(samples, queue, points, plan, before['score'], start, minutes)
    lifecycle.exact([x['id'] for x in plan], [j['id'] for j in jobs])
    for step, job in zip(plan, jobs, strict=True):
        high = max(samples[step['start']:step['end']]) + job['load_watts']
        step['min_margin_watts'] = cap - high
    lifecycle.exact(min(s['min_margin_watts'] for s in plan), cap - peak)

    # An independent raw-minute check one watt lower certifies optimality.
    blocked = list(samples)
    blocked[start:start + minutes] = [None] * minutes
    lower, _ = oracle.optimum(blocked, queue | {'import_limit_watts': peak - 1}, points, 0)
    if lower >= before['score']:
        raise ValueError('one watt lower still admits the whole queue')
    return result | {'schedule': plan, 'before_watts': old_margin, 'after_watts': cap - peak,
                     'gain_watts': cap - peak - old_margin, 'job_peak_watts': peak,
                     'retained_points_at_one_watt_less': lower}


def analyze(raw, request):
    parent = field.plan(raw, request)
    return _checked(field.readings(raw, request['date']), parent)


def report(record):
    base = record['parent']
    span = lambda job: field.clock(job['start']) + '-' + field.clock(job['end'])
    lines = [f"FRONTIER | {record['date']} | Offline TEST | Fixed maintenance {span(base)}",
             f"Retained {len(base['jobs'])} jobs and {base['score']} points"]
    if base['jobs']:
        lines.extend([f"Minimum margin during jobs {record['before_watts']} W -> {record['after_watts']} W",
                      f"Minimum peak during jobs {record['job_peak_watts']} W",
                      "Job                     First plan     Revised plan   Revised margin"])
        for job, moved in zip(base['jobs'], record['schedule'], strict=True):
            lines.append(f"{job['id']:<23} {span(job)}    {span(moved)}    {moved['min_margin_watts']} W")
    else:
        lines.append('No admitted jobs. Margin is undefined.')
    lines += [f"Background alone over original limit for {record['observed_minutes_over_limit']} minutes.",
              "Historical replay only. No whole-day limit, energy savings or operating permission implied."]
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--example', action='store_true', help='UCI example with synthetic jobs and cap')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('inputs', type=Path, nargs='*', help='readings.csv request.json as in field')
    args = parser.parse_args()
    try:
        if args.example and not args.inputs:
            source, proposal = field.example()
        elif not args.example and len(args.inputs) == 2:
            source = read_bounded(args.inputs[0], field.CSV_LIMIT)
            proposal = loads(read_bounded(args.inputs[1], field.REQUEST_LIMIT))
        else:
            parser.error('select --example or supply readings.csv request.json')
        result = analyze(source, proposal)
        print(canonical(result).decode('ascii') if args.json else report(result))
    except (OSError, ValueError, RecursionError, csv.Error) as error:
        parser.error(str(error))
