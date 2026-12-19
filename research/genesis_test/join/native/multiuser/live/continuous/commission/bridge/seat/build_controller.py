"""Assemble a disposable TEST runtime from a pinned, offline private distribution."""
from pathlib import Path
import os, sys, shutil, hashlib, subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'sustain'))
from pulse import candidate

BASE='b34d0b34519c9146f79fd4e625e370b79b9e71d7db9e0e118196a0b07f9503d4'
SERVICE='repo/research/genesis_test/join/native/multiuser/live/restart/service.py'
INDEX='CONTENTS.sha256'

def verify(folder,expected):
    buf=(folder/INDEX).read_bytes()
    if hashlib.sha256(buf).hexdigest()!=expected:
        raise ValueError('Incorrect runtime inventory')
    subprocess.run(['sha256sum','-c','--quiet',INDEX],cwd=folder,check=True)
    return buf

def build(src,dest):
    src=src.resolve()
    if dest.exists() or dest.resolve().is_relative_to(src) or os.geteuid()==0:
        raise ValueError('Use a fresh unprivileged lab directory')
    buf=verify(src,BASE)
    service=(src/SERVICE).read_bytes()
    successor=candidate(service)
    old=hashlib.sha256(service).hexdigest().encode()+b'  '+SERVICE.encode()
    new=hashlib.sha256(successor).hexdigest().encode()+b'  '+SERVICE.encode()
    if buf.count(old)!=1:
        raise ValueError('Service binding')
    dest.mkdir(mode=0o700)
    for row in buf.decode().splitlines():
        _,name=row.split('  ',1)
        if name==SERVICE:
            continue
        f=src/name
        if not f.is_file() or f.is_symlink() or not f.resolve().is_relative_to(src):
            raise ValueError('Unexpected input')
        path=dest/name
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(f,path)
    (dest/SERVICE).parent.mkdir(parents=True,exist_ok=True)
    (dest/SERVICE).write_bytes(successor)
    inventory=buf.replace(old,new)
    (dest/INDEX).write_bytes(inventory)
    sha=hashlib.sha256(inventory).hexdigest()
    verify(dest,sha)
    print('Controller',new.decode(),'Inventory',sha)

if __name__=='__main__':
    os.umask(0o077)
    build(*map(Path,sys.argv[1:]))
