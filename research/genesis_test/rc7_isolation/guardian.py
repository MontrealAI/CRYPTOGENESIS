"""One disposable Linux guardian. Clients hold one local pipe pair each, no custody mount."""
import fcntl
from pathlib import Path
import os
import select
import sys
import time

ROOT = Path("/custody/state")
PORTS = (Path("/old/pipes/status"), Path("/new/pipes/status"))
REPO = Path("/opt/source")


def check(ok):
    if not ok:
        raise ValueError("TEST held")


def channels(path, create=False):
    import stat
    descriptors = []
    for name in ("request", "reply"):
        pipe = path.parent / name
        if create:
            os.mkfifo(pipe, 0o600)
        fd = os.open(pipe, os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW)
        check(stat.S_ISFIFO(os.fstat(fd).st_mode))
        descriptors.append(fd)
    return descriptors


def mounted():
    return {line.split()[4] for line in Path("/proc/self/mountinfo").read_text().splitlines()}


def send(pair, request):
    request_fd, reply_fd = pair
    check(os.write(request_fd, request) == 1)
    check(select.select([reply_fd], [], [], 35)[0])
    return os.read(reply_fd, 1)


def worker(role):
    port = PORTS[role]
    if ROOT == Path("/custody/state"):
        check(mounted() & {"/custody", "/old", "/new"} == {str(port.parent.parent)})
    end = time.monotonic() + 115
    while not all((port.parent / filename).is_fifo() for filename in ("request", "reply")):
        check(time.monotonic() < end)
        time.sleep(.1)
    pair = channels(port)
    for cmd in (b"S", b"R", b"G", b"X"):  # Sign, replace, grant and stop are all unavailable.
        check(send(pair, cmd) == b"D")
    check(send(pair, b"?") == (b"I" if role else b"A"))
    print("BOUND", flush=True)
    # Keep the pipe descriptors open across the guardian's death. Only a status
    # question can be pending at replacement, and it cannot change custody.
    while time.monotonic() < end:
        if send(pair, b"?") == (b"C" if role else b"R"):
            print("CURRENT" if role else "RETIRED", flush=True)
            return
        time.sleep(.2)
    raise TimeoutError("client status")


def guardian(mode):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from validate import library
    c = library(REPO)
    if ROOT == Path("/custody/state"):
        expected = {"/custody", "/old", "/new"} if mode in ("first", "resume") else {"/custody"}
        check(mounted() & {"/custody", "/old", "/new"} == expected)
    c.private(ROOT)
    lock = os.open(ROOT, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        check(mode == "contender")
        print("BUSY")
        return
    check(mode in ("first", "resume", "stopped"))
    data, secret = ROOT / "history", ROOT / "test-only.json"
    guard = data / "guard"
    if mode == "first":
        data.mkdir(mode=0o700)
        key = c.AESGCM.generate_key(bit_length=256)
        c.wallet.write_json(secret, {"key": key.hex()})
        c.wallet.sync_directory(ROOT)
        c.provision(data, key)
        c.reserve_once(data, key, "source")
    else:
        c.private(data)
        key = bytes.fromhex(c.read(secret)["key"])
    if mode == "stopped":
        check((guard / "STOP").is_file())
        before = (guard / "anchor.json").read_bytes()
        try:
            c.tick(data, key, "replacement-1")
        except ValueError:
            check(before == (guard / "anchor.json").read_bytes())
            print("STOPPED")
            return
        raise ValueError("STOP lost")

    def record(name):
        with c.fence(guard) as clock:
            anchor, state, _ = c.load(data, key, "backup", clock)
            check(anchor["active"] == name and state["journal"] == {"2": c.REQUEST})
            scope = anchor["scope"]
            c.authenticate(scope, state, clock(scope["stop"]), c.crypto.OpenSSLCrypto())
            return dict(scope=scope, policy=state["policy"], checkpoint=state["checkpoint"],
                        generation=state["generation"])

    first = mode == "first"
    name = "source" if first else "replacement-1"
    journal = ROOT / "prior.json"
    points = []
    if not first:
        retained = c.read(journal)
        old = record("source")
        check(old["generation"] == 3 and retained["last"] == old)
        # Retain the old encrypted copy. Restore exclusively from the authenticated backup.
        check(c.recover(data, key, name, previous="source") == 3 and record(name) == old)
        check(c.observe(data, key, name) == c.observe(data, key, "backup"))
        try:
            c.tick(data, key, "source")
        except ValueError:
            check(record(name) == old)
        else:
            raise ValueError("former worker retained access")
        points = [retained["first"], old["checkpoint"]]
    listeners = {}
    for index, path in enumerate(PORTS):
        c.private(path.parent)
        incoming, outgoing = channels(path, create=first)
        listeners[incoming] = (index, outgoing)
    seen, due, end = set(), 0, time.monotonic() + 100
    goal = 2 if first else 3
    while time.monotonic() < end:
        # Closed renewal timer. No request supplies a message, timestamp or signing command.
        if len(points) < goal and time.monotonic() >= due:
            if c.tick(data, key, name):
                latest = record(name)
                points.append(latest["checkpoint"])
                check(latest["generation"] == 1 + len(points))
                if first and len(points) == 2:
                    c.wallet.write_json(journal, dict(first=points[0], last=latest))
                    c.wallet.sync_directory(ROOT)
                    print("PAUSED", flush=True)  # No further calls to tick in this process.
            due = time.monotonic() + .25
        for fd in select.select(list(listeners), [], [], .2)[0]:
            index, out = listeners[fd]
            request = os.read(fd, 1)
            reply = b"D"
            if request == b"?":
                if first:
                    reply = b"I" if index else b"A"
                elif len(points) < 3:
                    reply = b"W"
                else:
                    reply = b"C" if index else b"R"
            check(os.write(out, reply) == 1)
            if reply in (b"C", b"R"):
                seen.add(index)
        if seen == {0, 1}:
            check(not first and len(points) == 3 and record(name) == latest)
            (guard / "STOP").touch(mode=0o600, exist_ok=False)
            c.wallet.sync_directory(guard)
            # Only public fields cross this boundary. No keys, journals or snapshots.
            obj = dict(scope=latest["scope"], policy=latest["policy"], checkpoints=points)
            sys.stdout.buffer.write(c.codec.canonical(obj) + b"\n")
            return
    raise TimeoutError("guardian")


if __name__ == "__main__":
    os.umask(0o077)
    check(os.geteuid() == 65532 and len(sys.argv) == 2)
    cmd = sys.argv[1]
    try:
        if cmd in ("old", "new"):
            worker(int(cmd == "new"))
        elif cmd == "review":
            check(not mounted() & {"/custody", "/old", "/new"})
            os.execv(sys.executable, [sys.executable, "-IB", "/opt/lab/validate.py", str(REPO), "-"])
        else:
            guardian(cmd)
    except Exception as exc:
        sys.exit(f"Disposable TEST {cmd} held ({type(exc).__name__})")
