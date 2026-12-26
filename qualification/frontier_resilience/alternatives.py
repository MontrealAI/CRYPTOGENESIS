"""Exact comparators for validated FRONTIER queues and authenticated profiles.

For outage [t,t+m), the last accepted job before the outage defines a cut
in the ordered queue. At each cut combine the best prefix finishing by t
with the best suffix starting at or after t+m. The two schedules concatenate
legally, and every feasible schedule has such a cut. Include both empty sides.
"""

from bisect import bisect_left
from operator import add
from struct import unpack_from

from qualification.frontier_dispatch import bitmap_starts


_SIZE = 1441  # Time boundaries, including midnight at the end of the day.


def _options(profiles, queue, points):
    """Group consecutive feasible starts into inclusive runs, in time order."""
    for job, reward in zip(queue['jobs'], points, strict=True):
        duration = job['duration']
        mask = profiles[queue['import_limit_watts'] - job['load_watts']]
        starts = bitmap_starts(mask, duration) & ((1 << (job['deadline'] - duration + 1)) - 1)
        starts &= -1 << job['ready']
        runs = []
        while starts:
            low_bit = starts & -starts
            first = low_bit.bit_length() - 1
            raised = starts + low_bit  # Carry through this run of ones.
            last = (raised & -raised).bit_length() - 2
            runs.append((first, last))
            starts &= raised
        if runs:
            yield duration, reward, runs


def _advance(row, duration, reward, runs):
    """Time-indexed prefix DP. The old row is monotone on every start run."""
    best = row.copy()
    stop = _SIZE
    for first, last in reversed(runs):
        for start in range(first, last + 1):
            value = row[start] + reward
            end = start + duration
            if value > row[end]:
                best[end] = value
        # Through the following gap, reuse the last feasible placement
        # until the skip option catches up or the next run begins.
        gap = last + duration + 1
        final = row[last] + reward
        until = bisect_left(row, final, gap, stop)
        best[gap:until] = [final] * (until - gap)
        stop = first + duration
    return best


def conventional(profiles, queue, points, minutes):
    """Conventional dense dynamic programming with a time-reversed second pass."""
    jobs = list(_options(profiles, queue, points))
    prefix = []
    row = [0] * _SIZE
    for job in jobs:
        if minutes:
            prefix.append(row)
        row = _advance(row, *job)
    if not minutes:
        return row[-1], ()
    count = _SIZE - minutes
    curve = row[:count]
    reverse = [0] * _SIZE
    for duration, reward, runs in reversed(jobs):
        limit = _SIZE - 1 - duration
        mirrored = [(limit - last, limit - first) for first, last in reversed(runs)]
        reverse = _advance(reverse, duration, reward, mirrored)
        sums = map(add, prefix.pop(), reverse[count - 1::-1])
        curve = list(map(max, curve, sums))
    return row[-1], tuple(curve)


def assisted(profiles, queue, points, minutes):
    """AI-designed comparator performing parallel score arithmetic in one integer.

    Each time boundary has a byte-aligned score and one high guard bit.
    Slice copies gather whole feasible runs. In gaps, monotonicity makes
    just the nearest feasible placement sufficient. Arithmetic is exact
    because a prefix and its complementary suffix use disjoint jobs.
    """
    width = (sum(points).bit_length() + 8) // 8
    bits = width * 8
    unit = ((1 << (_SIZE * bits)) - 1) // ((1 << bits) - 1)
    guard = unit << (bits - 1)
    size = _SIZE * width

    def maximum(left, right):
        # One guarded subtraction sets exactly those high bits where
        # left >= right. Expand each to the payload bits of its own lane.
        flags = ((left | guard) - right) & guard
        select = flags - (flags >> (bits - 1))
        return right ^ ((left ^ right) & select)

    def advance(row, duration, reward, runs, reverse=False):
        take = (row + unit * reward).to_bytes(size, 'little')
        proposal = bytearray(size)
        distance = duration * width
        if reverse:
            previous = 0
            for first, last in runs:
                lo, hi = first * width, (last + 1) * width
                source = lo + distance
                proposal[previous:lo] = take[source:source + width] * ((lo - previous) // width)
                proposal[lo:hi] = take[source:hi + distance]
                previous = hi
        else:
            following = size
            for first, last in reversed(runs):
                lo, hi = first * width, (last + 1) * width
                end = hi + distance
                proposal[lo + distance:end] = take[lo:hi]
                proposal[end:following] = take[hi - width:hi] * ((following - end) // width)
                following = lo + distance
        return maximum(row, int.from_bytes(proposal, 'little'))

    jobs = list(_options(profiles, queue, points))
    prefix = []
    row = 0
    for job in jobs:
        if minutes:
            prefix.append(row)
        row = advance(row, *job)
    optimum = row >> ((_SIZE - 1) * bits)
    if not minutes:
        return optimum, ()
    curve, suffix = row, 0
    for job in reversed(jobs):
        suffix = advance(suffix, *job, reverse=True)
        curve = maximum(curve, prefix.pop() + (suffix >> (minutes * bits)))
    raw = curve.to_bytes(size, 'little')
    code = {1: 'B', 2: 'H', 4: 'I', 8: 'Q'}.get(width)
    if code:
        return optimum, unpack_from(f'<{_SIZE - minutes}{code}', raw)
    return optimum, tuple(int.from_bytes(raw[i:i + width], 'little')
                          for i in range(0, (_SIZE - minutes) * width, width))
