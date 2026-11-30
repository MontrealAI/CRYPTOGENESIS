"""Create and run a valueless four-validator GENESIS network on loopback."""

import argparse
import contextlib
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

from . import client, codec, crypto

VALIDATORS = ("v1", "v2", "v3", "v4")


def read(path):
    return codec.loads(Path(path).read_bytes())


def write(path, value):
    path = Path(path)
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(codec.canonical(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        if hasattr(os, "O_DIRECTORY"):
            parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
    finally:
        temporary.unlink(missing_ok=True)


def _free_ports(count):
    with contextlib.ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in range(count)]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return [sock.getsockname()[1] for sock in sockets]


def initialize(path, base_port=None):
    path = Path(path).resolve()
    if base_port is not None and not 1024 <= base_port <= 65532:
        raise ValueError("base port must leave space for four ports (1024–65532)")
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    keys = path / "keys"
    keys.mkdir(mode=0o700)
    ports = _free_ports(len(VALIDATORS)) if base_port is None else range(base_port, base_port + 4)
    peers = {validator: f"http://127.0.0.1:{port}" for validator, port in zip(VALIDATORS, ports)}
    keys_by_name = {}
    for name in (*VALIDATORS, "council", "alice", "bob", "faucet"):
        public, private = crypto.generate()
        keys_by_name[name] = public
        write(keys / f"{name}.json", private)
    genesis = {
        "network": f"cryptogenesis-test-{secrets.token_hex(12)}",
        "validators": {name: keys_by_name[name] for name in VALIDATORS},
        "council": keys_by_name["council"],
        "accounts": {
            name: {"balance": balance, "keys": keys_by_name[name]}
            for name, balance in (("alice", 1000), ("bob", 0), ("faucet", 100000))
        },
    }
    write(path / "peers.json", peers)
    write(path / "genesis.json", genesis)
    return read(path / "genesis.json")


class Testnet:
    def __init__(self, path, avoid_family=None):
        self.path = Path(path).resolve()
        self.peers = read(self.path / "peers.json")
        self.leader = min(self.peers)
        self.genesis_hash = codec.digest(read(self.path / "genesis.json"))
        self.processes = {}
        self.avoid_family = avoid_family

    def start(self, name):
        if name in self.processes:
            raise ValueError(f"{name} is already running")
        command = [
            sys.executable, "-m", "cryptogenesis.node", "--genesis", str(self.path / "genesis.json"),
            "--config", str(self.path / "peers.json"), "--id", name,
            "--keys", str(self.path / "keys" / f"{name}.json"),
            "--db", str(self.path / f"{name}.sqlite"),
        ]
        if self.avoid_family is not None:
            command.extend(("--avoid-family", self.avoid_family))
        with (self.path / f"{name}.log").open("ab") as logs:
            self.processes[name] = subprocess.Popen(command, stdout=logs, stderr=subprocess.STDOUT)
        try:
            self.wait(lambda: self.started(name), seconds=15)
        except (RuntimeError, TimeoutError) as exc:
            log = (self.path / f"{name}.log").read_text(errors="replace")[-3000:]
            self.stop(name)
            raise RuntimeError(f"{name} failed to start in {self.path}: {log}") from exc

    def started(self, name):
        snapshot = client.request(self.peers[name], "/status", timeout=0.5)
        return snapshot.get("id") == name and snapshot.get("state", {}).get("genesis_hash") == self.genesis_hash

    def stop(self, name):
        process = self.processes.pop(name)
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    def status(self, name=None):
        return client.request(self.peers[name or self.leader], "/status")

    def submit(self, envelope):
        return client.request(self.peers[self.leader], "/submit", envelope, timeout=30)

    def converged(self, height):
        snapshots = [self.status(name) for name in self.peers]
        primary = snapshots[0]
        return all(
            item["height"] == height and item["head"] == primary["head"]
            and item["state"] == primary["state"] for item in snapshots
        )

    def keys(self, name):
        return read(self.path / "keys" / f"{name}.json")

    def wait(self, predicate, seconds=12):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            for name, process in self.processes.items():
                if process.poll() is not None:
                    raise RuntimeError(f"{name} exited ({process.returncode}). See {self.path / (name + '.log')}")
            try:
                result = predicate()
                if result:
                    return result
            except (OSError, client.RPCError):
                pass
            time.sleep(0.1)
        raise TimeoutError("testnet operation did not reach its expected state")

    def __enter__(self):
        try:
            for name in self.peers:
                self.start(name)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        for name in list(self.processes):
            self.stop(name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=Path(".genesis/testnet"))
    parser.add_argument("--base-port", type=int)
    parser.add_argument("--dashboard-port", type=int, default=8080)
    parser.add_argument("--no-dashboard", action="store_true")
    args = parser.parse_args()
    if not args.dir.exists():
        initialize(args.dir, args.base_port)
    with Testnet(args.dir) as net:
        print(f"Local GENESIS validators: {', '.join(net.peers.values())}", flush=True)
        try:
            if args.no_dashboard:
                while True:
                    time.sleep(1)
            else:
                from .dashboard import serve
                serve(net, args.dashboard_port)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
