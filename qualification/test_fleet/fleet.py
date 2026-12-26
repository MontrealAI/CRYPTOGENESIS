"""Start, inspect or stop the locked TEST consoles. No cloud calls or network activation."""

import argparse
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

PORTS = {"community-00001": 8781, "constitutional-v333": 8782}
PROJECT = "sovereign-test-console"
ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def initialize(root):
    """Generate only local control tokens. Containers receive the digests only."""
    runtime = root / "runtime"
    if not os.path.lexists(runtime):
        require(not os.path.lexists(root / ".console-volumes"), "missing retained runtime")
        runtime.mkdir(mode=0o700)
        (runtime / "first-start").touch(mode=0o600, exist_ok=False)
        for network in PORTS:
            folder = runtime / network
            folder.mkdir(mode=0o700)
            token = secrets.token_hex(32).encode()
            with (folder / "operator").open("xb") as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(token + b"\n")
            with (folder / "operator.sha256").open("xb") as stream:
                stream.write(hashlib.sha256(token).hexdigest().encode() + b"\n")
                os.fchmod(stream.fileno(), 0o444)
    seen = set()
    for network in PORTS:
        folder = runtime / network
        private = folder / "operator"
        public = folder / "operator.sha256"
        for path in (runtime, folder, private, public):
            require(not path.is_symlink() and path.stat().st_uid == os.getuid(), "untrusted runtime")
            if path != public:
                require(not path.stat().st_mode & 0o077, "private permissions required")
        require(private.is_file() and public.is_file(), "missing token pair")
        token = private.read_bytes().strip()
        require(re.fullmatch(b"[a-f0-9]{64}", token) and token not in seen, "invalid operator pair")
        require(hashlib.sha256(token).hexdigest() == public.read_text("ascii").strip(), "token mismatch")
        seen.add(token)


def local_engine():
    endpoint = os.environ.get("DOCKER_HOST") or subprocess.run(
        ["docker", "context", "inspect", "--format={{.Endpoints.docker.Host}}"],
        check=True, capture_output=True, timeout=10).stdout.decode().strip()
    require(endpoint.startswith("unix://") and not os.getenv("DOCKER_CONTEXT"),
            "local Docker only / Docker local uniquement")
    os.environ["DOCKER_HOST"] = endpoint


def compose(root, project, *args):
    subprocess.run(["docker", "compose", "--env-file", "/dev/null", "-p", project,
                    "-f", "compose.yaml", *args], cwd=root, check=True)


@contextmanager
def lifecycle(root, *, launch=False):
    """A STOP waits for an in-flight up. Never queue a second startup behind it."""
    import fcntl
    directory = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        flags = fcntl.LOCK_EX | (fcntl.LOCK_NB if launch else 0)
        fcntl.flock(directory, flags)
        yield directory
    finally:
        os.close(directory)


def stop(root, project):
    with lifecycle(root):
        _stop(root, project)


def _stop(root, project):
    compose(root, project, "stop")
    # A successful command alone does not establish the observed state.
    states = subprocess.run(
        ["docker", "ps", "-a", "--filter", "label=com.docker.compose.project="+project,
         "--format", "{{.State}}"], check=True, capture_output=True, timeout=10).stdout.splitlines()
    require(all(state in (b"exited", b"created") for state in states),
            "STOP unconfirmed / arrêt non confirmé")


