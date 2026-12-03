"""Dispatch an ordered retrospective queue from the published FRONTIER headroom index."""

from argparse import ArgumentParser
from bisect import bisect_left
from hashlib import sha256
from pathlib import Path
import platform
import re
import resource
from statistics import median
from time import perf_counter_ns, process_time_ns

from cryptogenesis import wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded
from qualification import frontier_capture_productive as parent


POLICY_SHA256 = '90f46a58b846de3298e52a5e8e0ace7082fd8dfbfccf2c597d9f01f4877dcb79'
INDEX_SHA256 = '874d896f6d7dd8322b74fa5169f1b25721dc9b4c422de61a97f6490fe26f3be5'
MAX_JOBS = 64


def validate_queue(queue):
    if type(queue) is not dict or set(queue) != {'import_limit_watts', 'jobs'}:
        raise ValueError('expected an import limit and ordered jobs')
    limit, jobs = queue['import_limit_watts'], queue['jobs']
    if type(limit) is not int or not 1 <= limit <= 100_000 or type(jobs) is not list or not 1 <= len(jobs) <= MAX_JOBS:
        raise ValueError('request exceeds the import or queue bounds')
    seen = set()
    for job in jobs:
        if type(job) is not dict or set(job) != {'id', 'ready', 'deadline', 'duration', 'load_watts'}:
            raise ValueError('a job needs its identity, availability, duration and load')
        key = job['id']
        if type(key) is not str or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', key) or key in seen:
            raise ValueError('every job needs a distinct bounded identifier')
        if any(type(job[name]) is not int for name in ('ready', 'deadline', 'duration', 'load_watts')):
            raise ValueError('job quantities require exact integers')
        if not (0 <= job['ready'] < job['deadline'] <= parent.MINUTES
                and 1 <= job['duration'] <= job['deadline'] - job['ready']
                and 1 <= job['load_watts'] <= 100_000):
            raise ValueError('job exceeds its retrospective operating window')
        seen.add(key)


def sources():
    policy = parent._policy()
    pins = loads(parent._read_pin(parent.INPUT / 'source-pins.json', parent.PINS_SHA256))
    return parent._groups(parent._queries(policy, 'transfer')), pins


def rebuild_index(path):
    """Reconstruct the byte-identical published transfer index from its retained public input rows."""
    groups, pins = sources()
    samples = {day: parent.readings(parent._raw_date(day, pins)[0], day) for day in groups}
    index = parent._transfer_index(samples, groups, pins)
    if sha256(canonical(index) + b'\n').hexdigest() != INDEX_SHA256:
        raise ValueError('reconstructed index differs from the released study')
    wallet.write_json(path, index)


def inputs(index):
    groups, pins = sources()
    return parent._load_index(index, INDEX_SHA256, groups, pins), pins


def bitmap_starts(mask, duration):
    """Intersect eligible minutes to find every start of a consecutive run."""
    length = 1
    while length < duration:
        extension = min(length, duration - length)
        mask &= mask >> extension
        length += extension
    return mask


def bitmap_route(profiles, queue):
    feasible = {}
    for job in queue['jobs']:
        key = (queue['import_limit_watts'] - job['load_watts'], job['duration'])
        if key[0] not in profiles:
            raise ValueError('requested headroom lies outside the authenticated index')
        if key not in feasible:
            feasible[key] = bitmap_starts(profiles[key[0]], key[1])

    def first(key, ready):
        possible = feasible[key] >> ready
        return ready + (possible & -possible).bit_length() - 1 if possible else None

    return first


def conventional_route(samples, queue):
    """Prepare a conventional run-length lookup with binary search over eligible spans."""
    feasible, runs = {}, {}
    for job in queue['jobs']:
        threshold, duration = queue['import_limit_watts'] - job['load_watts'], job['duration']
        if threshold not in runs:
            runs[threshold] = parent._runs(samples, threshold)
        if (threshold, duration) not in feasible:
            feasible[threshold, duration] = [(stop - duration, start) for start, stop in runs[threshold]
                                            if stop - start >= duration]

    def first(key, ready):
        spans = feasible[key]
        index = bisect_left(spans, (ready,))
        return max(ready, spans[index][1]) if index < len(spans) else None

    return first


def plan(queue, first):
    """The earliest finish for an admitted count dominates every later finish at that count."""
    best = [(0, ())]
    for job in queue['jobs']:
        updated = best.copy()
        key = (queue['import_limit_watts'] - job['load_watts'], job['duration'])
        for count, (previous, schedule) in enumerate(best):
            start = first(key, max(previous, job['ready']))
            if start is None or start + job['duration'] > job['deadline']:
                continue
            end = start + job['duration']
            if count + 1 < len(updated) and updated[count + 1][0] <= end:
                continue
            proposal = (end, (*schedule, (job['id'], start, end)))
            if count + 1 == len(updated):
                updated.append(proposal)
            else:
                updated[count + 1] = proposal
        best = updated
    return best[-1][1]


def raw_optimum(samples, queue):
    """Independent time-indexed recurrence using raw readings including missing minutes."""
    best = [0] * (len(samples) + 1)
    for job in queue['jobs']:
        previous, valid = best, 0
        best = previous.copy()
        for end, watts in enumerate(samples, 1):
            if watts is not None and watts + job['load_watts'] <= queue['import_limit_watts']:
                valid += 1
            else:
                valid = 0
            best[end] = max(best[end - 1], previous[end])
            start = end - job['duration']
            if valid >= job['duration'] and start >= job['ready'] and end <= job['deadline']:
                best[end] = max(best[end], 1 + previous[start])
    return best[-1], best.index(best[-1])


