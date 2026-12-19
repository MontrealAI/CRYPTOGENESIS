"""Assemble only the u1 reader, local proof inputs and the desktop interface."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'native'))
import replay


def assemble(kit, dest):
    dest.mkdir(mode=0o700)
    engine = dest/'engine'
    engine.mkdir()
    replay.unpack(kit, engine)
    (engine/'check.mjs').unlink()
    history = HERE.parents[1]/'genesis_test/join/native/multiuser/live/continuous/commission/integrated/evidence/history.json.xz'
    replay.prepare(history, dest)
    shutil.copyfile(HERE/'worker.mjs', engine/'worker.mjs')
    shutil.copyfile(HERE/'launch.py', dest/'launch.py')
    (dest/'ui').mkdir()
    for name in ('index.html', 'app.js', 'style.css'):
        shutil.copyfile(HERE/'ui'/name, dest/'ui'/name)
    print('Assembled signer-free historical TEST mirror · 46 local objects')


if __name__ == '__main__':
    assemble(*map(Path,sys.argv[1:]))
