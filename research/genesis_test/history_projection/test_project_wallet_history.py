"""Offline integration with public, previously signed TEST evidence only."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_wallet_history import (
    StandardCrypto, StandardNativeLedger, cid, codec, feed_bytes, history, load,
    project, publish, require, sha, submission, verify_certified
)


def expect_refusal(label, fn):
    try:
        fn()
    except ValueError:
        print('REFUSED', label)
        return
    raise AssertionError(label)


def pinned(path, expected, limit):
    with path.open('rb') as f:
        b = f.read(limit + 1)
    require(len(b) <= limit and sha(b) == expected, 'unrecognized public artifact')
    return b


def check_wallet(root, artifact, field):
    # Run 50513887557, artifact 17321400660. No keys or signing operations.
    data = pinned(artifact, 'a625fba8c9c19604f0e260a467f66cfc73f9161c0969f0e0753f721801d3158a', 1070914)
    with ZipFile(BytesIO(data)) as z:
        manifest = z.read('SHA256SUMS')
        require(sha(manifest) == '0467edeb080d5229d008fa65071c9cfdeab0d0cf1baa26f32c48580792d7f70a',
                'incorrect evidence manifest')
        rows = [line.split() for line in manifest.decode().splitlines()]
        require(len(rows) == 10, 'unexpected archive count')
        for digest, name in rows:
            raw = z.read(name)
            require(Path(name).name == name and sha(raw) == digest, 'damaged evidence')
            (root/name).write_bytes(raw)
    profile_pin, first, head = (root/'pins.txt').read_text().split()
    receipt = 'a47ecb4490f70d9d5efde40d0da4eb2ec098ed5146a6e167542007b1568031fa'
    require(sha((root/'receipt.json').read_bytes()) == receipt, 'historical receipt mismatch')
    options = dict(profile_pin=profile_pin, first=first, head=head, receipt=receipt, mode='legacy',
                   transaction='79227fd66e36292637181056c2613ac3fac3b26d77f1907ee791146a6c84c87d')
    blob, report, feed, blocks = project(root, **options)
    require(sha(blob) == '23da3b0715455ed38268c0e4c659bb320d5ec6aee3590a18d2cefb95c18f150a',
            'unexpected portable history')
    require(sha(feed) == '4232ad9cb09a7bce39cce4348db145f52cfc5f5cd9629c55a32167b6c18da92e'
            and 'sealParts' not in json.loads(feed), 'ordinary feed changed')
    require(len(blocks) == 14 and all(cid(b) == k for k, b in blocks.items()), 'content links')
    print('PASS #197 manifest, 10 files, 14 CIDs, h3 historical receipt, legacy feed and portable bytes')
    expect_refusal('wrong capacity', lambda: project(root, **dict(options, mode='v2')))
    expect_refusal('wrong first', lambda: project(root, **dict(options, first='f'*64)))
    expect_refusal('wrong head', lambda: project(root, **dict(options, head='f'*64)))
    expect_refusal('wrong receipt', lambda: project(root, **dict(options, receipt='f'*64)))

    # Invoke the byte-pinned operator's readback path in historical time with
    # node=None. No seat is opened, no witness is created and no vote is cast.
    source = pinned(field, '7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19', 3097)
    profile = load(root/'profile.json')
    compact = dict(chain=profile['chain_id'], genesis=profile['genesis'],
                   policy=profile['witness_policy'], pin=profile['witness_pin'])
    c = StandardCrypto()
    clock = SimpleNamespace()
    scope = dict(history=history, c=c, time=clock, verify_certified=verify_certified,
                 submission=submission, transaction_id=submission.transaction_id,
                 digest=lambda obj: sha(codec.canonical(obj)))
    exec(compile(source, str(field), 'exec'), scope)
    actor = scope['Operator']()
    actor.profile, actor.node, actor.last = compact, None, None
    actor.chain = StandardNativeLedger(compact['genesis'], c)
    (root/'profile.json').write_bytes(codec.canonical(compact))
    for h in range(1, 4):
        cp = load(root/f'{h}.json')
        clock.time = lambda: cp['statement']['issued_at']
        fragments = [dict(schema=history.FRAGMENT, witness=name, statement=cp['statement'],
                          signatures=signatures) for name, signatures in cp['approvals'].items()]
        result = actor.accept(load(root/f'seal-{h}.json'), fragments)
        require(result['checkpoint'] == cp, 'operator changed original')
        (root/f'accept-{h}.json').write_bytes(codec.canonical(result))
    options.update(profile_pin=sha(codec.canonical(compact)), through=3, head=result['head'])
    require(project(root, **options) == (blob, report, feed, blocks), 'operator projection differs')
    print('PASS #284 Operator.accept at original issuance, same objects, feed and receipt')
    opts = dict(options, through=1, head=first, transaction=None, receipt=None)
    first_blob, first_report, first_feed, first_blocks = project(root, **opts)
    require(first_blob is None and first_report['pins'] == report['pins']
            and first_blocks.items() <= blocks.items(), 'unstable first anchor')
    print('PASS first checkpoint feed, no requested transfer, stable CIDs')
    result = load(root/'accept-1.json', codec.MAX_BYTES)
    result['ids'][0] = '0'*64
    (root/'accept-1.json').write_bytes(codec.canonical(result))
    expect_refusal('changed operator result', lambda: project(root, **opts))


def check_segments(bundle):
    raw = pinned(bundle, 'baaf3aa58e84abd9d4702a0437ec59cd718170314ada5462e01d004e912c5029', 22334401)
    hints, objects = [], {}
    with ZipFile(BytesIO(raw)) as z:
        names = sorted(k for k in z.namelist() if k.startswith('integration-candidate/seals/') and k.endswith('.json'))
        require(len(names) == 5, 'expected five original seals')
        for name in names:
            b = z.read(name)
            original, hint = publish(b, objects.__setitem__)
            require(original == cid(b) and hint is not None, 'missing large-seal hint')
            m = json.loads(objects[hint])
            require(m['original'] == original and m['size'] == len(b)
                    and m['schema'] == 'test-seal-parts-1', 'wrong manifest')
            require(b == b''.join(objects[k] for k in m['parts']), 'changed reassembly')
            hints.append([original, hint])
    require(all(k == cid(v) and len(v) <= 1 << 20 for k, v in objects.items()), 'damaged block')
    require(json.loads(feed_bytes({}, hints))['sealParts'] == hints, 'sidecar format')
    expect_refusal('oversized feed', lambda: feed_bytes({}, hints * 30))
    print('PASS #130 transport only, five large original seals split, reassembled and CID checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path)
    parser.add_argument('field', type=Path)
    parser.add_argument('--segments', type=Path)
    args = parser.parse_args()
    if args.segments:
        check_segments(args.segments)
    with TemporaryDirectory() as tmp:
        check_wallet(Path(tmp), args.artifact, args.field)
