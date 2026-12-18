"""Private TEST worker. Only canonical public rows enter the native verifier."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

bridge = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(bridge), str(bridge/'product'), str(bridge.parent/'single_host'),
                str(bridge.parents[1]), str(bridge.parent)]
from proofs import Archive, raw
from native_archive import NativeArchive


def require(value):
    if not value:
        raise ValueError('Archive admission refused')


def run():
    root = Path.cwd()
    cfg = json.loads(sys.stdin.buffer.readline(65536))
    src = cfg['role'] == 'source'
    binding = (root/'binding.json').read_bytes()
    require(hashlib.sha256(binding).hexdigest() == cfg['binding'])
    spec = json.loads(binding)
    require(set(spec) == {'profile','pins','target'})
    deadline = time.monotonic() + cfg['end']/1000 - time.time()

    def active():
        require(time.monotonic() < deadline and cfg['start'] <= time.time()*1000 < cfg['end']
                and not (root/'STOP').exists() and os.getppid() == cfg['parent'])

    path = root/'verified.sqlite'
    floor = cfg['floor']
    require(path.exists() or floor is None)
    active()
    db = Archive(path, spec['profile'], spec['pins'], floor, budget=512 << 20, reserve=1 << 30)
    try:
        archive = NativeArchive(db, spec['pins']['cid'], serve=src, follow=not src)
        target = spec['target']
        require(target['chain'] == spec['pins']['chain'] and 1 <= target['height'] <= 4096)
        if src:
            for i in range(db.chain.height+1, target['height']+1):
                active()
                row = root/'rows'/str(i)
                require(row.is_file() and not row.is_symlink() and row.stat().st_size <= 8 << 20)
                db.append(row.read_bytes())
            require(archive.floor() == target)

        def report():
            active()
            current = archive.floor()
            require(not current or current['height'] <= target['height'])
            if current and current['height'] == target['height']:
                require(current == target)
            return current

        def emit(obj):
            print(json.dumps(obj, separators=(',', ':')), flush=True)

        emit([spec['pins']['cid'], report(), target])
        while True:
            data = sys.stdin.buffer.readline(6 << 20)
            if not data:
                return
            require(data.endswith(b'\n'))
            op, arg = json.loads(data)
            active()
            if op == 'read' and src:
                emit(archive.read(arg))
            elif op == 'receive' and not src:
                require(db.chain.height < target['height'])
                archive.receive(*arg)
                emit(report())
            else:
                raise ValueError('Wrong role')
    finally:
        db.close()


if __name__ == '__main__':
    os.umask(0o077)
    run()
