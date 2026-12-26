"""Exact priority and maintenance scores for validated FRONTIER queues."""

from bisect import bisect_left

from .solver import DAY


def _windows(profiles, queue, points):
    """Restrict the existing start-mask intersection to each job's window."""
    limit = queue['import_limit_watts']
    for job, value in zip(queue['jobs'], points, strict=True):
        ready = job['ready']
        size = job['duration']
        available = profiles[limit - job['load_watts']] >> ready
        starts = available & ((1 << (job['deadline'] - ready)) - 1)
        length = 1
        while length < size and starts:
            step = min(length, size - length)
            starts &= starts >> step
            length += step
        if starts:
            first = ready + (starts & -starts).bit_length() - 1
            last = ready + starts.bit_length() - 1
            yield starts, ready, size, value, first, last


def _advance(row, job, reverse=False, capture=False):
    """Update the increasing (finish, points) breakpoints in place.

    A later finish with no increase in score cannot improve any subsequent
    placement. If all prefixes fit the first slot, just append one point.
    Otherwise merge only the tail later than that slot. In reverse time
    job [s,s+d) runs from -(s+d) to -s, so the latest admissible start in
    the original coordinates is the highest set bit below a cutoff.
    """
    starts, ready, size, value, first, last = job
    if reverse:
        first, last = -last - size, -first - size
    if row[-1][0] <= first:
        end = first + size
        high = row[-1][1] + value
        row.append((end, high))
        if capture:
            return ((end, high, DAY + 1),)
        return

    index = bisect_left(row, (first + 1,))
    old = row[index:]
    high = row[index - 1][1]
    merged = old.copy()
    merged.append((first + size, high + value))
    for free, score in old:
        if free > last:
            break
        if reverse:
            possible = starts & ((1 << (1 - ready - size - free)) - 1)
            end = 1 - ready - possible.bit_length()
        else:
            possible = starts >> (free - ready)
            end = free + size + (possible & -possible).bit_length() - 1
        merged.append((end, score + value))
    merged.sort()
    del row[index:]
    for state in merged:
        if state[1] > high:
            if row[-1][0] == state[0]:
                row.pop()
            row.append(state)
            high = state[1]
    if capture:
        # Only newly winning steps need a job cut. A retained step has
        # the same points at the prior cut and one more available suffix job.
        return [(row[i][0], row[i][1], row[i + 1][0] if i + 1 < len(row) else DAY + 1)
                for i in range(index, len(row)) if row[i] not in old]


def _envelope(jobs, shortest, longest):
    row = [(0, 0)]
    cuts = [((0, 0, DAY + 1),)]
    for job in jobs:
        cuts.append(_advance(row, job, capture=True))
    base = row[-1][1]
    suffix = [(-DAY, 0)]
    intervals = []
    for i in range(len(jobs), -1, -1):
        for a, left, stop in cuts[i]:
            if a + shortest > DAY:
                break
            # Among equal optima maximize pre-outage points, then take the
            # earliest cut. A later job impossible after a cannot be in the
            # suffix. The first job that can start after a can move to the
            # prefix as soon as it fits there, increasing prefix points
            # whether or not it was previously admitted after maintenance.
            j = i
            while j < len(jobs) and jobs[j][5] < a:
                j += 1
            if j < len(jobs):
                starts, ready, size, _, first, _ = jobs[j]
                if first < a:
                    available = starts >> (a - ready)
                    first = a + (available & -available).bit_length() - 1
                if first + size < stop:
                    stop = first + size
            # A suffix starts at b. Its pair is legal on the half-open
            # interval [a, min(stop, b+1-m)). Skip the portion where the
            # preceding, higher-value suffix already fits. Later suffixes
            # can be skipped once every duration covers the whole step.
            k = bisect_left(suffix, (1 - shortest - a,)) - 1
            floor = 0
            while k >= 0:
                negative, right = suffix[k]
                end = 1 - negative
                intervals.append((left + right, a, stop, end, floor))
                floor = end
                if end - longest >= stop:
                    break
                k -= 1
        if i:
            _advance(suffix, jobs[i - 1], reverse=True)
    intervals.sort()
    return base, intervals


def _curve(intervals, minutes):
    # Each slice assignment overwrites only lower or equal feasible scores.
    result = [0] * (DAY + 1 - minutes)
    for value, a, stop, end, floor in intervals:
        end -= minutes
        if floor - minutes > a:
            a = floor - minutes
        if end > stop:
            end = stop
        if end > a:
            result[a:end] = [value] * (end - a)
    return tuple(result)


def solve(profiles, queue, points, minutes):
    """Return the optimum alone for zero duration or with all outage scores."""
    jobs = _windows(profiles, queue, points)
    if not minutes:
        row = [(0, 0)]
        for job in jobs:
            _advance(row, job)
        return row[-1][1], ()
    base, intervals = _envelope(list(jobs), minutes, minutes)
    return base, _curve(intervals, minutes)


def solve_many(profiles, queue, points, durations):
    """Project a single sparse envelope onto the requested positive durations."""
    jobs = list(_windows(profiles, queue, points))
    base, intervals = _envelope(jobs, min(durations), max(durations))
    return tuple((base, _curve(intervals, minutes)) for minutes in durations)
