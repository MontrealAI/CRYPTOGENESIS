"""Rebuild a read-only, portable TEST viewer from pinned public evidence, offline."""
from pathlib import Path
import hashlib
import json
import lzma
import tarfile
import sys

from portable import STANDING, PILOT, canonical, cid, require, verify

EVIDENCE = Path(__file__).resolve().parent / 'evidence'


def preflight(height):
    """Recover an exact receipt prefix from the published, separate trial."""
    require(1 <= height <= 12, 'preflight height')
    with tarfile.open(EVIDENCE.parent.parent / 'evidence' / 'pilot.tar.xz', 'r:xz') as archive:
        history = json.load(archive.extractfile('trial.json'))['history']
        events = json.load(archive.extractfile('entries.json'))
    require(len(events) == 12, 'preflight length')
    blocks = {}

    def store(value):
        raw = canonical(value)
        key = cid(raw)
        blocks[key] = raw.decode()
        return key

    names = ('seals', 'receipts', 'checkpoints')
    profile = {k: v for k, v in history.items() if k not in names}
    manifest = dict(schema='join-native-history-1', profile=store(profile))
    for name in names:
        manifest[name] = [store(value) for value in history[name][:height]]
    root = store(manifest)
    event = events[height - 1]
    require(event['cid'] == root, 'archive root does not match published receipt')
    return dict(format='sovereign-test-proof-1', session=(EVIDENCE / 'preflight-session.json').read_text(),
                room=PILOT, root=root, blocks=blocks, tx=event['ids'][0])


def standing():
    return json.loads(lzma.decompress((EVIDENCE / 'standing-proof.json.xz').read_bytes()))


def rebuild(assets, dest):
    # Never copy the operator directory, a server binding, or even a wallet UI.
    hashes = json.loads((EVIDENCE / 'reader-v4.json').read_bytes())
    dest.mkdir(mode=0o700)
    for key, expected in hashes.items():
        if not key.startswith('client/'):
            continue
        name = key.removeprefix('client/')
        if name in ('wallet.html', 'phone.js', 'phone.css'):
            continue
        data = (assets / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == expected, 'client mismatch '+name)
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for name in ('ipfs', 'session', 'feed'):
        (dest / name).mkdir()
    result = {}
    for proof in (standing(), preflight(12)):
        result[proof['room']] = row = verify(proof)
        room = proof['room']
        (dest / 'session' / room).write_bytes(proof['session'].encode())
        parts = proof['blocks']
        for key, value in parts.items():
            require(cid(value.encode()) == key, 'wrong object')
            (dest / 'ipfs' / key).write_bytes(value.encode())
        # Every old receipt uses the CID of its own historical manifest.
        manifest = json.loads(parts[proof['root']])
        entries = []
        from cryptogenesis.submission import transaction_id
        for height in range(1, row['through'] + 1):
            prefix = {k: v[:height] if isinstance(v, list) else v for k, v in manifest.items()}
            raw = canonical(prefix)
            root = cid(raw)
            (dest / 'ipfs' / root).write_bytes(raw)
            txs = json.loads(parts[prefix['seals'][-1]])['native_block']['body']['transactions']
            entries.append(dict(chain=row['chain'], height=height, cid=root,
                                ids=[transaction_id(tx) for tx in txs]))
        feed = dict(entries=entries, beat=0, online=0, closed=True, until=0, pending=None)
        (dest / 'feed' / room).write_bytes(canonical(feed))
    (dest / 'current').write_bytes(canonical(dict(room=STANDING)))
    return result


if __name__ == '__main__':
    print(json.dumps(rebuild(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
