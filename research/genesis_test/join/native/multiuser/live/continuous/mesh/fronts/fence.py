"""Opt-in TEST launcher. Lock the single local inbox for the life of the pinned edge."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import sys

FRONTS='7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1'
LOCK_SOURCE='ede0369cda0435f900550790dbe8dea1feafd3e4c2d1188f61f5b6dd20a21410'
GATEWAY='1808b2946e6a40ae2b9c3afb024fc82faa47efe4ec2c639d4a7b4e80cd144ec8'
INGRESS='5b35c4cfffef85e42e68692c6c667d896d36e8502768b716fc9dcc17c6ef372c'


def check(path, pin):
    data=path.read_bytes()
    if path.is_symlink() or sha256(data).hexdigest()!=pin:
        raise ValueError('Unauthenticated input')
    return data


def launch(kit, app, spool, settings, room):
    if any(not p.is_absolute() or p!=p.resolve(strict=True) for p in (kit,app,spool,settings)):
        raise ValueError('Require canonical installation paths')
    if any((spool/name).is_symlink() or not (spool/name).is_dir() for name in ('in','out')):
        raise ValueError('Direct native mailbox required')
    if not re.fullmatch('[0-9a-f]{64}',room) or (spool/'room').read_text().strip()!=room:
        raise ValueError('Different room')
    source=Path(__file__).resolve().parents[2]/'commission'/'admission.py'
    check(source,LOCK_SOURCE)
    live=kit/'repo/research/genesis_test/join/native/multiuser/live/continuous'
    check(live/'gateway.py',GATEWAY)
    check(live/'ingress.py',INGRESS)
    build=json.loads(check(app/'FRONTS.json',FRONTS))['files']
    if any(f.is_symlink() for f in app.rglob('*')) or {
        str(f.relative_to(app)) for f in app.rglob('*') if f.is_file()
    }!=set(build)|{'FRONTS.json'}:
        raise ValueError('Different installation')
    for name,pin in build.items():
        check(app/name,pin)
    sys.path[:0]=[str(app),str(kit/'lib')]
    exclusive=runpy.run_path(str(source))['exclusive']
    try:
        fd=exclusive(spool)
    except BlockingIOError:
        raise SystemExit('Inbox already owned') from None
    try:
        feed=json.loads((spool/'out/feed').read_bytes())
        if (os.listdir(fd) or os.path.lexists(spool/'out/response') or
                feed['pending'] is not None):
            raise SystemExit('Reconcile original mailbox before restart')
        # The unmodified edge checks descriptor(pins, ORIGIN) against this same room.
        sys.argv=[str(app/'edge.py'),str(kit),str(spool),str(settings)]
        runpy.run_path(sys.argv[0],run_name='__main__')
    finally:
        os.close(fd)


if __name__=='__main__':
    if not sys.flags.isolated or not sys.dont_write_bytecode or len(sys.argv)!=6:
        raise SystemExit('Use python3 -I -B fence.py KIT FRONTS SPOOL SETTINGS ROOM')
    launch(*map(Path,sys.argv[1:5]),sys.argv[5])
