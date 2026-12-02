"""Rebuild the packaged Prague projection and optionally replay original Ethereum state roots."""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
from subprocess import run
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ARCHIVE = '58afb92a0075a2cb7c4dec1281f7cb88b21b02afbedad096b580f3f8cc14c54c'
MEMBER = 'fixtures/state_tests/prague/eip2537_bls_12_381_precompiles/bls12_g1add/call_types.json'
MEMBER_HASH = 'aa77c6a0bdcf43293a588f3d1611b308dd2240cbcd3755a50edf44c94c7cb9a2'


def fixture_bytes(tarball):
    with tarball.open('rb') as source:
        if file_digest(source, 'sha256').hexdigest() != ARCHIVE:
            raise ValueError('fixture release archive SHA-256 differs')
    with tarfile.open(tarball, 'r:gz') as archive:
        item = archive.getmember(MEMBER)
        if not item.isfile() or item.size > 1_000_000:
            raise ValueError('unexpected official state-test member')
        data = archive.extractfile(item).read()
    if sha256(data).hexdigest() != MEMBER_HASH:
        raise ValueError('published fixture member digest differs')
    return data


def project(data):
    cases = []
    for name, fixture in sorted(json.loads(data).items()):
        post, = fixture['post']['Prague']
        address = fixture['transaction']['to']
        world = fixture['pre'][address]
        cases.append({'name': name, 'address': address.removeprefix('0x'), 'code': world['code'].removeprefix('0x'),
                      'data': fixture['transaction']['data'][post['indexes']['data']].removeprefix('0x'),
                      'expected_storage': {f'{int(k,16):064x}': f'{int(v,16):064x}'
                                           for k,v in post['state'][address]['storage'].items()},
                      'fixture_hash': fixture['_info']['hash'], 'original_post_root': post['hash'],
                      'original_logs_hash': post['logs']})
    return {'repository': 'ethereum/execution-spec-tests', 'release': 'v4.5.0', 'source_tarball': 'fixtures_develop.tar.gz',
            'sha256': ARCHIVE, 'member': MEMBER, 'member_sha256': MEMBER_HASH, 'cases': cases}


def verify(tarball, executable=None):
    data = fixture_bytes(tarball)
    derived = project(data)
    if derived != json.loads((HERE / 'published-cases.json').read_bytes()):
        raise ValueError('packaged projection differs from published source')
    report = {'projection_checked': len(derived['cases']), 'archive_sha256': ARCHIVE, 'member_sha256': MEMBER_HASH}
    if executable is not None:
        with TemporaryDirectory() as directory:
            fixture = Path(directory) / 'original.json'
            fixture.write_bytes(data)
            trial = run([str(executable.resolve()), 'statetest', str(fixture)], capture_output=True, check=True)
        expected = {c['name']: c['original_post_root'] for c in derived['cases']}
        observed = json.loads(trial.stdout)
        roots = {row['name']: row['stateRoot'] for row in observed if row['pass'] is True and row['fork'] == 'Prague'}
        if roots != expected or len(observed) != len(expected):
            raise ValueError('original Ethereum state-test roots differed')
        report['verified_full_ethereum_envelope_roots'] = roots
    return report


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('tarball', type=Path)
    parser.add_argument('--state-test', type=Path, help='independent ethereum-spec-evm executable')
    args = parser.parse_args()
    print(json.dumps(verify(args.tarball, args.state_test), indent=2, sort_keys=True))
