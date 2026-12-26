"""Seeded synthetic queues and an independent raw-row dispatch oracle."""

from bisect import bisect_left
from functools import cache
from random import Random


DATES = ('6/1/2010', '10/7/2010', '20/11/2010')
# Jobs, outage, first release, spacing, release jitter, max duration, max slack
# (all times in minutes). Includes day-wide, rush and burst workloads.
STRATA = (
    (8, 15, 60, 160, 40, 90, 180),
    (12, 30, 300, 22, 30, 40, 45),
    (18, 45, 30, 75, 85, 75, 240),
    (24, 60, 630, 12, 60, 30, 90),
    (36, 90, 15, 38, 120, 60, 180),
    (48, 120, 30, 27, 60, 45, 75),
)


def cases(seed: int):
    """Yield all 18 date/queue/points/outage tuples without inspecting any readings."""
    if type(seed) is not int:
        raise ValueError('expected an integer workload seed')
    rng = Random(seed)
    for group, (n, outage, offset, spacing, jitter, duration_cap, slack_cap) in enumerate(STRATA):
        for day, date in enumerate(DATES):
            limit = (1600, 2600, 4200)[(group + day) % 3]
            jobs, points = [], []
            for i in range(n):
                duration = rng.randint(5, duration_cap)
                release = offset + i * spacing + rng.randint(-jitter, jitter)
                ready = min(1440 - duration, max(0, release))
                slack = 0 if i % 7 == 6 else rng.randint(0, slack_cap)
                jobs.append({'id': f'q{group}-{day}-{i}', 'ready': ready,
                             'deadline': min(1440, ready + duration + slack),
                             'duration': duration, 'load_watts': rng.choice((250, 500, 900))})
                points.append(rng.randint(1, 100))
            yield date, {'import_limit_watts': limit, 'jobs': jobs}, tuple(points), outage


def optimum(samples, queue, points, minutes):
    """Exact priority and blackout curve for a validated ordered queue.

    Uses raw readings, no retained index or other solver. Short horizons are
    allowed for exhaustive verification. Zero minutes requests the score alone.
    """
    jobs = queue['jobs']
    if type(minutes) is not int or not 0 <= minutes <= len(samples):
        raise ValueError('invalid blackout length')
    if len(points) != len(jobs) or any(type(p) is not int or p < 1 for p in points):
        raise ValueError('expected one positive integer per job')
    placements = []
    for job in jobs:
        threshold = queue['import_limit_watts'] - job['load_watts']
        duration = job['duration']
        starts = []
        run = 0
        for t in range(job['ready'], job['deadline']):
            watts = samples[t]
            run = run + 1 if watts is not None and watts <= threshold else 0
            if run >= duration:
                starts.append(t + 1 - duration)
        placements.append((duration, starts))

    # All times before the first remaining feasible placement have exactly
    # the same continuations. Coalesce them to keep the memo small.
    earliest = [len(samples)] * (len(jobs) + 1)
    for i in reversed(range(len(jobs))):
        starts = placements[i][1]
        earliest[i] = min(earliest[i + 1], starts[0]) if starts else earliest[i + 1]

    def score(left, right):
        # Exclude a placement iff its end > left AND its start < right.
        # In the relaxed problem left may exceed right. A long job spanning
        # both boundaries still conflicts with every possible outage.
        @cache
        def best(i, free):
            if i == len(jobs):
                return 0
            next_ready = earliest[i + 1]
            skip = best(i + 1, max(free, next_ready))
            duration, starts = placements[i]
            pos = bisect_left(starts, free)
            if pos < len(starts) and starts[pos] + duration > left and starts[pos] < right:
                pos = bisect_left(starts, right)
            if pos == len(starts):
                return skip
            # Earliest permitted start leaves every later option available.
            return max(skip, points[i] + best(i + 1, max(starts[pos] + duration, next_ready)))

        answer = best(0, 0)
        best.cache_clear()
        return answer

    unrestricted = score(len(samples), 0)
    if not minutes:
        return unrestricted, ()
    curve = [0] * (len(samples) - minutes + 1)

    def solve(a, b):
        # Across starts a..b, exclude placements blocked at any start for
        # a lower bound and at every start for an upper bound. Equal bounds
        # certify the whole interval. Otherwise subdivide to single minutes.
        lower = score(a, b + minutes)
        if a == b or lower == unrestricted or lower == score(b, a + minutes):
            curve[a:b + 1] = [lower] * (b - a + 1)
        else:
            mid = (a + b) // 2
            solve(a, mid)
            solve(mid + 1, b)

    solve(0, len(curve) - 1)
    return unrestricted, tuple(curve)
