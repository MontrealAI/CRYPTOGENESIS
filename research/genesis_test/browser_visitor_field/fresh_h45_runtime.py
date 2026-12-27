"""Copy a root-authenticated configuration to the service's private tmpfs.
Only the disposable per-service RuntimeDirectory is writable by the worker.
"""
from contextlib import contextmanager
from pathlib import Path
import os,stat


def need(condition):
    if not condition:raise ValueError('unsafe wallet runtime')


@contextmanager
def private_copy(directory,raw):
    st=directory.lstat()
    need(os.geteuid()!=0 and directory.resolve(strict=True)==directory
         and stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid()
         and stat.S_IMODE(st.st_mode)==0o700 and type(raw) is bytes and 0<len(raw)<=16384)
    target=directory/'runtime.json'
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400)
    try:
        with os.fdopen(fd,'wb') as f:
            need(f.write(raw)==len(raw))
            f.flush()
            os.fsync(f.fileno())
        need(target.read_bytes()==raw and stat.S_IMODE(target.lstat().st_mode)==0o400)
        yield target
    finally:
        target.unlink(missing_ok=True)


def wallet_config(root,run):
    source=root/'runtime.json'
    st=source.lstat()
    need(st.st_uid==0 and st.st_gid==os.getegid() and stat.S_ISREG(st.st_mode)
         and st.st_nlink==1 and stat.S_IMODE(st.st_mode)==0o440
         and source.resolve(strict=True)==source and 0<st.st_size<=16384)
    directory=Path('/run')/('omega-h45-private-'+run)
    need(os.environ.get('RUNTIME_DIRECTORY')==str(directory))
    return private_copy(directory,source.read_bytes())
