"""Private storage and exclusive session locks for local wallets."""

from contextlib import contextmanager
from errno import EACCES, EDEADLK
import os
from pathlib import Path
import stat


class AlreadyLocked(ValueError):
    pass


def private_directory(path, message, *, create=True):
    if os.name == "nt":
        from . import _winfile
        return _winfile.private_directory(path, create=create)
    path = Path(path)
    if create:
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError(message)
    return path


def regular_fd(path, *, private=False):
    if os.name == "nt":
        from . import _winfile
        return _winfile.regular_fd(path, private=private)
    return os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))


def sync_directory(path):
    if os.name != "nt":
        descriptor = os.open(path, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


@contextmanager
def private_lock(path):
    if os.name == "nt":
        from . import _winfile
        import msvcrt
        with os.fdopen(_winfile.regular_fd(path, private=True, writable=True), "r+b") as lock:
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                if error.errno in (EACCES, EDEADLK):
                    raise AlreadyLocked("the wallet is already open") from None
                raise
            yield
        return
    from fcntl import LOCK_EX, LOCK_NB, flock
    flags = os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags, 0o600), "r+b") as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("wallet instance lock must be a private file")
        try:
            flock(lock, LOCK_EX | LOCK_NB)
        except BlockingIOError:
            raise AlreadyLocked("the wallet is already open") from None
        yield
