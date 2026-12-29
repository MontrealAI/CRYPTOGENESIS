"""Private TEST transport for a finite run. All received records remain untrusted.

Only fixed, public records cross the network. The caller authenticates
membership, origin, finality and witness approvals using the native ledger.
"""
from contextlib import contextmanager
import os
import socket
import socketserver
import stat
from threading import Event, Thread
from time import monotonic

from cryptogenesis.codec import MAX_BYTES, canonical, loads


SEATS = ("node1", "node2", "node3", "node4")
PORT = 8888
END = 12
_MAGIC = b"SOV-TEST-1\0"
_TIMEOUT = 1.0


def _records():
    files = dict.fromkeys(("experiment.json", "members.json", "genesis.json", "result.json"), "node1")
    for seat in SEATS:
        for name in (seat + ".json", "enroll-" + seat, "done-" + seat):
            files[name] = seat
    for height in range(1, END + 1):
        for prefix in ("proposal", "block", "witness"):
            files[f"{prefix}-{height}"] = "node1"
        for seat in SEATS:
            files[f"vote-{height}-{seat}"] = seat
        for index, seat in enumerate(SEATS[:3], 1):
            files[f"attest-{height}-watch{index}"] = seat
    return files


_OWNERS = _records()


def owner(name):
    if type(name) is not str or name not in _OWNERS:
        raise ValueError("unknown TEST record")
    return _OWNERS[name]


def _canonical(raw):
    if not raw or canonical(loads(raw)) != raw:
        raise ValueError("expected canonical TEST bytes")
    return raw


def _read(directory, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=directory), "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or not 0 < st.st_size <= MAX_BYTES:
            raise ValueError("expected one bounded regular public record")
        data = f.read(st.st_size + 1)
        if len(data) != st.st_size:
            raise ValueError("incomplete TEST record")
        return _canonical(data)


def _receive(sock, size):
    deadline, out = monotonic() + _TIMEOUT, bytearray()
    while len(out) < size:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(out))
        if not chunk:
            raise EOFError
        out.extend(chunk)
    return bytes(out)


class _Server(socketserver.TCPServer):
    allow_reuse_address = True


@contextmanager
def transport(seat, exchange, hosts=None):
    """Serve only this seat's own public records. Test overrides are loopback-only."""
    if seat not in SEATS:
        raise ValueError("unknown TEST seat")
    if hosts is None:
        addresses = {s: (s, PORT) for s in SEATS}
    else:
        addresses = dict(hosts)
        if (set(addresses) != set(SEATS) or any(
                type(h) is not tuple or len(h) != 2 or h[0] != "127.0.0.1"
                or type(h[1]) is not int or not 1 <= h[1] <= 65535 for h in addresses.values())
                or len(set(addresses.values())) != len(SEATS)):
            raise ValueError("require four distinct loopback TEST endpoints")
    delivered = Event()
    complete = Event()

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            sock = self.request
            try:
                header = _receive(sock, len(_MAGIC) + 1)
                if header[:-1] != _MAGIC or not 1 <= header[-1] <= 32:
                    return
                name = _receive(sock, header[-1]).decode("ascii")
                if owner(name) != seat:
                    return
                if name == "done-" + seat and not complete.is_set():
                    return
                raw = _read(directory, name)
                sock.sendall(len(raw).to_bytes(4, "big") + raw)
                if name == "done-" + seat and _receive(sock, 1) == b"Y":
                    delivered.set()
            except (OSError, EOFError, ValueError):
                return

    def fetch(name):
        source = owner(name)
        try:
            if source == seat:
                return _read(directory, name)
            with socket.create_connection(addresses[source], timeout=_TIMEOUT) as sock:
                sock.sendall(_MAGIC + bytes([len(name)]) + name.encode("ascii"))
                size = int.from_bytes(_receive(sock, 4), "big")
                if not 0 < size <= MAX_BYTES:
                    return None
                raw = _canonical(_receive(sock, size))
                if name == "done-" + source:
                    sock.sendall(b"Y")
                return raw
        except (OSError, EOFError, ValueError):
            return None

    # Receipt of the last frame synchronizes process exit only. It conveys
    # no trust or signature and cannot advance a ledger decision.
    def await_delivery(timeout=None):
        complete.set()
        return delivered.wait(timeout)

    fetch.await_delivery = await_delivery
    directory = os.open(exchange, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with _Server(addresses[seat], Handler) as server:
            thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                yield fetch
            finally:
                server.shutdown()
                thread.join()
    finally:
        os.close(directory)
