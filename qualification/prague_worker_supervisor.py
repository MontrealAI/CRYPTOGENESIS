"""Opt-in Linux launcher for fresh, supervised Prague V5 worker processes.

The existing authenticated broker remains the only holder of request bytes.
A supervisor receives a socket descriptor, forks one child and returns a
pidfd and exit status. The child runs the stock one-shot worker.
"""

from concurrent.futures import ThreadPoolExecutor
from ctypes import CDLL, c_int, c_ulong
from errno import EBADF
from importlib.metadata import version
import os
from pathlib import Path
from resource import RLIMIT_CORE, setrlimit
from selectors import EVENT_READ, PollSelector
import signal
import socket
import stat
from struct import Struct
import subprocess
import sys
from threading import Lock
from time import monotonic


_MAX_WORKERS = 8
_START_TIMEOUT = 8
_CLEANUP_TIMEOUT = 3
_EXIT_FAILED = 125
_PARENT_DEATH_SIGNAL = 1
_READY = b"ready"
_RUN = b"run"
_PID = Struct("!Q")
_EXIT_STATUS = Struct("!i")


def _send(channel, payload, descriptor=None):
    count = (channel.send(payload) if descriptor is None
             else socket.send_fds(channel, (payload,), (descriptor,)))
    if count != len(payload):
        raise OSError("short Prague supervisor frame")


def _receive(channel):
    payload, descriptors, flags, _ = socket.recv_fds(channel, _PID.size, 1, socket.MSG_CMSG_CLOEXEC)
    if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC):
        for descriptor in descriptors:
            os.close(descriptor)
        raise OSError("invalid Prague supervisor frame length")
    return payload, descriptors


def _expect(channel, size, descriptor_count):
    payload, descriptors = _receive(channel)
    if len(payload) != size or len(descriptors) != descriptor_count:
        for descriptor in descriptors:
            os.close(descriptor)
        raise OSError("unexpected Prague supervisor frame")
    return payload, descriptors


def _guard_parent(expected):
    prctl = CDLL(None, use_errno=True).prctl
    prctl.argtypes = (c_int, c_ulong, c_ulong, c_ulong, c_ulong)
    prctl.restype = c_int
    if prctl(_PARENT_DEATH_SIGNAL, signal.SIGKILL, 0, 0, 0) or os.getppid() != expected:
        raise OSError("Prague parent-death guard unavailable")


def _readable(descriptor, timeout):
    with PollSelector() as selector:
        selector.register(descriptor, EVENT_READ)
        return bool(selector.select(timeout))


