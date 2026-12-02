"""Shared process restrictions for the disposable PQ reserve laboratory."""

from contextlib import contextmanager
import ctypes
import ctypes.util
import errno
import os
import resource
import socket
import sys


BLOCKED_SYSCALLS = (
    "socket", "socketpair", "connect", "bind", "listen", "accept", "accept4",
    "io_uring_setup", "ptrace", "bpf",
)
MAX_VIRTUAL_MEMORY = 2 * 1024**3
MAX_CHILD_FILE = 128 * 1024**2
SCMP_CMP_NE = 1


class LabError(ValueError):
    """A pinned input, build, isolation check or evidence gate failed."""


class _SyscallArgument(ctypes.Structure):
    _fields_ = (
        ("index", ctypes.c_uint),
        ("comparison", ctypes.c_int),
        ("value", ctypes.c_uint64),
        ("mask", ctypes.c_uint64),
    )


@contextmanager
def _configured_filter(*, allow_local_socketpairs=False):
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
    seccomp.seccomp_rule_add_array.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint,
        ctypes.POINTER(_SyscallArgument),
    ]
    seccomp.seccomp_rule_add_array.restype = ctypes.c_int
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
            if number < 0:
                raise LabError(f"could not block research sandbox syscall {name}")
            if name == "socketpair" and allow_local_socketpairs:
                # The Rust toolchain uses an anonymous AF_UNIX pair to spawn compilers.
                comparison = _SyscallArgument(0, SCMP_CMP_NE, socket.AF_UNIX, 0)
                status = seccomp.seccomp_rule_add_array(policy, reject, number, 1, ctypes.byref(comparison))
            else:
                status = seccomp.seccomp_rule_add(policy, reject, number, 0)
            if status != 0:
                raise LabError(f"could not block research sandbox syscall {name}")
        yield seccomp, policy
    finally:
        seccomp.seccomp_release(policy)


def export_network_filter(fd, *, allow_local_socketpairs=False):
    with _configured_filter(allow_local_socketpairs=allow_local_socketpairs) as (seccomp, policy):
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
