"""Matched multi-duration controls for validated FRONTIER queues.

Both comparators compute one forward and one reverse pass. Initialize each
curve with the empty-suffix option. For any other optimal schedule, cut after
the last admitted pre-outage job, or at zero if none. At cut i, time t must
be at least the earliest finish of job i-1 and t+m no later than some suffix
job's last start. If job i cannot fit after the outage AND can fit before,
move the cut right one job without adding it. This preserves the schedule
and the lower bound. Repeat to obtain the clipped ranges in _cuts. Retain
the case where a job fits neither side, which can tie two adjacent cuts.
"""

from operator import add
from struct import unpack_from

from qualification.frontier_resilience.alternatives import _SIZE, _advance, _options


def _cuts(jobs, durations):
    earliest = [0] + [runs[0][0] + size for size, _, runs in jobs]
    last = -1
    for i in reversed(range(len(jobs))):
        job = jobs[i]
        latest = job[2][-1][1]
        last = max(last, latest)
        windows = []
        for k, m in enumerate(durations):
            end = min(last - m + 1, max(latest - m + 1, earliest[i + 1]))
            if m and earliest[i] < end:
                windows.append((k, m, earliest[i], end))
        yield job, windows


def conventional_many(profiles, queue, points, durations):
    """Dense DP. Use contiguous portions of the same score rows for each length."""
    jobs = list(_options(profiles, queue, points))
    prefix = []
    row = [0] * _SIZE
    for job in jobs:
        prefix.append(row)
        row = _advance(row, *job)
    curves = [row[:_SIZE - m] if m else [] for m in durations]
    reverse = [0] * _SIZE
    for (size, reward, runs), windows in _cuts(jobs, durations):
        limit = _SIZE - 1 - size
        mirrored = [(limit - last, limit - first) for first, last in reversed(runs)]
        reverse = _advance(reverse, size, reward, mirrored)
        left = prefix.pop()
        for k, m, a, b in windows:
            right = reverse[_SIZE - b - m:_SIZE - a - m][::-1]
            sums = map(add, left[a:b], right)
            curve = curves[k]
            curve[a:b] = [x if x > y else y for x, y in zip(sums, curve[a:b])]
    return tuple((row[-1], tuple(curve)) for curve in curves)


def assisted_many(profiles, queue, points, durations):
    """Packed comparator adapted from frozen alternatives.assisted.

    Keep each time boundary in its own byte-aligned lane, reserving the
    top bit for a guarded comparison. Since the two sides use disjoint
    jobs, no sum can exceed the total priority or carry into the next lane.
    """
    width = (sum(points).bit_length() + 8) // 8
    bits = width * 8
    unit = ((1 << (_SIZE * bits)) - 1) // ((1 << bits) - 1)
    guard = unit << (bits - 1)
    size = _SIZE * width

    def maximum(left, right, guards):
        flags = ((left | guards) - right) & guards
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
        return maximum(row, int.from_bytes(proposal, 'little'), guard)

    jobs = list(_options(profiles, queue, points))
    prefix = []
    row = 0
    for job in jobs:
        prefix.append(row.to_bytes(size, 'little'))
        row = advance(row, *job)
    optimum = row >> ((_SIZE - 1) * bits)
    raw = row.to_bytes(size, 'little')
    curves = [bytearray(raw[:size - m * width]) if m else bytearray() for m in durations]
    suffix = 0
    for job, windows in _cuts(jobs, durations):
        suffix = advance(suffix, *job, reverse=True)
        right = suffix.to_bytes(size, 'little')
        left = prefix.pop()
        for k, m, a, b in windows:
            lo, hi, gap = a * width, b * width, m * width
            proposed = int.from_bytes(left[lo:hi], 'little') + int.from_bytes(right[lo + gap:hi + gap], 'little')
            curve = curves[k]
            guards = guard >> ((size - (hi - lo)) * 8)
            best = maximum(int.from_bytes(curve[lo:hi], 'little'), proposed, guards)
            curve[lo:hi] = best.to_bytes(hi - lo, 'little')

    def unpack(curve):
        code = {1: 'B', 2: 'H', 4: 'I', 8: 'Q'}.get(width)
        if code:
            return unpack_from(f'<{len(curve) // width}{code}', curve)
        return tuple(int.from_bytes(curve[i:i + width], 'little') for i in range(0, len(curve), width))

    return tuple((optimum, unpack(curve)) for curve in curves)
