"""Shared process restrictions for the disposable PQ reserve laboratory."""

from contextlib import contextmanager
import ctypes
import ctypes.util
import errno
import os
import resource
import sys


BLOCKED_SYSCALLS = (
    "socket", "socketpair", "connect", "bind", "listen", "accept", "accept4",
    "io_uring_setup", "ptrace", "bpf",
)
MAX_VIRTUAL_MEMORY = 2 * 1024**3
MAX_CHILD_FILE = 128 * 1024**2


class LabError(ValueError):
    """A pinned input, build, isolation check or evidence gate failed."""


@contextmanager
def _configured_filter():
    library = ctypes.util.find_library("seccomp")
    if library is None:
        raise LabError("sandbox requires libseccomp")
    seccomp = ctypes.CDLL(library)
    seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    seccomp.seccomp_syscall_resolve_name.restype = ctypes.c_int
    seccomp.seccomp_rule_add.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint,
    ]
    seccomp.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
    seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
    seccomp.seccomp_release.restype = None
    default_allow, reject = 0x7FFF0000, 0x00050000 | errno.EPERM
    policy = seccomp.seccomp_init(default_allow)
    if not policy:
        raise LabError("unable to initialize the network-denial policy")
    try:
        for name in BLOCKED_SYSCALLS:
            number = seccomp.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number < 0 or seccomp.seccomp_rule_add(policy, reject, number, 0) != 0:
                raise LabError(f"could not block research sandbox syscall {name}")
        yield seccomp, policy
    finally:
        seccomp.seccomp_release(policy)


def export_network_filter(fd):
    with _configured_filter() as (seccomp, policy):
        if seccomp.seccomp_export_bpf(policy, fd) != 0:
            raise LabError("unable to export the network-denial policy")


def load_network_filter():
    with _configured_filter() as (seccomp, policy):
        if seccomp.seccomp_load(policy) != 0:
            raise LabError("unable to install the additive network-denial policy")


def limit_build_child():
    for kind, limit in ((resource.RLIMIT_AS, MAX_VIRTUAL_MEMORY),
                        (resource.RLIMIT_FSIZE, MAX_CHILD_FILE),
                        (resource.RLIMIT_CORE, 0)):
        _, hard = resource.getrlimit(kind)
        bound = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(kind, (bound, bound))


def main(arguments):
    if not arguments or not os.getuid() or not os.getgid():
        raise LabError("the research entrypoint requires a command and nonroot identity")
    limit_build_child()
    load_network_filter()
    os.execvpe(arguments[0], arguments, {
        "PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "HOME": "/lab",
        "TMPDIR": "/tmp", "OPENSSL_CONF": "/dev/null",
    })


if __name__ == "__main__":
    main(sys.argv[1:])
