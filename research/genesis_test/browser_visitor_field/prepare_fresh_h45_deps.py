"""Offline source packaging only. Never opens custody, proof or wallet files.

Use a local checkout of CRYPTOGENESIS 60e3660116816a9395c1cc841ce34198d94f8792
and the authenticated validator TEST distribution's adapters/trial_grants.py.
The output must be a new directory inside a private operator location.
"""
from hashlib import sha256
import os
from pathlib import Path
from owner.owner_session import DEPS


def prepare(service,trial,out):
    files={}
    for name,pin in DEPS.items():
        source=trial if name=="trial_grants.py" else service/name
        if source.is_symlink() or not source.is_file() or source.stat().st_size>131072:
            raise ValueError("unexpected sponsor source")
        raw=source.read_bytes()
        if sha256(raw).hexdigest()!=pin:
            raise ValueError("sponsor source mismatch: "+name)
        files[name]=raw
    if out.parent.resolve(strict=True)!=out.parent or out.parent.stat().st_uid!=os.geteuid() or out.parent.stat().st_mode&0o077:
        raise ValueError("private output parent required")
    out.mkdir(mode=0o700)
    for name,raw in files.items():
        with (out/name).open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    return len(files)


if __name__=="__main__":
    import sys
    print("Verified source files",prepare(*map(Path,sys.argv[1:])))
