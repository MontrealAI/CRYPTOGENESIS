"""Check the scope and association rules against a pinned TEST archive."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from .artifacts import require
from .spl_local_roundtrip import replay_source


def run(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, 'Direct SPL receipt differs from the selected digest')
    report = json.loads(raw)
    scope, rows = report['scope'], report['source_receipts']
    bridge, holder = report['native_bridge'], report['native_holder']
    other = '0x' + '0' * 40
    cases = (
        ('different-recipient', scope, rows, bridge, other, 'Signed source memo differs'),
        ('different-settlement', scope, rows, other, holder, 'Signed source memo differs'),
        ('duplicate-receipt', scope, [*rows, rows[-1]], bridge, holder, 'Direct SPL receipt sequence differs'),
        ('unsupported-scope', {**scope, 'source_network': 'unregistered'}, rows, bridge, holder,
         'Unsupported direct SPL qualification scope'),
    )
    results = []
    for name, scoped, evidence, settlement, recipient, error in cases:
        try:
            replay_source(scoped, evidence, settlement, recipient)
        except ValueError as refused:
            require(error in str(refused), 'Direct SPL control failed for another reason')
            results.append(name)
        else:
            raise AssertionError('Direct SPL association control accepted an ineligible input')
    return {'schema': 'sovereign.direct-spl-association-controls.v1', 'report_sha256': digest, 'rejected': results}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('--receipt-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.receipt, args.receipt_sha256), sort_keys=True))


if __name__ == '__main__':
    main()
