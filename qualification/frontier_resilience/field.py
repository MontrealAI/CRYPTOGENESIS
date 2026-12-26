"""Compare a maintenance proposal with feasible alternatives on one recorded day."""

from argparse import ArgumentParser
import csv
from datetime import date
from io import StringIO
import json
from pathlib import Path
import re
import sys

from cryptogenesis.codec import MAX_INT, canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256
from qualification import frontier_dispatch as dispatch, productive_frontier

from . import benchmark, lifecycle, solver, sparse, study, successor


CSV_LIMIT = 131072
REQUEST_LIMIT = 65536


def clock(t):
    return f'{t // 60:02}:{t % 60:02}'


def readings(raw, day):
    """Require each local minute once, in order. Never fill gaps or round power."""
    if type(raw) is not bytes or not 0 < len(raw) <= CSV_LIMIT:
        raise ValueError('expected a nonempty CSV up to 128 KiB')
    if type(day) is not str or date.fromisoformat(day).isoformat() != day:
        raise ValueError('use an ISO date YYYY-MM-DD')
    rows = csv.reader(StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    if next(rows, None) != ['date', 'time', 'watts']:
        raise ValueError('expected header date,time,watts')
    samples = []
    for t, row in enumerate(rows):
        if t >= solver.DAY or len(row) != 3 or row[:2] != [day, clock(t)]:
            raise ValueError(f'CSV record {t + 2} must be one ordered local minute on the requested day')
        value = row[2].strip()
        if value and (not re.fullmatch(r'[0-9]{1,19}', value) or int(value) > MAX_INT):
            raise ValueError(f'CSV record {t + 2} requires nonnegative integer watts or a blank')
        samples.append(int(value) if value else None)
    if len(samples) != solver.DAY:
        raise ValueError('supply all 1440 minutes from 00:00 through 23:59, including unknown readings')
    if not any(w is not None for w in samples):
        raise ValueError('no observed demand in this day')
    return tuple(samples)


def _validate(request):
    fields = {'date', 'window', 'minutes', 'proposed_start', 'queue', 'points'}
    if type(request) is not dict or set(request) != fields:
        raise ValueError('use the request template with date, window, minutes, proposed_start, queue and points')
    window, minutes, proposed = request['window'], request['minutes'], request['proposed_start']
    if type(window) is not dict or set(window) != {'ready', 'deadline'}:
        raise ValueError('the permitted maintenance window needs ready and deadline')
    a, b = window['ready'], window['deadline']
    if (any(type(t) is not int for t in (a, b, minutes, proposed))
            or not 0 <= a <= proposed < proposed + minutes <= b <= solver.DAY):
        raise ValueError('proposed maintenance must fit entirely in its window in whole local minutes')
    dispatch.validate_queue(request['queue'])
    return a, b, minutes, proposed


def _profiles(samples, queue):
    thresholds = {queue['import_limit_watts'] - job['load_watts'] for job in queue['jobs']}
    masks = dispatch.parent._bitmap_profiles(samples, thresholds)
    for limit in thresholds:
        expected = sum(1 << t for t, w in enumerate(samples) if w is not None and w <= limit)
        if masks.get(limit) != expected:
            raise ValueError('derived headroom index disagrees with the readings')
    return masks


def plan(raw, request, *, solve=None):
    """Validate local inputs and return checked schedules. No device control or file writes."""
    a, b, minutes, proposed = _validate(request)
    samples = readings(raw, request['date'])
    queue, points = request['queue'], request['points']
    masks = _profiles(samples, queue)
    solver.validate(masks, queue, points, minutes)
    csv_id = sha256(raw)
    request_id = sha256(canonical(request, max_bytes=REQUEST_LIMIT))
    index_id = sha256(canonical({'csv_sha256': csv_id, 'masks': {str(k): f'{v:0360x}' for k, v in masks.items()}}))

    # study.checked compares the independent raw-row oracle with the parent
    # kernel, dense DP and packed arithmetic. Check any additional kernel too.
    args = masks, samples, queue, points
    base, curve = study.checked(*args, minutes)
    if solve is None:
        qualified = successor.verify()['local_test_routes']
        solve = sparse.solve if {'priority', 'single'} <= set(qualified) else solver.solve
    if solve is not solver.solve:
        for m, expected in ((0, (base, ())), (minutes, (base, curve))):
            result = solve(masks.copy(), loads(canonical(queue)), tuple(points), m)
            benchmark._check(result, expected, 'field solver')
        base, curve = result
    allowed = range(a, b - minutes + 1)
    chosen = min(allowed, key=lambda t: (-curve[t], abs(t - proposed), t))
    jobs = {job['id']: job | {'points': p} for job, p in zip(queue['jobs'], points, strict=True)}

    def scenario(start, duration, score):
        schedule = study.witness(*args, score, start, duration)
        assigned = {item['id'] for item in schedule}
        for item in schedule:
            job = jobs[item['id']]
            peak = max(samples[item['start']:item['end']])
            item.update(job, min_margin_watts=queue['import_limit_watts'] - job['load_watts'] - peak)
        return {'start': start if duration else None, 'end': start + duration if duration else None,
                'score': score, 'loss': base - score, 'jobs': schedule,
                'declined': [key for key in jobs if key not in assigned]}

    cap = queue['import_limit_watts']
    return {'schema': 'sovereign.frontier-resilience.field.v1', 'scope': lifecycle.TERMS,
            'date': request['date'], 'import_limit_watts': cap, 'unknown_minutes': samples.count(None),
            'observed_minutes_over_limit': sum(w is not None and w > cap for w in samples),
            'csv_sha256': csv_id, 'request_sha256': request_id, 'index_sha256': index_id,
            'window': request['window'], 'minutes': minutes, 'valid_start_count': len(allowed),
            'tie_rule': 'Nearest to proposed start, then earliest minute.',
            'without_maintenance': scenario(0, 0, base),
            'proposed': scenario(proposed, minutes, curve[proposed]),
            'recommended': scenario(chosen, minutes, curve[chosen]),
            'points_recovered': curve[chosen] - curve[proposed],
            'scores_by_start_from_ready': list(curve[a:b - minutes + 1])}


def report(result):
    chosen, proposed = result['recommended'], result['proposed']

    def span(item):
        return f"{clock(item['start'])}-{clock(item['end'])}"

    lines = [
        f"FRONTIER | {result['date']} | Retrospective TEST | {result['import_limit_watts']} W cap",
        f"Recommended {span(chosen)}   {chosen['score']} points   loss {chosen['loss']}",
        f"Proposed    {span(proposed)}   {proposed['score']} points   loss {proposed['loss']}",
        f"Without maintenance {result['without_maintenance']['score']} points   "
        f"Recovered {result['points_recovered']}   Starts checked {result['valid_start_count']}",
        f"Unknown minutes {result['unknown_minutes']}   Background above cap {result['observed_minutes_over_limit']} min",
        '',
    ]
    for job in chosen['jobs']:
        lines.append(f"{span(job)}   {job['id']}   {job['points']} points   "
                     f"window {clock(job['ready'])}-{clock(job['deadline'])}   "
                     f"minimum margin {job['min_margin_watts']} W")
    lines.extend([f"Declined under recommendation  {', '.join(chosen['declined']) or 'none'}",
                  'Offline model only. No forecast, operating permission or financial value.'])
    for name in ('csv', 'request', 'index'):
        lines.append(f"{name.upper()} SHA-256  {result[name + '_sha256']}")
    return '\n'.join(lines)


def example():
    """Transform the pinned public UCI October 2 slice and add an illustrative queue."""
    day, body = productive_frontier.raw_day('peak')
    if day != '2/10/2010':
        raise ValueError('unexpected example day')
    samples = dispatch.parent.readings(body, day)
    iso = '2010-10-02'
    text = 'date,time,watts\n' + ''.join(f"{iso},{clock(t)},{w if w is not None else ''}\n"
                                          for t, w in enumerate(samples))
    specs = [('prepare', 480, 600, 45, 420, 12), ('index', 540, 685, 70, 805, 20),
             ('preview', 660, 735, 45, 670, 6), ('deliver', 690, 780, 70, 675, 34),
             ('backup', 780, 960, 90, 950, 21), ('archive', 900, 1080, 45, 550, 10)]
    jobs = [dict(id=key, ready=a, deadline=b, duration=n, load_watts=w) for key, a, b, n, w, _ in specs]
    return text.encode('ascii'), {'date': iso, 'minutes': 60, 'proposed_start': 720,
                                  'window': {'ready': 510, 'deadline': 1050},
                                  'queue': {'import_limit_watts': 3100, 'jobs': jobs},
                                  'points': [row[-1] for row in specs]}


def main(*, solve=None):
    parser = ArgumentParser(description=__doc__, epilog=(
        'Try python -m qualification.frontier_resilience.field --example. '
        'The example converts UCI readings by Georges Hebrail and Alice Berard '
        '(https://doi.org/10.24432/C58K54, CC BY 4.0) from kW to W.'))
    parser.add_argument('csv', nargs='?', type=Path, help='date,time,watts CSV, one YYYY-MM-DD, 00:00 to 23:59, '
                        'whole watts or blank for unknown, up to 128 KiB')
    parser.add_argument('request', nargs='?', type=Path, help='local JSON request, minutes since midnight, bounds end-exclusive')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--example', action='store_true', help='use the pinned UCI day and synthetic queue')
    mode.add_argument('--template', choices=('csv', 'request'), help='print one editable example input')
    format_group = parser.add_mutually_exclusive_group()
    format_group.add_argument('--html', action='store_true', help='print a standalone bilingual HTML decision report')
    format_group.add_argument('--json', action='store_true', help='print checked schedules and the score at each permitted start')
    args = parser.parse_args()
    try:
        if args.example or args.template:
            if args.csv or args.request or (args.template and (args.json or args.html)):
                parser.error('use --example, --template or two input files separately')
            raw, request = example()
            if args.template:
                if args.template == 'csv':
                    sys.stdout.buffer.write(raw)
                else:
                    print(json.dumps(request, indent=2))
                return
        else:
            if not args.csv or not args.request:
                parser.error('provide readings.csv request.json or use --example')
            raw = read_bounded(args.csv, CSV_LIMIT)
            request = loads(read_bounded(args.request, REQUEST_LIMIT))
        result = plan(raw, request, solve=solve)
        if args.html:
            from .field_report import render
            sys.stdout.buffer.write(render(result).encode('utf-8'))
            return
        if args.example and not args.json:
            print('UCI household readings | Synthetic jobs, priorities and import cap')
        print(canonical(result).decode('ascii') if args.json else report(result))
    except (csv.Error, OSError, ValueError, RecursionError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
