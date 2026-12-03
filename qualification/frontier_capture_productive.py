"""Build and independently replay a historical flexible-load screening experiment."""

from argparse import ArgumentParser
from contextlib import closing
from csv import reader
from hashlib import sha256
from io import BytesIO, StringIO
import gzip
import json
from pathlib import Path
import platform
import re
import resource
import sqlite3
from statistics import median_low
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from zipfile import ZipFile

from cryptogenesis import frontier_adapter, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.frontier_research import read_bounded
from qualification import productive_frontier as prior


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'qualification' / 'frontier_capture_inputs'
POLICY_SHA256 = '313dfb17e875521a7be91cf43d1c157b2155c4af3e9e39011aad39228d3f1a9e'
PINS_SHA256 = '3ac1e3054626045435f806d680d0e09a14b407373c2c9aaef1898c2cc8308214'
FORMAT = 'sovereign.frontier-capture-productive.v1'
CAPABILITY = 'historical-load-headroom-schedule'
HEADER = ['Date', 'Time', 'Global_active_power']
MINUTES = 1440
MAX_RAW_DAY = 131072
MAX_PACKET_MEMBER = 524288
POWER = re.compile(r'([0-9]{1,4})\.([0-9]{3})\Z')


def _hash(value):
    return sha256(canonical(value)).hexdigest()


def _read_pin(path, expected, limit=MAX_PACKET_MEMBER):
    body = read_bounded(path, limit)
    if sha256(body).hexdigest() != expected:
        raise ValueError(f'pinned input differs: {path.name}')
    return body


def _policy():
    return json.loads(_read_pin(INPUT / 'policy.json', POLICY_SHA256))


def _days(policy):
    return [*policy['development_dates'], *policy['transfer_dates'], policy['incomplete_date']]


def _name(date):
    return date.replace('/', '-') + '.csv.gz'


