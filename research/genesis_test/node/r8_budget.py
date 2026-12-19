"""Offline r8 field sizing. No network, operator data or authorization.

Run python -B r8_budget.py WALLET_ZIP NODE_ZIP for the h652 example.
All byte allowances must refer to the same interval. Model the worst case
where B serves all planned scans, including redirected A work. Charge every
service for retries, using aggregate allowances AFTER other usage and reserves.
Either gateway may serve both NODE joins. Reserve both syncs and their
retries on each route, counting the transfers once in the shared pool.
Measure burst limits separately. The 141 calls/min observed at h652 is a
stress estimate, never a guarantee of availability or free service.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

WALLET = ('c0b09e99b5c38383054f3aa739e39e8195c1cdafa8cd2b30737c3c7edbb8e9e8', 15437569)
NODE = ('f957f122e72501e29382101d763d5dce42e3ed48f5cf2a533b5795df1a2ea0c4', 20032075)
H652 = 71762325


def verify(path, pin):
    digest, size = pin
    if path.stat().st_size != size or sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('wrong r8 package')


def positive(value):
    value = int(value)
    if value <= 0:
        raise argparse.ArgumentTypeError('expected positive integer')
    return value


def estimate(a):
    # Count a fresh scan and every return on both edges. Each retry is
    # budgeted as a full transfer, including the two independent NODE joins.
    attempts = 1 + a.retries
    per_edge = a.readers * (a.returns + 1) * attempts * a.scan
    installers = (NODE[1] * 2 + WALLET[1]) * attempts
    known = 2 * per_edge + installers
    missing = []
    def required(field):
        value = getattr(a, field)
        if value is None:
            missing.append(field)
            return 0
        return value
    sync = required('sync') * 2 * attempts
    # Non-body reserves are for the full interval including all retries.
    extra_a = required('extra_a')
    extra_b = required('extra_b')
    # Alternative routing scenarios, not simultaneous copies of each join.
    needed_a = per_edge + sync + extra_a
    needed_b = 2 * per_edge + sync + extra_b
    total = known + sync + extra_a + extra_b + required('backup') + required('other')
    a_limit = required('free_a')
    b_limit = required('free_b')
    pooled = required('free_total')
    if not a.no_paid_overflow:
        missing.append('no_paid_overflow')
    if not a.measured:
        missing.append('measured')
    # Every reader can land on one surviving edge. Retries are serialized
    # after the prior window. Use measured peaks for concurrent retries.
    peak = a.readers * a.peak
    shared = a.same_ip * a.peak
    short = []
    if peak > 480:
        short.append('edge requests/60s')
    if shared > 160:
        short.append('shared IP requests/60s')
    if a_limit and needed_a > a_limit:
        short.append('A')
    if b_limit and needed_b > b_limit:
        short.append('B after A loss')
    if pooled and total > pooled:
        short.append('aggregate')
    return dict(packages='matched r8', body_per_edge=per_edge, body_after_loss=2*per_edge,
                sync_bytes=sync, required_a=needed_a, required_b_after_loss=needed_b,
                installer_bytes=installers, aggregate_lower_bound=total,
                concurrent_calls_60s=peak, same_ip_calls_60s=shared,
                missing=missing, over_budget=short,
                arithmetic_fits=not (missing or short), field_pass=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('wallet', type=Path)
    p.add_argument('node', type=Path)
    p.add_argument('--readers', type=positive, default=2, help='simultaneous browsers')
    p.add_argument('--same-ip', type=positive, default=1, help='largest reader group behind one IP')
    p.add_argument('--returns', type=int, default=1, help='return scans per reader per gateway')
    p.add_argument('--retries', type=int, default=1, help='complete retries per download')
    p.add_argument('--scan', type=positive, default=H652, help='worst full body scan including growth')
    p.add_argument('--peak', type=positive, default=141, help='peak calls per reader in 60s')
    p.add_argument('--sync', type=positive, help='one full NODE sync in bytes, excluding installer')
    p.add_argument('--extra-a', type=positive, help='A non-body traffic including TLS, status and payments')
    p.add_argument('--extra-b', type=positive, help='B non-body traffic including redirected work')
    p.add_argument('--backup', type=positive, help='all backup and recovery bytes')
    p.add_argument('--other', type=positive, help='remaining bytes including witnesses, relays and discovery')
    for key in ('a', 'b', 'total'):
        p.add_argument('--free-'+key, type=positive, help='remaining unpaid byte allowance for '+key)
    p.add_argument('--no-paid-overflow', action='store_true', help='paid overflow confirmed disabled')
    p.add_argument('--measured', action='store_true', help='inputs checked on the intended configuration')
    a = p.parse_args()
    if min(a.returns, a.retries) < 0 or a.same_ip > a.readers:
        p.error('invalid counts')
    try:
        verify(a.wallet, WALLET)
        verify(a.node, NODE)
    except (OSError, ValueError):
        p.error('cannot verify the two pinned r8 ZIPs')
    result = estimate(a)
    print(json.dumps(result, indent=2))
    return 0 if result['arithmetic_fits'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
