"""Host-local advisory lock for a cooperating Linux TEST supervisor only.

Lock the existing mount directory inode for the entire signer lifetime.
No lease expiry, PID file removal or state creation. This cannot fence copies.
"""
import fcntl
import os
import stat
from contextlib import contextmanager


@contextmanager
def exclusive_state(path, *, device):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        if (info.st_dev != device or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o700):
            raise PermissionError('state binding or mode')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)