def extract(archive, output):
    """Recreate the five bounded input extracts from the exact public archive."""
    policy = _policy()
    source = _read_pin(Path(archive), policy['archive_sha256'], 36_000_000)
    records = {date.encode('ascii'): [] for date in _days(policy)}
    columns = [key.encode('ascii') for key in HEADER]
    with ZipFile(BytesIO(source)) as original:
        name = 'household_power_consumption.txt'
        if original.getinfo(name).file_size > 150_000_000:
            raise ValueError('public archive member exceeds the extraction profile')
        with original.open(name) as lines:
            header = lines.readline(1024).rstrip(b'\r\n').split(b';')
            indices = [header.index(column) for column in columns]
            for count, line in enumerate(lines, start=1):
                if count > 2_100_000 or len(line) > 1024:
                    raise ValueError('public archive exceeds the extraction profile')
                date = line.partition(b';')[0]
                if date in records:
                    fields = line.rstrip(b'\r\n').split(b';')
                    records[date].append(b';'.join(fields[index] for index in indices))
                    if len(records[date]) > MINUTES:
                        raise ValueError('selected day exceeds the civil-minute profile')
    output = Path(output)
    output.mkdir()
    pins = {}
    for date, rows in records.items():
        day = date.decode('ascii')
        body = b'\n'.join([b';'.join(columns), *rows]) + b'\n'
        (output / _name(day)).write_bytes(gzip.compress(body, mtime=0))
        pins[day] = sha256(body).hexdigest()
    (output / 'source-pins.json').write_text(json.dumps(pins, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    return pins


def prospective():
    """Return the exact public opportunity and stage criteria before funding or execution."""
    policy = _policy()
    pins = json.loads(_read_pin(INPUT / 'source-pins.json', PINS_SHA256))
    if set(pins) != set(_days(policy)):
        raise ValueError('source pin population differs from the prospective dates')
    signal = prior.pinned('opportunity.json', prior.SIGNAL)
    if signal['id'] != prior.OPPORTUNITY:
        raise ValueError('public opportunity identifier differs')
    opportunity = {
        'schema': 'sovereign.frontier-capture-flexible-load-opportunity.v1',
        'identity': 'historical-flexible-load-headroom',
        'source': {'upstream_id': signal['id'], 'title': signal['title'], 'source_uri': signal['url'],
                   'archived_record_sha256': prior.SIGNAL, 'source_doi': '10.24432/C58K54',
                   'source_pins_sha256': PINS_SHA256, 'public_archive_sha256': policy['archive_sha256']},
        'desired_outcome': 'Find historical periods where a bounded flexible load would fit measured headroom.',
        'beneficiaries': ['Facility planners who screen limited-power operations', 'Measurement instrument maintainers'],
        'prior_frontier': 'A qualified meter reports quarter-hour energy and a successor reports rolling-hour peaks.',
        'enabling_conditions': ['Exact public minute data', 'Qualified energy parser precedents', 'Approved FRONTIER verification definitions'],
        'missing_capability': 'An independently verifiable non-overlap schedule with conservative missing-reading handling.',
        'uncertainty': 'One historical household is a measurement site, with no forecast or measured capacity for other facilities.',
        'funding': 'A separate funded agreement is required to establish any entitlement.',
        'demand': 'No independent market demand was measured.',
        'rights': 'UCI source CC BY 4.0. Open-source local measurement tooling. No facility operating right.',
        'successor': 'Transfer the normalized evidence and planner interface to unseen durations and fixed prior dates.',
    }
    identity = _hash(opportunity)
    policy_sha = _hash(policy)
    criteria = {stage: _hash({'stage': stage, 'policy_sha256': policy_sha, 'opportunity_sha256': identity,
                             'criterion': condition}) for stage, condition in policy['acceptance'].items()}
    return {'opportunity': opportunity, 'opportunity_sha256': identity, 'policy': policy,
            'policy_sha256': policy_sha, 'criteria': criteria}


def _raw_date(date, pins):
    compressed = read_bounded(INPUT / _name(date), 64 * 1024)
    with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
        body = stream.read(MAX_RAW_DAY + 1)
    if len(body) > MAX_RAW_DAY or sha256(body).hexdigest() != pins[date]:
        raise ValueError(f'public civil-day extract differs: {date}')
    return body, len(compressed)


def readings(content, date):
    """Normalize a complete ordered day, retaining actual missing power as unknown."""
    rows = reader(StringIO(content.decode('ascii')), delimiter=';')
    if next(rows, None) != HEADER:
        raise ValueError('unexpected public meter columns')
    watts = []
    for minute, row in enumerate(rows):
        clock = f'{minute // 60:02}:{minute % 60:02}:00'
        if len(row) != 3 or minute >= MINUTES or row[:2] != [date, clock]:
            raise ValueError('missing, duplicate or out-of-order civil minute')
        value = row[2]
        if value in ('', '?'):
            watts.append(None)
            continue
        found = POWER.fullmatch(value)
        if not found:
            raise ValueError('active power must be a nonnegative exact number of watts')
        watts.append(1000 * int(found[1]) + int(found[2]))
    if len(watts) != MINUTES:
        raise ValueError('incomplete civil day')
    return tuple(watts)


def _limits(duration, load, limit):
    if (type(duration) is not int or not 1 <= duration <= MINUTES
            or type(load) is not int or not 1 <= load <= 100_000
            or type(limit) is not int or not 1 <= limit <= 100_000):
        raise ValueError('invalid bounded duration, load or point limit')


def _bitmap_profiles(samples, thresholds):
    """Add newly eligible minutes once and represent each threshold by a bit mask."""
    by_watts = {}
    for minute, value in enumerate(samples):
        if value is not None:
            by_watts[value] = by_watts.get(value, 0) | (1 << minute)
    levels = sorted(by_watts.items())
    mask, cursor, profiles = 0, 0, {}
    for threshold in sorted(set(thresholds)):
        while cursor < len(levels) and levels[cursor][0] <= threshold:
            mask |= levels[cursor][1]
            cursor += 1
        profiles[threshold] = mask
    return profiles


def _schedule_mask(mask, duration):
    starts = []
    while mask:
        start = (mask & -mask).bit_length() - 1
        shifted = mask >> start
        first_zero = shifted + 1
        length = (first_zero & -first_zero).bit_length() - 1
        starts.extend(range(start, start + length - duration + 1, duration))
        mask = (shifted >> length) << (start + length)
    return starts


def schedule(samples, duration, load, limit):
    """Find the earliest maximum-cardinality non-overlap schedule for one day."""
    _limits(duration, load, limit)
    if len(samples) != MINUTES or any(value is not None and (type(value) is not int or value < 0) for value in samples):
        raise ValueError('samples must be a complete normalized civil day')
    capacity = limit - load
    return _schedule_mask(_bitmap_profiles(samples, [capacity])[capacity], duration)


def _runs(samples, threshold):
    """Competent conventional run-length memoization, independent of the bitmap."""
    ranges, start = [], None
    for minute, value in enumerate(samples):
        if value is not None and value <= threshold:
            if start is None:
                start = minute
        elif start is not None:
            ranges.append((start, minute))
            start = None
    if start is not None:
        ranges.append((start, MINUTES))
    return ranges


def _schedule_runs(runs, duration):
    return [minute for start, end in runs for minute in range(start, end - duration + 1, duration)]


def _load_sql(db, content, date):
    """Load original CSV separately from the candidate parser, using exact integer SQL."""
    rows = reader(StringIO(content.decode('ascii')), delimiter=';')
    if next(rows, None) != HEADER:
        raise ValueError('independent SQL inputs have unexpected columns')
    db.execute('CREATE TABLE sample (minute INTEGER PRIMARY KEY, observed INTEGER)')
    insert = 'INSERT INTO sample VALUES (?, CAST(? AS INTEGER) * 1000 + CAST(? AS INTEGER))'
    for idx, (record_date, clock, value) in enumerate(rows):
        hours, minutes, seconds = (int(part) for part in clock.split(':'))
        if record_date != date or hours * 60 + minutes != idx or seconds != 0 or idx >= MINUTES:
            raise ValueError('independent SQL reader refused an invalid civil minute')
        if value in ('', '?'):
            db.execute('INSERT INTO sample VALUES (?, NULL)', (idx,))
        else:
            kw, milliw = value.split('.')
            if not kw.isascii() or not milliw.isascii() or not kw.isdecimal() or not milliw.isdecimal() or len(milliw) != 3:
                raise ValueError('independent SQL reader refused invalid watt precision')
            db.execute(insert, (idx, kw, milliw))
    if db.execute('SELECT count(*) FROM sample').fetchone()[0] != MINUTES:
        raise ValueError('independent SQL reader refused an incomplete day')


def _sql_schedule(db, duration, threshold):
    sql = '''WITH windows AS (
      SELECT minute, COUNT(observed) OVER framed n, MAX(observed) OVER framed maximum
        FROM sample WINDOW framed AS (ORDER BY minute ROWS BETWEEN CURRENT ROW AND ? FOLLOWING)
    ) SELECT minute FROM windows WHERE n = ? AND maximum <= ? ORDER BY minute'''
    admissible = {row[0] for row in db.execute(sql, (duration - 1, duration, threshold))}
    # Independent dynamic programming supplies the optimal count. Ties take the earliest action.
    best = [0] * (MINUTES + 1)
    for minute in range(MINUTES - 1, -1, -1):
        best[minute] = max(best[minute + 1], 1 + best[minute + duration]) if minute in admissible else best[minute + 1]
    starts, minute = [], 0
    while minute < MINUTES:
        if minute in admissible and best[minute] == 1 + best[minute + duration]:
            starts.append(minute)
            minute += duration
        else:
            minute += 1
    return starts


def _queries(policy, cohort):
    return [(date, duration, load, limit) for date in policy[f'{cohort}_dates']
            for duration in policy[f'{cohort}_durations_minutes']
            for load in policy['load_watts'] for limit in policy['limit_watts']]


def _groups(queries):
    days = {}
    for date, duration, load, limit in queries:
        _limits(duration, load, limit)
        days.setdefault(date, set()).add(limit - load)
    return days


def _transfer_index(samples, groups, pins):
    return {date: {'source_sha256': pins[date],
                   'masks': {str(level): format(mask, '0360x')
                             for level, mask in _bitmap_profiles(samples[date], levels).items()}}
            for date, levels in groups.items()}


def _load_index(path, expected, groups, pins):
    value = json.loads(_read_pin(path, expected))
    if set(value) != set(groups):
        raise ValueError('retained transfer dates differ')
    out = {}
    for date, record in value.items():
        masks = record['masks']
        if set(record) != {'source_sha256', 'masks'} or record['source_sha256'] != pins[date] or set(masks) != {str(level) for level in groups[date]}:
            raise ValueError('retained transfer scope differs')
        if any(not re.fullmatch(r'[0-9a-f]{360}', mask) for mask in masks.values()):
            raise ValueError('retained bitmap is outside the civil-minute profile')
        out[date] = {int(level): int(mask, 16) for level, mask in masks.items()}
    return out


def _observe(samples, raw, queries):
    """Recompute exact schedules and compare every dispatch start against the SQL control."""
    profiles = {date: _bitmap_profiles(samples[date], levels) for date, levels in _groups(queries).items()}
    windows = []
    for date, day_profiles in profiles.items():
        with closing(sqlite3.connect(':memory:')) as db:
            _load_sql(db, raw[date], date)
            for day, duration, load, limit in queries:
                if day != date:
                    continue
                starts = _schedule_mask(day_profiles[limit - load], duration)
                if starts != _sql_schedule(db, duration, limit - load):
                    raise ValueError(f'candidate and independent SQL route disagree on {date}')
                windows.append({'date': date, 'duration_minutes': duration, 'load_watts': load, 'limit_watts': limit,
                                'starts_local_minutes': starts, 'added_watt_minutes': len(starts) * duration * load})
    return {'cases': windows, 'examined_cases': len(queries),
            'days': {date: {'civil_minutes': MINUTES, 'unknown_readings': samples[date].count(None)}
                     for date in profiles}}


def _quality_controls(plan, raw, pins):
    training = plan['development_dates'][0]
    negative = plan['incomplete_date']
    lines = raw[training].splitlines()
    missing_power = lines.copy()
    missing_power[1] = missing_power[1].rpartition(b';')[0] + b';?'
    incomplete = [('real-incomplete-day', negative, raw[negative]),
                  ('duplicate-civil-minute', training, b'\n'.join([lines[0], lines[1], lines[1], *lines[3:]]) + b'\n')]
    rejected = []
    for scenario, date, content in incomplete:
        errors = {}
        for name, run in [('candidate', lambda: readings(content, date)),
                          ('sqlite', lambda: _sql_negative(content, date))]:
            try:
                run()
            except ValueError as error:
                errors[name] = str(error)
        if len(errors) != 2:
            raise ValueError(f'both quality routes must reject {scenario}')
        rejected.append({'scenario': scenario, 'date': date, 'rows': len(content.splitlines()) - 1, 'errors': errors})

    data = b'\n'.join(missing_power) + b'\n'
    observed = readings(data, training)
    starts = schedule(observed, 1, 1, 100_000)
    with closing(sqlite3.connect(':memory:')) as db:
        _load_sql(db, data, training)
        if observed.count(None) != 1 or starts != list(range(1, MINUTES)) or _sql_schedule(db, 1, 99_999) != starts:
            raise ValueError('unknown values were treated as verified headroom')
    try:
        _raw_date(training, {**pins, training: '0' * 64})
    except ValueError:
        pass
    else:
        raise ValueError('substituted source commitment was accepted')
    return {'structural_refusals': rejected, 'substituted_source_commitment_refused': True,
            'unknown_reading_excluded': True, 'unknown_control_origin': 'one deliberate source-row mutation',
            'partial_day_origin': 'unaltered and pinned public source extract'}


def _sql_negative(content, date):
    with closing(sqlite3.connect(':memory:')) as db:
        _load_sql(db, content, date)


def _timed(action):
    start, cpu = perf_counter_ns(), process_time_ns()
    result = action()
    return result, [perf_counter_ns() - start, process_time_ns() - cpu]


def _benchmark(path, samples, queries, cases, pins, repetitions):
    groups = _groups(queries)

    def retained_setup():
        artifact = _transfer_index(samples, groups, pins)
        expected = sha256(canonical(artifact) + b'\n').hexdigest()
        wallet.write_json(path, artifact)
        return _load_index(path, expected, groups, pins)

    retained, retained_cost = _timed(retained_setup)
    memo, memo_cost = _timed(lambda: {day: {level: _runs(samples[day], level) for level in levels}
                                     for day, levels in groups.items()})
    setup = {'retained': retained_cost, 'warm_conventional_memo': memo_cost, 'fresh_conventional_scan': [0, 0]}
    routes = {
        'retained': lambda: [_schedule_mask(retained[day][limit - load], duration)
                             for day, duration, load, limit in queries],
        'warm_conventional_memo': lambda: [_schedule_runs(memo[day][limit - load], duration)
                                           for day, duration, load, limit in queries],
        'fresh_conventional_scan': lambda: [_schedule_runs(_runs(samples[day], limit - load), duration)
                                            for day, duration, load, limit in queries],
    }
    expected = [case['starts_local_minutes'] for case in cases]
    batches = {route: [] for route in routes}
    names = tuple(routes)
    for repeat in range(repetitions):
        for offset in range(len(names)):
            name = names[(repeat + offset) % len(names)]
            observed, elapsed = _timed(routes[name])
            if observed != expected:
                raise ValueError(f'benchmark route disagrees on existing cases: {name}')
            batches[name].append(elapsed)
    return {name: {'setup_ns': setup[name], 'batch_ns': batches[name]} for name in routes}


def _cost_summary(bench, repetitions):
    routes = {'retained', 'warm_conventional_memo', 'fresh_conventional_scan'}
    if set(bench) != routes:
        raise ValueError('benchmark report omits a conventional comparison')
    summaries = {}
    for route, record in bench.items():
        if set(record) != {'setup_ns', 'batch_ns'} or len(record['batch_ns']) != repetitions:
            raise ValueError('benchmark measurement envelope differs')
        timing_pairs = [record['setup_ns'], *record['batch_ns']]
        if any(type(pair) is not list or len(pair) != 2
               or any(type(v) is not int or not 0 <= v <= 60_000_000_000 for v in pair) for pair in timing_pairs):
            raise ValueError('benchmark measurements must be bounded process observations')
        if any(0 in pair for pair in record['batch_ns']):
            raise ValueError('benchmark clock could not resolve a measurement')
        summaries[route] = [median_low(values) + (charge + repetitions - 1) // repetitions
                            for values, charge in zip(zip(*record['batch_ns'], strict=True), record['setup_ns'], strict=True)]
    return summaries


def _check_harness(connected, stage, plan, observed, accepted):
    outcome_hash = _hash(observed)
    item = {'id': stage, 'priority': 1, 'dependencies': {'policy': plan['policy_sha256'],
            'criterion': plan['criteria'][stage]}, 'spec': {'outcome_sha256': outcome_hash}}
    report = connected.successor_select(connected.evidence_index('capture-' + stage), [item], 1,
        lambda specification: {'accepted': accepted and specification['outcome_sha256'] == outcome_hash,
                               'outcome_sha256': outcome_hash})
    if report['unresolved'] or report['verification_calls'] != 1 or report['outcomes'][0]['accepted'] != accepted:
        raise ValueError('pinned HARNESS verification route disagrees')
    return report


def _flywheel(folder, connected, implementation, operation, observed, *, parent=None):
    conditions = {'operation': operation}
    record = {'instrument': implementation,
              'applicability': {'schema_version': 1, 'conditions': conditions,
                                'assumptions': ['Exact ordered civil minutes', 'Integer historical watt readings'],
                                'uncertainty': 'One historical household. Retrospective fixture evidence.', 'failures': []},
              'generative_operator': {'language': 'Python', 'program': {'module': 'qualification.frontier_capture_productive',
                                                                        'entrypoint': 'schedule'}},
              'provenance': {**connected.provenance(), 'retained_parent': parent},
              'verification': {'status': 'verified-in-scope', 'receipt_sha256': _hash(observed)},
              'costs': {}, 'exposure': [], 'supersedes': []}
    folder = folder / 'flywheel'
    retained = connected.retention.store(folder, record)
    view = connected.retention.retrieve(folder, {'schema_version': 1, 'conditions': conditions}, ROOT)
    if [item['id'] for item in view['records']] != [retained]:
        raise ValueError('cannot retrieve the verifier-tested capability in its exact scope')
    return retained


def _produce(output, harness, recorded=None):
    start, cpu = perf_counter_ns(), process_time_ns()
    p = prospective()
    policy = p['policy']
    pins = json.loads(_read_pin(INPUT / 'source-pins.json', PINS_SHA256))
    inputs = {date: _raw_date(date, pins) for date in _days(policy)}
    raw = {date: data for date, (data, _) in inputs.items()}
    datasets = {date: readings(raw[date], date) for date in (*policy['development_dates'], *policy['transfer_dates'])}
    developer = {'path': 'qualification/frontier_capture_productive.py',
                 'sha256': sha256(Path(__file__).read_bytes()).hexdigest()}
    connected = frontier_adapter.connect(harness)
    dev_queries, transfer_queries = (_queries(policy, name) for name in ('development', 'transfer'))
    controls, control_cost = _timed(lambda: _quality_controls(policy, raw, pins))
    invention, development_cost = _timed(lambda: _observe(datasets, raw, dev_queries))
    retained, retention_cost = _timed(lambda: _flywheel(output, connected, developer, CAPABILITY, invention))
    # Retrieve the verified parent before running any transfer case. The routes below use its planner and data interface.
    capture, transfer_cost = _timed(lambda: _observe(datasets, raw, transfer_queries))
    successor_retained = _flywheel(output, connected, developer, CAPABILITY + '-transfer', capture, parent=retained)
    benchmark_path = output / 'transfer-index.json'
    if recorded is None:
        benchmark = _benchmark(benchmark_path, datasets, transfer_queries, capture['cases'], pins,
                               policy['benchmark_repetitions'])
        measured = {'schema': 'sovereign.frontier-capture-measurements.v1',
                    'convention': '[wall_ns, process_cpu_ns]',
                    'environment': {'system': platform.system(), 'architecture': platform.machine(),
                                    'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version},
                    'gross_process_ns': [perf_counter_ns() - start, process_time_ns() - cpu],
                    'process_peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1024 if platform.system() == 'Linux' else 1),
                    'archive_origin_bytes': 20640916, 'compressed_inputs_bytes': sum(size for _, size in inputs.values()),
                    'decoded_inputs_bytes': sum(len(data) for data in raw.values()), 'network_bytes_in_experiment': 0,
                    'controls_ns': control_cost, 'development_ns': development_cost, 'retention_ns': retention_cost,
                    'transfer_ns': transfer_cost, 'benchmarks': benchmark,
                    'limits': 'Post-observation report writing, independently administered cost, proprietary access and commercial expenses unmeasured.'}
    else:
        measured = recorded
        wallet.write_json(benchmark_path, _transfer_index(datasets, _groups(transfer_queries), pins))
    benchmark = _cost_summary(measured['benchmarks'], policy['benchmark_repetitions'])
    savings = all(observed * 100 <= baseline * (100 - policy['minimum_successor_gain_percent'])
                  for observed, baseline in zip(benchmark['retained'], benchmark['warm_conventional_memo'], strict=True))
    discovery = {'conclusion': 'Historical load-headroom screening is actionable for the cited dataset and policy.',
                 'source_archive_sha256': policy['archive_sha256'], 'retained_parent_opportunity': prior.OPPORTUNITY,
                 'source_pins': pins, 'alternatives': policy['alternatives'],
                 'development_cases_with_feasible_intervals': sum(bool(case['starts_local_minutes']) for case in invention['cases'])}
    outcome = {'FC-D': discovery, 'FC-I': invention, 'FC-C': capture,
               'FC-S': {'verified_transfer_cases': capture['examined_cases'], 'retained_parent': retained,
                        'shareable_successor_record': successor_retained, 'setup_amortized_median_ns': benchmark,
                        'criterion_passed': savings, 'threshold_percent': policy['minimum_successor_gain_percent'],
                        'comparison': 'matched warm conventional threshold-run memo'}}
    accepted = {'FC-D': discovery['development_cases_with_feasible_intervals'] > 0, 'FC-I': True,
                'FC-C': any(case['starts_local_minutes'] for case in capture['cases']), 'FC-S': savings}
    checks = {stage: _check_harness(connected, stage, p, evidence, accepted[stage]) for stage, evidence in outcome.items()}
    graph = connected.graph({'objective': 'Screen historic minute-level headroom for bounded flexible loads',
        'workshop': {'uncertainty': 'Do retained methods transfer with a measured improvement over a warm conventional memo?',
                     'routes': policy['alternatives'], 'sources': [{'title': p['opportunity']['source']['title']},
                     {'title': 'UCI minute energy observations'}], 'case_ids': list(accepted)},
        'artifacts': {'headroom': developer}, 'verification': {'checks': [{'passed': a} for a in accepted.values()]},
        'spec': {'inherited_capability': retained}}, {'status': 'locally-verified'}, [])
    graph_bytes = (json.dumps(graph, sort_keys=True, ensure_ascii=True) + '\n').encode('ascii')
    data = {'opportunity.json': p['opportunity'], 'policy.json': policy, 'quality-controls.json': controls,
            'development.json': invention, 'transfer.json': capture, 'measurement.json': measured,
            'successor-comparison.json': outcome['FC-S'],
            'harness.json': {'source_pins': connected.provenance(), 'stages': checks}}
    claims = {}
    for stage, observation in outcome.items():
        artifact = {'schema': 'sovereign.frontier-capture-observed-stage.v1', 'stage': stage,
                    'opportunity_sha256': p['opportunity_sha256'], 'policy_sha256': p['policy_sha256'],
                    'criteria_sha256': p['criteria'][stage], 'observed_outcome_sha256': _hash(observation),
                    'implementation': developer, 'qualification_evidence_sha256': _hash(checks[stage]),
                    'quality_controls_sha256': _hash(controls), 'costs_sha256': _hash(measured),
                    'graph_sha256': sha256(graph_bytes).hexdigest(),
                    'scope': 'Public data and internally controlled technical qualification.',
                    'accepted': accepted[stage], 'retained': successor_retained if stage == 'FC-S' else retained}
        data[stage + '-evidence.json'] = artifact
        claims[stage] = {'criteria_sha256': artifact['criteria_sha256'], 'evidence_sha256': _hash(artifact),
                         'outcome_sha256': artifact['observed_outcome_sha256'], 'accepted': accepted[stage],
                         'artifact': developer, 'retained': artifact['retained']}
    result = {'schema': FORMAT, 'opportunity_sha256': p['opportunity_sha256'], 'policy_sha256': p['policy_sha256'],
              'artifact': developer, 'retained': retained, 'claims': claims,
              'transfer_cases': capture['examined_cases'], 'development_cases': invention['examined_cases'],
              'resources': {'path': 'measurement.json', 'sha256': _hash(measured)},
              'scope': 'Technical public-data measurements. External commercial and independent acceptance separately evidenced.'}
    data['receipt.json'] = result
    for filename, content in data.items():
        wallet.write_json(output / filename, content)
    (output / 'graph.json').write_bytes(graph_bytes)
    return result


def run(output, harness):
    """Run the prospective work, compare results, and atomically publish a new evidence directory."""
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with TemporaryDirectory(dir=output.parent) as temporary:
        working = Path(temporary) / 'evidence'
        working.mkdir()
        receipt = _produce(working, harness)
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        working.rename(output)
    return receipt


def verify(output, harness):
    """Re-execute source checks and deterministic results while distinguishing recorded runtime costs."""
    output = Path(output)
    if not output.is_dir() or output.is_symlink():
        raise ValueError('choose a real evidence directory')
    costs = wallet.read_json(output / 'measurement.json')
    if costs['schema'] != 'sovereign.frontier-capture-measurements.v1':
        raise ValueError('unexpected local measurements')
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        verdict = _produce(directory, harness, recorded=costs)
        expected = {path.relative_to(directory) for path in directory.rglob('*.json')}
        actual = {path.relative_to(output) for path in output.rglob('*') if path.is_file() or path.is_symlink()}
        if expected != actual or any(read_bounded(output / path, MAX_PACKET_MEMBER) != (directory / path).read_bytes()
                                     for path in expected):
            raise ValueError('retained evidence differs from the independently reconstructed study')
    return verdict


def main():
    parser = ArgumentParser(description=__doc__)
    action = parser.add_subparsers(dest='action', required=True)
    action.add_parser('prospective')
    for verb in ('build', 'verify'):
        command = action.add_parser(verb)
        command.add_argument('output', type=Path)
        command.add_argument('--harness', type=Path, required=True)
    command = action.add_parser('extract')
    command.add_argument('archive', type=Path)
    command.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.action == 'prospective':
        result = prospective()
    elif args.action == 'extract':
        result = extract(args.archive, args.output)
    else:
        result = (run if args.action == 'build' else verify)(args.output, args.harness)
    print(canonical(result).decode('ascii'))


if __name__ == '__main__':
    main()
