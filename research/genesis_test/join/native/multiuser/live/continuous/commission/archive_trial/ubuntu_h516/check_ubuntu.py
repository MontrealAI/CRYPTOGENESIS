"""Verify pinned review inputs and rejection paths. Does not sign, install or run the package."""
import base64
import hashlib
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import node_ubuntu as u


def reject(call, *args):
    try:
        call(*args)
    except (OSError, ValueError):
        return
    raise AssertionError('Expected rejection')


def test():
    require = u.require
    os.umask(0o077)
    parent = HERE if (HERE/'release.py').exists() else HERE.parent
    require(u.digest(parent/'release.py') == u.CODE, 'Wrong checker')
    r = u.module(parent/'release.py')
    require(r.statement()==(parent/'mirror2.json').read_bytes(), 'Statement mismatch')
    key = base64.urlsafe_b64encode(bytes(32))[:-1].decode()
    fingerprint = hashlib.sha256(bytes(32)).hexdigest()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in (*u.TOOLS,'ubuntu.json'):
            source = parent if name in ('release.py','mirror2.json') else HERE
            shutil.copyfile(source/name,work/name)
        require(u.manifest(work,r)==(work/'ubuntu.json').read_bytes(), 'Inventory mismatch')
        old = u.HERE
        try:
            u.HERE = work
            reject(u.public_key,key,'0'*64)
            reject(u.public_key,key+'=',fingerprint)
            reject(u.authenticate,key,fingerprint,'open')
            (work/'ubuntu.json.sig').write_bytes(bytes(63))
            reject(u.authenticate,key,fingerprint,'open')
            (work/'ubuntu.json.sig').write_bytes(bytes(64))
            reject(u.authenticate,key,fingerprint,'install')
            (work/'offline.mjs').write_bytes(b'wrong')
            require(u.manifest(work,r)!=(work/'ubuntu.json').read_bytes(), 'Edit went unnoticed')
            (work/'release.py').write_bytes(b'wrong')
            reject(u.authenticate,key,fingerprint,'install')
            (work/'alias').symlink_to(work/'offline.mjs')
            reject(u.digest,work/'alias')
            reject(u.unpack,r,b'wrong',work/'untouched')
            require(not (work/'untouched').exists(), 'Destination touched')
        finally:
            u.HERE = old
    print('Inventory, statement and negative controls PASS. No release signature asserted.')


if __name__=='__main__':
    test()
