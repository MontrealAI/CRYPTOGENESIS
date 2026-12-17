"""Debian TEST entry point for the pinned operator. Keep this lock across exec."""
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import socket
import stat
import sys


def need(ok):
    if not ok:
        raise ValueError('Private runtime required')


def reserve(directory, store):
    need(directory.is_absolute() and directory.resolve(strict=True) == directory and
         not directory.is_relative_to(store.resolve(strict=True)))
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        st = os.fstat(fd)
        need(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o700)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        name = 'proof.sock'
        try:
            old = os.stat(name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return fd
        need(stat.S_ISSOCK(old.st_mode) and old.st_uid == os.geteuid() and old.st_nlink == 1)
        # A legacy process might not hold the lock. Only a refused connection
        # justifies cleanup. Timeouts and all other failures leave the path alone.
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as probe:
            probe.settimeout(1)
            try:
                probe.connect(str(directory/name))
            except ConnectionRefusedError:
                current = os.stat(name, dir_fd=fd, follow_symlinks=False)
                need(os.path.samestat(old,current) and current.st_ctime_ns == old.st_ctime_ns
                     and os.path.samestat(st,directory.lstat()))
                os.unlink(name,dir_fd=fd)
            else:
                raise FileExistsError('Proof socket in use')
        return fd
    except BaseException:
        os.close(fd)
        raise


def run(args):
    os.umask(0o077)
    need(args and (args[0],len(args)) in {('serve',6),('watch',7),('watch',8)})
    agent = Path(__file__).resolve().with_name('operator.mjs')
    need(not agent.is_symlink() and sha256(agent.read_bytes()).hexdigest() ==
         '4b2bf1045d3189302ce739974432d9d9ae2913d6b96d5f3b11741225d524807b')
    for var in ('NODE_PATH','NODE_OPTIONS'):
        os.environ.pop(var,None)
    if len(args) != 7:
        fd = reserve(Path(args[-1]),Path(args[1]))
        os.set_inheritable(fd,True)
    os.execvp('node',['node',str(agent),*args])


if __name__ == '__main__':
    try:
        run(sys.argv[1:])
    except (OSError,ValueError):
        sys.exit('Check the private runtime or active listener / Vérifier le dossier privé ou le service actif')