def request(network, action="status", token=None, expected=200):
    port = PORTS[network]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    headers = {"Origin": f"http://127.0.0.1:{port}"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        conn.request("GET" if action == "status" else "POST", "/" + action, headers=headers)
        reply = conn.getresponse()
        require(reply.status == expected, f"{network} {action} HTTP {reply.status}")
        return json.loads(reply.read(2048))
    finally:
        conn.close()


def inspect(network):
    data = request(network)
    require(data.get("preview") is True and data.get("network") == network
            and data.get("status") == "LOCKED" and type(data.get("stop_requested")) is bool,
            f"{network} expected locked preview")
    require(re.fullmatch("[0-9a-f]{64}", data.get("volume", "")), "missing console volume identity")
    return {"volume": data["volume"], "stop": data["stop_requested"]}


def readback(root):
    """Detect a replaced volume or reversal of a STOP previously read by this host."""
    with lifecycle(root) as directory:
        return _readback(root, directory)


def _readback(root, directory):
    record = root / ".console-volumes"
    first = root / "runtime" / "first-start"
    current = {name: inspect(name) for name in PORTS}
    require(len({row["volume"] for row in current.values()}) == len(PORTS), "shared state")
    if os.path.lexists(record):
        require(record.is_file() and not record.is_symlink(), "bad host record")
        previous = json.loads(record.read_bytes())
        require(set(previous) == set(current), "unexpected network")
        for name, row in current.items():
            old = previous[name]
            require(type(old["stop"]) is bool, "invalid host STOP record")
            require(row["volume"] == old["volume"], f"{name} volume changed")
            require(old["stop"] is False or row["stop"], f"{name} STOP lost")
    else:
        require(first.is_file() and not first.is_symlink(), "missing host record")
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as stream:
        stream.write(json.dumps(current, sort_keys=True).encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, record)
    os.fsync(directory)
    first.unlink(missing_ok=True)
    runtime = os.open(first.parent, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(runtime)
    finally:
        os.close(runtime)
    return current


def ready():
    deadline = time.monotonic() + 45
    for network in PORTS:
        while True:
            try:
                inspect(network)
                break
            except (OSError, http.client.HTTPException):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)


def start(root, project, *, recreate=False):
    with lifecycle(root, launch=True) as directory:
        initialize(root)
        compose(root, project, "config", "--quiet")
        try:
            compose(root, project, "up", "--force-recreate" if recreate else "--build", "-d")
            ready()
            return _readback(root, directory)
        except (Exception, KeyboardInterrupt):
            _stop(root, project)
            raise


def smoke():
    """CI only. Do not reuse an installation or touch its named volumes."""
    project = "console-smoke-" + secrets.token_hex(12)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in (".dockerignore", "Dockerfile", "compose.yaml", "operator_service.py",
                     "index.html", "app.js", "app.css"):
            shutil.copyfile(ROOT / name, root / name)
        try:
            start(root, project)
            tokens = {n: (root / "runtime" / n / "operator").read_text().strip() for n in PORTS}
            light, other = PORTS
            for name in PORTS:
                require(not inspect(name)["stop"], "expected new volume")
                for action in ("launch", "recover"):
                    request(name, action, tokens[name], 409)
            request(light, "stop", tokens[other], 403)
            request(light, "stop", tokens[light])
            readback(root)
            states = start(root, project, recreate=True)
            require(states[light]["stop"] and not states[other]["stop"], "STOP separation or persistence failed")
            stop(root, project)
            require(start(root, project) == states, "state changed after Docker STOP and restart")
            stop(root, project)
            print("PASS | locked TEST consoles, token separation, recreation, Docker STOP and restart")
        finally:
            compose(root, project, "down", "--volumes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("start", "status", "stop", "smoke"))
    parser.add_argument("--fr", action="store_true")
    opts = parser.parse_args()
    if opts.command != "status":
        local_engine()
    if opts.command == "smoke":
        return smoke()
    if opts.command == "stop":
        # Stop Docker directly. No healthy web process, token or new release is required.
        stop(ROOT, PROJECT)
        print("Consoles arrêtées · volumes conservés" if opts.fr else "Consoles stopped · volumes retained")
        return
    if opts.command == "start":
        start(ROOT, PROJECT)
    print("TEST verrouillé · aucune chaîne active ici" if opts.fr else "Locked TEST · no chain runs here")
    states = readback(ROOT)
    for network, port in PORTS.items():
        stopped = states[network]["stop"]
        print(f"{network} http://127.0.0.1:{port}/{'?lang=fr' if opts.fr else ''}  STOP={stopped}")


if __name__ == "__main__":
    main()