def verify_schedule(samples, queue, schedule):
    ordered = iter(queue['jobs'])
    previous = 0
    for identity, start, end in schedule:
        job = next((job for job in ordered if job['id'] == identity), None)
        if (job is None or type(start) is not int or type(end) is not int
                or start < max(job['ready'], previous) or end > job['deadline'] or end - start != job['duration']
                or any(w is None or w + job['load_watts'] > queue['import_limit_watts'] for w in samples[start:end])):
            raise ValueError('scheduled operation violates the queue or raw meter observations')
        previous = end
    if (len(schedule), previous) != raw_optimum(samples, queue):
        raise ValueError('schedule misses the independently calculated admission or completion optimum')


def observed(action):
    wall, cpu = perf_counter_ns(), process_time_ns()
    result = action()
    return result, [perf_counter_ns() - wall, process_time_ns() - cpu]


def dispatch(index, queue, dates, repetitions=1):
    validate_queue(queue)
    (profiles, pins), index_cost = observed(lambda: inputs(index))
    if not dates or len(set(dates)) != len(dates) or not set(dates) <= profiles.keys():
        raise ValueError('choose distinct transfer dates from the authenticated index')
    if type(repetitions) is not int or not 1 <= repetitions <= 100:
        raise ValueError('measurement repetitions outside profile')
    days = {}
    for date in dates:
        def load():
            raw, size = parent._raw_date(date, pins)
            return parent.readings(raw, date), size, len(raw)

        (samples, compressed, decoded), raw_cost = observed(load)
        bitmap, bitmap_cost = observed(lambda: bitmap_route(profiles[date], queue))
        conventional, conventional_cost = observed(lambda: conventional_route(samples, queue))
        routes = (('retained', bitmap), ('conventional', conventional))
        measurements = {name: [] for name, _ in routes}
        for repetition in range(repetitions):
            decisions = []
            for name, first in routes[::1 if repetition % 2 == 0 else -1]:
                schedule, cost = observed(lambda: plan(queue, first))
                decisions.append(schedule)
                measurements[name].append(cost)
            if decisions[0] != decisions[1]:
                raise ValueError('retained schedule differs from conventional memo')
        schedule = decisions[0]
        _, verification_cost = observed(lambda: verify_schedule(samples, queue, schedule))
        served = {identity for identity, _, _ in schedule}
        days[date] = {'schedule': [{'id': key, 'start': start, 'end': end} for key, start, end in schedule],
                      'declined': [j['id'] for j in queue['jobs'] if j['id'] not in served],
                      'modeled_workload_minutes': sum(end - start for _, start, end in schedule),
                      'source_sha256': pins[date], 'compressed_bytes': compressed, 'decoded_bytes': decoded,
                      'raw_read_parse_ns': raw_cost, 'raw_optimality_verification_ns': verification_cost,
                      'retained_setup_ns': bitmap_cost, 'conventional_setup_ns': conventional_cost,
                      'median_warm_query_ns': {name: [int(median(x)) for x in zip(*runs)] for name, runs in measurements.items()}}
    decision = {'queue_sha256': sha256(canonical(queue)).hexdigest(), 'index_sha256': INDEX_SHA256,
                'days': {date: {key: record[key] for key in ('source_sha256', 'schedule', 'declined')}
                         for date, record in days.items()}}
    return {'schema': 'sovereign.frontier-dispatch.v1', 'decision_sha256': sha256(canonical(decision)).hexdigest(),
            'index_sha256': INDEX_SHA256, 'queue_sha256': decision['queue_sha256'], 'days': days,
            'index_read_and_validate_ns': index_cost, 'repetitions': repetitions, 'timings': '[elapsed_ns, process_cpu_ns]',
            'economic_scope': 'Retrospective modeled jobs. No observed external acceptance, receipts or live dispatch.'}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('index', type=Path, help='transfer-index.json from the certified headroom study')
    parser.add_argument('--queue', type=Path, help='JSON queue with import_limit_watts and jobs, used with --date')
    parser.add_argument('--date', action='append', help='archived transfer date, in source notation')
    parser.add_argument('--rebuild-index', action='store_true', help='create a fresh matching index from public source rows')
    args = parser.parse_args()
    if bool(args.queue) != bool(args.date):
        parser.error('use --queue and --date together or omit both for the frozen study')

    def run():
        rebuilding = None
        if args.rebuild_index:
            _, rebuilding = observed(lambda: rebuild_index(args.index))
        if args.queue:
            result = dispatch(args.index, loads(read_bounded(args.queue, 32_768)), args.date)
        else:
            policy = loads(parent._read_pin(parent.INPUT / 'dispatch-policy.json', POLICY_SHA256))
            result = dispatch(args.index, {key: policy[key] for key in ('jobs', 'import_limit_watts')},
                              parent._policy()['transfer_dates'], policy['repetitions'])
            result['prospective_policy_sha256'] = POLICY_SHA256
        return result | {'index_reconstruction_ns': rebuilding}

    result, total = observed(run)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result.update(measured_call_ns=total, max_rss_bytes=peak * (1024 if platform.system() == 'Linux' else 1),
                  runtime={'system': platform.system(), 'machine': platform.machine(), 'python': platform.python_version()})
    print(canonical(result).decode('ascii'))


if __name__ == '__main__':
    main()
