"""Private #283 regression only. No extraction, signing, staging or release approval.
Compare #284 and #288 inputs without relaxing the attested stage_community gate.
Contrôle hors ligne uniquement. Aucune autorisation de publier ou de démarrer.
"""
import json
import hashlib
import io
import tarfile
from pathlib import Path
import sys
import stage_community as prior

CANDIDATE = 'a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33'
MANIFEST = '37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626'
TREE = '3c4f602f0d05b4ae75d56196a4e3a7873a4366cb'


def read(path, size, subject, manifest):
    with Path(path).open('rb') as stream:
        data = stream.read(size + 1)
    prior.check(len(data) == size and hashlib.sha256(data).hexdigest() == subject, 'subject')
    records = {}
    prefix = 'SOVEREIGN-Validator-TEST/'
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for member in archive:
            name = member.name.removeprefix(prefix)
            prior.check(member.isfile() and member.name.startswith(prefix) and name not in records, 'layout')
            records[name] = archive.extractfile(member).read()
    raw = records.pop('MANIFEST.json')
    prior.check(prior.digest(raw) == manifest, 'manifest')
    m = json.loads(raw)
    prior.check(len(records) == 1448 and m['files'] == {k: prior.digest(v) for k,v in records.items()}, 'files')
    return m


def compare(old, new):
    a = read(old, 30989446, prior.ARCHIVE, prior.MANIFEST)
    b = read(new, 30989964, CANDIDATE, MANIFEST)
    prior.check(b['builder'] == TREE, 'recipe tree')
    a['builder'] = TREE
    for field in ('files', 'recipe'):
        prior.check(a[field]['START.md'] != b[field]['START.md'], 'unchanged policy')
        a[field]['START.md'] = b['files']['START.md']
    prior.check(a == b, 'unexpected payload or recipe change')
    print(json.dumps(dict(browser_unchanged=True, worker=b['verifier'], authorized=False,
                          candidate=CANDIDATE, runtime=b['runtime']), sort_keys=True))


if __name__ == '__main__':
    compare(*sys.argv[1:])
