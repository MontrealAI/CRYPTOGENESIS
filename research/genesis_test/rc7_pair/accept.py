"""Acceptance on a clean Linux host. Only open an independently verified archive."""
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def check(ok, label):
    if not ok:
        raise ValueError(label)


def exercise(zipfile, expected, work):
    check(sha256(zipfile.read_bytes()).hexdigest() == expected, 'outer ZIP')
    with ZipFile(zipfile) as z:
        check(len(z.namelist()) == len(set(z.namelist())) == 11, 'unique inventory')
        z.extractall(work)
    kit = work/'SOVEREIGN-TEST-RC7-Pair'
    dest = work/'new install'

    def attempt(target, reason):
        out = subprocess.run([sys.executable, '-IB', str(kit/'install.py'), str(target)],
                             cwd=work, text=True, capture_output=True)
        if reason:
            check(out.returncode and 'HOLD · '+reason in out.stderr, 'expected refusal '+reason)
        else:
            if out.returncode:
                sys.exit(out.stderr)
            print(out.stdout)
    attempt(kit/'nested','new absolute')
    mock = work/'checkout'
    (mock/'cryptogenesis').mkdir(parents=True)
    (mock/'cryptogenesis/wallet_app.py').touch()
    attempt(mock/'install','use a destination')
    entry = kit/'relay.html'
    body = entry.read_bytes()
    entry.write_bytes(body[:-1])
    attempt(dest, 'relay.html')
    entry.write_bytes(body)
    source = kit/'SOURCE'
    old = source.read_bytes()
    source.write_bytes(b'0'*40+b'\n')
    attempt(dest, 'SOURCE')
    source.write_bytes(old)
    extra = kit/'unlisted'
    extra.touch()
    attempt(dest, 'inventory')
    extra.unlink()
    check(not any(os.path.lexists(p) for p in (dest, mock/'install', kit/'nested')), 'partial install')
    attempt(dest, '')
    record = (dest/'installation.json').read_bytes()
    data = json.loads(record)
    check(data['archived_height']==6 and data['live'] is False and data['authority']=='NONE'
          and data['wallet']['held']==5 and data['wallet']['cold_restart']
          and data['software']==old.decode().strip() and not (dest/'INCOMPLETE').exists(), 'result')
    attempt(dest, 'new absolute')
    check(record == (dest/'installation.json').read_bytes(), 'existing install changed')
    print('PASS · 6 refusals, new install, historical replay, cold wallet restart, launcher')


if __name__ == '__main__':
    check(sys.flags.isolated and not sys.flags.optimize and len(sys.argv)==3 and os.geteuid()!=0,
          'use python3 -IB accept.py ABSOLUTE_ZIP SHA256 as a regular user')
    os.umask(0o077)
    with TemporaryDirectory() as work:
        exercise(Path(sys.argv[1]).resolve(strict=True), sys.argv[2], Path(work).resolve(strict=True))
