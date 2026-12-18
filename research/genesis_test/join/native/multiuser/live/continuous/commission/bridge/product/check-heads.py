"""Disposable public h13 TEST fixture. No installed archive or signer."""
import json
import lzma
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

BRIDGE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(BRIDGE), str(BRIDGE.parent/'single_host'),
                str(BRIDGE.parents[1]), str(BRIDGE.parents[0])]
from proofs import Archive, PARTS, raw
sys.path.insert(0, str(BRIDGE/'product'))
from native_archive import NativeArchive


def run(root):
    fixture = BRIDGE.parent/'sustain/evidence'
    data = (fixture/'height13.json.xz').read_bytes()
    assert sha256(data).hexdigest() == 'af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7'
    docs = json.loads(lzma.decompress(data))
    rows = json.loads((fixture/'height13.json').read_bytes())['blocks']
    def fetch(k):
        return json.loads(docs[k])
    m = fetch(rows[-1]['root'])
    profile = fetch(m['profile'])
    cp = fetch(m['checkpoints'][0])
    pins = dict(chain=profile['chain'], pin=profile['pin'], height=1, cid=rows[0]['root'],
                tip=cp['statement']['block_id'], head=sha256(raw(cp)).hexdigest())
    def copy(name, floor=None):
        return Archive(root/name, profile, pins, floor, budget=64 << 20)
    source, receiver = copy('source'), copy('observer')
    index = NativeArchive(source, pins['cid'], serve=True)
    mirror = copy('mirror')
    mirror_index = NativeArchive(mirror, pins['cid'], serve=True)
    observer = NativeArchive(receiver, pins['cid'], follow=True)
    try:
        observer.read('h:1')
    except ValueError as exc:
        assert str(exc) == 'No sharing'
    else:
        raise AssertionError('Observer shared by default')
    print(json.dumps(pins['cid']), flush=True)
    for line in sys.stdin:
        op, arg = json.loads(line)
        if op == 'append':
            for h in range(source.chain.height, arg):
                source.append(raw({p: fetch(m[p][h]) for p in PARTS}))
            result = index.floor()
        elif op == 'replace':
            for h in range(1, source.chain.height + 1):
                blocks = source.objects(h)
                mirror.receive(next(iter(blocks)), blocks.__getitem__)
            assert mirror_index.floor() == index.floor()
            source.close()
            source.path.unlink()
            source, index = mirror, mirror_index
            result = index.floor()
        elif op == 'read':
            result = index.read(arg)
        elif op == 'receive':
            link, objects = arg
            before = receiver.floor()
            try:
                result = observer.receive(link, objects)
            except (ValueError, KeyError, TypeError) as exc:
                assert observer.floor() == before
                if isinstance(exc, ValueError):
                    assert str(exc) == 'Receipt mismatch'
                result = {'rejected': type(exc).__name__}
        elif op == 'restart':
            floor = receiver.floor()
            receiver.close()
            receiver = copy('observer', floor)
            observer = NativeArchive(receiver, pins['cid'], follow=True)
            result = observer.floor()
        elif op == 'finish':
            assert source.floor() == receiver.floor() and receiver.chain.height == 13
            source.close()
            source.path.unlink()
            floor = receiver.floor()
            receiver.close()
            receiver = copy('observer', floor)
            for h, row in enumerate(rows, 1):
                assert receiver.lookup(row['txid'])[0] == h
            receiver.close()
            print('true', flush=True)
            return
        else:
            raise ValueError('Unknown test step')
        print(json.dumps(result), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Requires assertions')
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))
