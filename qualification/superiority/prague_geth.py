"""Replay the pinned upstream Prague state roots with the Geth release tool."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path
from subprocess import run
import tarfile
from tempfile import TemporaryDirectory

from qualification.prague.differential.sparse import MEMBERS, PREFIX
from qualification.prague.differential.verify_published import ARCHIVE, project


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def geth_results(output, diagnostics):
    # The named JSON result array goes to stdout. On this release, the default
    # per-case root stream goes to stderr; Go may order the fixture map differently.
    rows = json.loads(output)
    if not isinstance(rows, list):
        raise ValueError('Geth did not return the result array')
    roots = [json.loads(line) for line in diagnostics.splitlines() if line.strip()]
    if (any(not isinstance(value, dict) or set(value) != {'stateRoot'} for value in roots) or
            Counter(value['stateRoot'] for value in roots) != Counter(row.get('stateRoot') for row in rows)):
        raise ValueError('Geth diagnostics and result roots differ')
    return rows


def campaign(fixture, executable, executable_sha256):
    if digest(fixture) != ARCHIVE or digest(executable) != executable_sha256:
        raise ValueError('fixture or executable digest differs from the supplied trust record')
    members = []
    with tarfile.open(fixture, 'r:gz') as archive, TemporaryDirectory() as directory:
        for name, (expected_count, expected_sha) in MEMBERS.items():
            member = PREFIX + name + '/call_types.json'
            entry = archive.getmember(member)
            if not entry.isfile() or not 1 <= entry.size <= 1_000_000:
                raise ValueError('fixture member exceeds budget or has wrong type')
            data = archive.extractfile(entry).read()
            if sha256(data).hexdigest() != expected_sha:
                raise ValueError('fixture member digest differs')
            expected = {row['name']: row['original_post_root'] for row in project(data)['cases']}
            if len(expected) != expected_count:
                raise ValueError('fixture member contains the wrong number of cases')
            path = Path(directory) / f'{name}.json'
            path.write_bytes(data)
            result = run([str(executable.resolve()), 'statetest', str(path)],
                         capture_output=True, timeout=60, text=True)
            rows = geth_results(result.stdout, result.stderr)
            matched = {row['name']: row['stateRoot'] for row in rows
                       if row.get('pass') is True and row.get('fork') == 'Prague'}
            members.append({'member': member, 'member_sha256': expected_sha, 'expected_count': expected_count,
                            'status': result.returncode, 'rows': rows, 'expected_roots': expected,
                            'matched': result.returncode == 0 and len(rows) == expected_count and matched == expected})
    return {'scope': 'Independent Geth full Ethereum envelope state-root replay on selected Prague fixtures',
            'fixture_sha256': ARCHIVE, 'geth_evm_sha256': executable_sha256, 'members': members,
            'matched_cases': sum(sum(row.get('pass') is True and row.get('fork') == 'Prague' and
                                     row['stateRoot'] == member['expected_roots'].get(row['name'])
                                     for row in member['rows']) for member in members),
            'all_matched': all(member['matched'] for member in members)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('geth_evm', type=Path)
    parser.add_argument('--expected-evm-sha256', required=True)
    args = parser.parse_args()
    report = campaign(args.fixture, args.geth_evm, args.expected_evm_sha256)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report['all_matched'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