def _signal(pidfd):
    try:
        signal.pidfd_send_signal(pidfd, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _close_unneeded_descriptors():
    for entry in os.listdir("/proc/self/fd"):
        fd = int(entry)
        if fd > 2:
            try:
                os.close(fd)
            except OSError as error:
                if error.errno != EBADF:
                    raise


def _guest(parent, descriptor, main):
    try:
        _guard_parent(parent)
        os.dup2(descriptor, 0)
        os.dup2(descriptor, 1)
        _close_unneeded_descriptors()
        main()
    except BaseException:
        os._exit(1)
    os._exit(0)


def _dispatch(channel, worker, socket_fd, deadline):
    pid = os.getpid()
    if len(os.listdir("/proc/self/task")) != 1:
        os.close(socket_fd)
        raise OSError("Prague preloading requires a single-threaded supervisor")
    try:
        child = os.fork()
    except OSError:
        os.close(socket_fd)
        raise
    if child == 0:
        _guest(pid, socket_fd, worker.main)
    os.close(socket_fd)
    try:
        identity = os.pidfd_open(child)
    except OSError:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass
        os.waitpid(child, 0)
        raise
    try:
        _send(channel, _PID.pack(child), identity)
        if not _readable(identity, deadline):
            _signal(identity)
    except BaseException:
        _signal(identity)
        raise
    finally:
        _, status = os.waitpid(child, 0)
        os.close(identity)
    _send(channel, _EXIT_STATUS.pack(os.waitstatus_to_exitcode(status)))


def _serve(control, parent, source, expected_specification, expected_dependencies):
    _guard_parent(parent)
    setrlimit(RLIMIT_CORE, (0, 0))
    sys.path.insert(0, source)
    from sovereign_compute import prague, prague_state_execution, prague_state_worker

    directory = Path(source) / "sovereign_compute"
    if (Path(prague_state_worker.__file__).parent != directory
            or Path(prague_state_execution.__file__).parent != directory
            or prague_state_execution.specification() != expected_specification
            or prague_state_execution.dependencies() != expected_dependencies
            or len(os.listdir("/proc/self/task")) != 1):
        raise OSError("Prague source or dependencies differ from the pinned profile")
    for line in (directory / "prague-requirements.txt").read_text(encoding="utf-8").splitlines():
        name, expected = line.split("==")
        if version(name) != expected:
            raise OSError("installed Prague dependencies differ from the pinned profile")
    with socket.socket(fileno=control) as channel:
        _send(channel, _READY)
        while True:
            command, descriptors = _receive(channel)
            if not command and not descriptors:
                return
            if command != _RUN or len(descriptors) != 1:
                for descriptor in descriptors:
                    os.close(descriptor)
                raise OSError("unexpected Prague supervisor command")
            _dispatch(channel, prague_state_worker, descriptors[0], prague._DEADLINE)


class _Guest:
    """Child status adapter for the stock broker's existing process API."""

    def __init__(self, slot, pid, pidfd):
        self._slot = slot
        self.pid = pid
        self._pidfd = pidfd
        self.returncode = None

    def wait(self, timeout=None):
        with self._slot.lock:
            return self._slot.wait(self, timeout)

    def poll(self):
        try:
            return self.wait(timeout=0)
        except subprocess.TimeoutExpired:
            return None

    def kill(self):
        with self._slot.lock:
            if self.returncode is None:
                _signal(self._pidfd)


class _Slot:
    def __init__(self, source, specification, dependencies):
        self.lock = Lock()
        self.process = None
        self.active = None
        self.channel, remote = socket.socketpair(type=socket.SOCK_SEQPACKET)
        try:
            with remote:
                self.process = subprocess.Popen([
                    sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(remote.fileno()),
                    str(os.getpid()), str(source), specification, dependencies,
                ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    close_fds=True, pass_fds=(remote.fileno(),), env={"LANG": "C"})
            self.channel.settimeout(_START_TIMEOUT)
            ready, _ = _expect(self.channel, len(_READY), 0)
            if ready != _READY:
                raise OSError("Prague supervisor failed its readiness check")
        except BaseException:
            self.stop()
            raise

    def launch(self, descriptor):
        if not self.lock.acquire(blocking=False):
            return None
        try:
            if self.channel is None:
                return None
            if self.active is not None:
                try:
                    self.wait(self.active, 0)
                except subprocess.TimeoutExpired:
                    return None
                if self.channel is None:
                    return None
            try:
                self.channel.settimeout(_START_TIMEOUT)
                _send(self.channel, _RUN, descriptor)
                payload, descriptors = _expect(self.channel, _PID.size, 1)
            except OSError:
                self.stop()
                raise
            self.active = _Guest(self, _PID.unpack(payload)[0], descriptors[0])
            return self.active
        finally:
            self.lock.release()

    def wait(self, guest, timeout):
        if guest.returncode is not None:
            return guest.returncode
        bound = _CLEANUP_TIMEOUT if timeout is None else timeout
        try:
            if not _readable(self.channel, bound):
                raise subprocess.TimeoutExpired("supervised Prague worker", bound)
            payload, _ = _expect(self.channel, _EXIT_STATUS.size, 0)
        except subprocess.TimeoutExpired:
            if timeout is not None:
                raise
            self.stop()
        except OSError:
            self.stop()
        else:
            self._finish(_EXIT_STATUS.unpack(payload)[0])
        return guest.returncode

    def _finish(self, code):
        os.close(self.active._pidfd)
        self.active.returncode = code
        self.active = None

    def stop(self):
        if self.channel is None:
            return
        if self.active is not None:
            _signal(self.active._pidfd)
            self._finish(_EXIT_FAILED)
        self.channel.close()
        self.channel = None
        if self.process is not None:
            self.process.kill()
            try:
                self.process.wait(timeout=_CLEANUP_TIMEOUT)
            except subprocess.TimeoutExpired:
                # The slot is retired even if the kernel delays final exit.
                pass

    def close(self):
        with self.lock:
            if self.active is not None:
                _signal(self.active._pidfd)
                self.wait(self.active, None)
            if self.channel is not None:
                self.channel.close()
                self.channel = None
                try:
                    self.process.wait(timeout=_CLEANUP_TIMEOUT)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=_CLEANUP_TIMEOUT)


class PragueWorkerSupervisor:
    """Fixed-capacity pool with explicit backpressure and no queued requests."""

    def __init__(self, source, *, specification, dependencies, workers=1):
        if not (sys.platform == "linux" and hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal")):
            raise OSError("supervised Prague workers require Linux pidfds")
        if type(workers) is not int or not 1 <= workers <= _MAX_WORKERS:
            raise ValueError("invalid Prague supervisor worker count")
        self.source = Path(source).resolve(strict=True)
        self.worker = self.source / "sovereign_compute" / "prague_state_worker.py"
        self.specification = specification
        self.dependencies = dependencies
        self.workers = workers
        self.slots = []
        self.preload_ns = 0
        self._lifecycle = Lock()
        self._owner = None

    def __enter__(self):
        with self._lifecycle:
            if self._owner is not None:
                raise OSError("Prague supervisor is already open")
            start = monotonic()
            # Linux delivers the parent-death signal when the launching thread exits.
            self._owner = ThreadPoolExecutor(max_workers=1, thread_name_prefix="prague-supervisor")
            try:
                self._owner.submit(self._open_slots).result()
            except BaseException:
                self._shutdown()
                raise
            self.preload_ns = int((monotonic() - start) * 1_000_000_000)
            return self

    def _open_slots(self):
        slots = []
        try:
            for _ in range(self.workers):
                slots.append(_Slot(self.source, self.specification, self.dependencies))
        except BaseException:
            self._close_slots(slots)
            raise
        self.slots = slots

    def start_guest(self, command, *, stdin, stdout, stderr, close_fds, env):
        expected = [sys.executable, "-I", "-B", str(self.worker)]
        if (command != expected or type(stdin) is not socket.socket or stdin is not stdout
                or stderr != subprocess.DEVNULL or close_fds is not True or env != {"LANG": "C"}
                or stdin.family != socket.AF_UNIX or stdin.type != socket.SOCK_STREAM
                or not stat.S_ISSOCK(os.fstat(stdin.fileno()).st_mode)):
            raise ValueError("expected the exact Prague V5 worker launch")
        for slot in self.slots:
            guest = slot.launch(stdin.fileno())
            if guest is not None:
                return guest
        raise OSError("Prague supervisor capacity unavailable")

    @staticmethod
    def _close_slots(slots):
        try:
            for slot in slots:
                slot.close()
        finally:
            for slot in slots:
                if slot.channel is not None:
                    with slot.lock:
                        slot.stop()

    def _close_owned_slots(self):
        slots, self.slots = self.slots, []
        self._close_slots(slots)

    def _shutdown(self):
        owner = self._owner
        if owner is None:
            return
        try:
            owner.submit(self._close_owned_slots).result()
        finally:
            owner.shutdown(wait=True)
            self._owner = None

    def close(self):
        with self._lifecycle:
            self._shutdown()

    def __exit__(self, *_error):
        self.close()


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit(2)
    _serve(int(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
