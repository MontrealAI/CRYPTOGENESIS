"""#184 L1 matched ladder: read-only preflight and evidence arithmetic, not a node launcher.
The caller must verify signatures, finality, custody and resource evidence separately.
No synthetic fixture produced here is a scored chain result.
"""
import argparse
import json
import os
import shutil
from pathlib import Path
from fractions import Fraction

RUNGS = (7, 25, 37, 64, 100)
STACKS = (1, 2, 4, 7)
GIB = 1 << 30
NS = 10**9


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(x, minimum=0):
    return type(x) is int and x >= minimum


def matrix():
    """Candidate cells, not assertions that any topology is supported."""
    cells = []
    for n in RUNGS:
        for stacks in (*STACKS, None):
            if stacks is not None and stacks > n:
                continue
            first = len(cells) % 2
            order = [["SOVEREIGN", "Ethereum"], ["Ethereum", "SOVEREIGN"]]
            cells.append(dict(identities=n, logical_stacks=stacks,
                              mode="matched" if stacks else "best-supported",
                              run_order=[order[(first+r)%2] for r in range(3)],
                              workloads=["idle", "payments", "funded_jobs"],
                              status="HOLD_UNMEASURED"))
    return cells


def preflight(workspace, stop_gib):
    """Read-only: never create, delete, scan the archive, or start a process."""
    path = Path(workspace)
    require(path.is_absolute() and path.is_dir(), "existing absolute workspace required")
    require(path.resolve() == path and path != Path('/'), "explicit nonsymlink workspace required")
    require(integer(stop_gib, 1), "positive owner-approved disk stop floor required")
    free = shutil.disk_usage(path).free
    os_id = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines()
                 if '=' in line).get('ID', '').strip('"')
    reasons = []
    if os_id != 'ubuntu':
        reasons.append('not Ubuntu')
    if free < 50*GIB:
        reasons.append('less than 50 GiB free')
    if free <= stop_gib*GIB:
        reasons.append('disk stop floor reached')
    return dict(os_id=os_id, free_bytes=free, disk_stop_bytes=stop_gib*GIB,
                affinity_cpu_count=len(os.sched_getaffinity(0)),
                local_checks_pass=not reasons, reasons=reasons,
                dispatch='HOLD: owner SSD/workspace approval, no competing activity, '
                         'common resource reservation, exact build and runtime preflight still required')


def duty_counts(n, window, assigned, performed, included, online):
    """All duty IDs and identities must come from separately verified protocol records.
    online: {identity: [observed_continuous_start_ns, observed_continuous_end_ns]}.
    A process, registered key, forecast, or unsigned receipt alone is not proof.
    """
    require(n in RUNGS, 'unknown identity rung')
    start, end = window
    require(integer(start) and integer(end) and start < end, 'bad duty window')
    def pairs(rows):
        require(all(len(row) == 2 and all(isinstance(x, str) and x for x in row)
                    for row in rows), 'invalid duty identity')
        result = set(map(tuple, rows))
        require(len(result) == len(rows), 'duplicate duty record')
        return result
    a, p, i = map(pairs, (assigned, performed, included))
    owners = {who for who, _ in a}
    require(len(owners) == n and set(online) == owners, 'roster/online mismatch')
    require(i <= p <= a, 'unassigned or unperformed duty')
    require(all(integer(lo) and integer(hi) and lo <= start < end <= hi
                for lo, hi in online.values()), 'incomplete simultaneous attendance')
    return dict(assigned=len(a), performed=len(p), included=len(i), missed=len(a-p),
                performers=len({who for who, _ in p}), included_identities=len({who for who, _ in i}),
                coverage_complete=(a == p and len({who for who, _ in p}) == n))


def outcome_counts(offers, results, start, cutoff, latency_limit_ns, cpu_ns, boundaries):
    """Read-only arithmetic on verified unique outcomes and their original offer times.
    Offers: [[id, due_ns], ...]; results: [[id, verified_final_ns], ...].
    Separate refunds from paid work before calling. Deadline-valid drain results
    remain timely but are excluded from in-window throughput. cpu_ns includes
    service and drain. Equivalent finality-phase boundaries are caller-pinned.
    """
    require(integer(start) and integer(cutoff) and start < cutoff, 'bad window')
    require(integer(latency_limit_ns, 1) and integer(cpu_ns, 1), 'bad limit or CPU')
    require(len(offers) > 0 and len(dict(offers)) == len(offers), 'duplicate/empty offers')
    require(len(dict(results)) == len(results), 'duplicate completion')
    o, r = dict(offers), dict(results)
    require(all(isinstance(k, str) and k and integer(v) and start <= v < cutoff
                for k, v in offers), 'invalid offer')
    require(set(r) <= set(o) and all(integer(t) and t >= o[k] for k, t in results),
            'unknown or premature completion')
    require(len(boundaries) >= 3 and list(boundaries) == sorted(set(boundaries))
            and all(integer(t) and start < t <= cutoff for t in boundaries), 'bad phase samples')
    delays = sorted(r[k]-o[k] for k in r)
    timely = sum(t-o[k] <= latency_limit_ns for k, t in r.items())
    in_window = sum(t <= cutoff and t-o[k] <= latency_limit_ns for k, t in r.items())
    backlog = [sum(due < t and (k not in r or r[k] >= t) for k, due in o.items())
               for t in boundaries]
    x = [t-boundaries[0] for t in boundaries]
    slope_num = len(x)*sum(t*b for t,b in zip(x, backlog))-sum(x)*sum(backlog)
    def percentile(p):
        return delays[(len(delays)*p+99)//100-1] if delays else None
    return dict(offers=len(o), verified=len(r), timely=timely,
                timely_in_window=in_window, timely_in_drain=timely-in_window,
                late=len(r)-timely, missing=len(o)-len(r),
                drained=sum(t>cutoff for t in r.values()), p95_ns=percentile(95), p99_ns=percentile(99),
                max_ns=max(delays, default=None), backlog=backlog,
                positive_backlog_trend=slope_num>0,
                on_time_per_second=float(Fraction(in_window*NS, cutoff-start)),
                cpu_seconds_per_timely=float(Fraction(cpu_ns, timely*NS)) if timely else None,
                arithmetic_pass=(timely==len(o) and max(backlog)<=backlog[0] and slope_num<=0))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('matrix')
    pf = sub.add_parser('preflight')
    pf.add_argument('workspace')
    pf.add_argument('--disk-stop-gib', type=int, required=True)
    sc = sub.add_parser('score')
    sc.add_argument('record', type=Path)
    args = p.parse_args()
    if args.action == 'matrix':
        result = matrix()
    elif args.action == 'preflight':
        result = preflight(args.workspace, args.disk_stop_gib)
    else:
        row = json.loads(args.record.read_text())
        result = dict(duties=duty_counts(**row['duties']),
                      outcomes=outcome_counts(**row['outcomes']) if row.get('outcomes') is not None else None,
                      disposition='ARITHMETIC ONLY: require verified protocol evidence, '
                                  'matched budget, topology, fault results and independent review')
    print(json.dumps(result, sort_keys=True, indent=2))
    if args.action == 'preflight' and not result['local_checks_pass']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
