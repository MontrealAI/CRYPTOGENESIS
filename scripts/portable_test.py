"""Deterministic data-only export of a single archived, previously pinned TEST history."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile, ZipInfo

ARCHIVE = 'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip'
PROOF = 'SOVEREIGN-TEST-h7-v1.zip'
CHECKPOINT = 'SOVEREIGN-TEST-h1.json'
VERIFIER = 'SOVEREIGN-Verify-h7-v1.html'
FIRST = '89ef04df7478db6be467184225c595a666880a8887a625aa695e1a0cd3630066'
SOURCE = '78ed3156dccd6386db92c3797131355d38e241d548aa7cbc1fb49fa9bbc5f151'


def digest(data):
    return sha256(data).hexdigest()


def export(raw):
    if digest(raw) != SOURCE:
        raise ValueError('continuity digest mismatch for ' + ARCHIVE)
    names = ['pins.json', 'profile.json', 'history.jsonl', 'head.json',
             'before.json', 'change.json', 'after.json',
             *(f'{i}.json' for i in range(2, 8)), *(f'seal-{i}.json' for i in range(1, 8))]
    with ZipFile(BytesIO(raw)) as archive:
        payload = {name: archive.read(name) for name in names}
        first = archive.read('1.json').removesuffix(b'\n')
    pins = json.loads(payload['pins.json'])
    if pins['first'] != FIRST or digest(first) != FIRST:
        raise ValueError('wrong starting checkpoint')
    manifest = dict(schema='sovereign.test.receipt.v1', verifier=VERIFIER, source_sha256=SOURCE,
                    chain=pins['chain'], checkpoint_sha256=FIRST, terminal_sha256=pins['head'],
                    tx=pins['before'], height=4, sha256={k: digest(v) for k, v in payload.items()})
    payload['manifest.json'] = json.dumps(manifest, separators=(',', ':'), sort_keys=True).encode()
    stream = BytesIO()
    with ZipFile(stream, 'w') as out:
        for name in sorted(payload):
            item = ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            out.writestr(item, payload[name])
    return {PROOF: stream.getvalue(), CHECKPOINT: first}


if __name__ == '__main__':
    from pathlib import Path
    from sys import argv
    source = Path(__file__).resolve().parents[1] / 'docs/continuity'
    folder = Path(argv[1])
    folder.mkdir(mode=0o700)
    for name, content in export((source/ARCHIVE).read_bytes()).items():
        (folder/name).write_bytes(content)
        print(digest(content), name)
