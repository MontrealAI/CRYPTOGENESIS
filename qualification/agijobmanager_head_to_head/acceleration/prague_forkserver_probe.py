"""Offline Linux research probe for fresh Prague V5 workers with preloaded code."""

import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import signal
import socket
from statistics import median
import subprocess
import sys
import time
from unittest.mock import patch


OPENING_SHA = "ed749120fc4d4752df7fe20ce7530a9a8e17b4f2cca194095a92b4758474ddd1"
SETUP_TIMEOUT = 8
CLEANUP_TIMEOUT = 3


def send(channel, message, descriptor=None):
    size = (channel.send(message) if descriptor is None
            else socket.send_fds(channel, [message], [descriptor]))
    if size != len(message):
        raise OSError("truncated supervisor command")


def receive(channel):
    message, descriptors, flags, _ = socket.recv_fds(channel, 32, 1, socket.MSG_CMSG_CLOEXEC)
    if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC):
        for descriptor in descriptors:
            os.close(descriptor)
        raise OSError("truncated supervisor frame")
    return message, descriptors


def test_isolation():
    """Check two denied, inert host operations after the actual filter loads."""
    for operation in (lambda: os.open(os.devnull, os.O_RDONLY), socket.socket):
        try:
            resource = operation()
        except PermissionError:
            continue
        if isinstance(resource, int):
            os.close(resource)
        else:
            resource.close()
        raise RuntimeError("worker host access was not denied")


def run_child(channel, descriptor, worker, inspect_filter):
    try:
        channel.close()
        for target in (0, 1):
            os.dup2(descriptor, target)
        os.close(descriptor)
        if inspect_filter:
            original = worker.sandbox

            def checked_sandbox():
                original()
                test_isolation()

            worker.sandbox = checked_sandbox
        worker.main()
    except BaseException:
        os._exit(1)
    else:
        os._exit(0)


def serve(control, source):
    sys.path.insert(0, source)
    from sovereign_compute import prague_state_worker

    with socket.socket(fileno=control) as channel:
        send(channel, b"ready")
        while True:
            command, descriptors = receive(channel)
            if not command and not descriptors:
                return
            if command not in (b"execute", b"probe") or len(descriptors) != 1:
                for descriptor in descriptors:
                    os.close(descriptor)
                raise ValueError("unexpected supervisor command")
            descriptor = descriptors[0]
            try:
                child = os.fork()
            except BaseException:
                os.close(descriptor)
                raise
            if child == 0:
                run_child(channel, descriptor, prague_state_worker, command == b"probe")
            os.close(descriptor)
            try:
                with os.fdopen(os.pidfd_open(child), "rb") as identity:
                    send(channel, child.to_bytes(8, "big"), identity.fileno())
                _, status = os.waitpid(child, 0)
            except BaseException:
                try:
                    os.kill(child, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(child, 0)
                raise
            send(channel, os.waitstatus_to_exitcode(status).to_bytes(4, "big", signed=True))


class Guest:
    """Minimal child handle used by the unmodified exchange broker."""

    def __init__(self, channel, pidfd):
        self.channel = channel
        self.pidfd = pidfd
        self.code = None

    def wait(self, timeout=None):
        if self.code is None:
            self.channel.settimeout(CLEANUP_TIMEOUT if timeout is None else timeout)
            try:
                message, descriptors = receive(self.channel)
            except (TimeoutError, BlockingIOError) as error:
                raise subprocess.TimeoutExpired("preloaded Prague child", timeout) from error
            if descriptors or len(message) != 4:
                for descriptor in descriptors:
                    os.close(descriptor)
                raise OSError("invalid supervisor child outcome")
            self.code = int.from_bytes(message, "big", signed=True)
            os.close(self.pidfd)
        return self.code

    def poll(self):
        if self.code is not None:
            return self.code
        if select.select([self.channel], [], [], 0)[0]:
            return self.wait(timeout=0)
        return None

    def kill(self):
        if self.code is None:
            try:
                signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)
            except ProcessLookupError:
                pass


class Preloaded:
    def __init__(self, source, worker):
        self.source = source
        self.worker = worker
        self.channel = None
        self.active = None
        self.inspect_filter = False
        self.children = []

    def __enter__(self):
        started = time.perf_counter_ns()
        parent, endpoint = socket.socketpair(type=socket.SOCK_SEQPACKET)
        self.channel = parent
        try:
            with endpoint:
                self.process = subprocess.Popen(
                    [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                     "--serve", str(endpoint.fileno()), str(self.source)],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    close_fds=True, pass_fds=(endpoint.fileno(),), env={"LANG": "C"})
            parent.settimeout(SETUP_TIMEOUT)
            message, descriptors = receive(parent)
            if message != b"ready" or descriptors:
                for descriptor in descriptors:
                    os.close(descriptor)
                raise OSError("unavailable preloaded Prague supervisor")
        except BaseException:
            self.close()
            raise
        self.preload_ns = time.perf_counter_ns() - started
        return self

    def start_guest(self, command, *, stdin, stdout, stderr, close_fds, env):
        expected = [sys.executable, "-I", "-B", str(self.worker)]
        if (command != expected or stdin is not stdout or stderr != subprocess.DEVNULL
                or not close_fds or env != {"LANG": "C"}):
            raise ValueError("only the exact V5 one-shot launch is permitted")
        if self.active is not None and self.active.poll() is None:
            raise OSError("the probe allows one active child")
        self.channel.settimeout(SETUP_TIMEOUT)
        send(self.channel, b"probe" if self.inspect_filter else b"execute", stdin.fileno())
        payload, descriptors = receive(self.channel)
        if len(payload) != 8 or len(descriptors) != 1:
            for descriptor in descriptors:
                os.close(descriptor)
            raise OSError("invalid supervisor child acknowledgement")
        self.active = Guest(self.channel, descriptors[0])
        self.children.append(int.from_bytes(payload, "big"))
        return self.active

    def close(self):
        try:
            if self.active is not None and self.active.code is None:
                self.active.kill()
                try:
                    self.active.wait()
                finally:
                    if self.active.code is None:
                        os.close(self.active.pidfd)
        finally:
            if self.channel is not None:
                self.channel.close()
            if hasattr(self, "process"):
                try:
                    self.process.wait(timeout=CLEANUP_TIMEOUT)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

    def __exit__(self, *unused):
        self.close()


def run(public, destination, libcrypto, repeats):
    from cryptogenesis.codec import canonical
    from qualification import native_history
    from qualification.agijobmanager_head_to_head import native_lifecycle as lane
    from qualification.unified_network import StandardCrypto
    from sovereign_compute import prague_state_execution as execution
    from sovereign_compute.isolated_vm import WorkerUnavailable

    opening = lane.checked_json(public / "opening.json", OPENING_SHA)
    genesis = lane.wallet.read_json(public / "genesis.json")
    backend = StandardCrypto(memory_library=libcrypto) if libcrypto else StandardCrypto()
    with closing(lane.NativeHistory(genesis, opening["chain_id"], native_history.seal_reader(public / "seals"),
                                   retain_blocks=False, backend=backend)) as history:
        ledger, _ = history.advance(opening["height"], opening["block_id"])
        if lane.state_head(ledger) != opening:
            raise ValueError("V5 worker probe opening does not match its pinned checkpoint")
        archived = history.read_seal(16)["native_block"]["body"]
        source = Path(execution.__file__).parent.parent
        worker_file = Path(execution.__file__).with_name("prague_state_worker.py")
        original_exchange = execution._exchange

        def exercise(interrupt=False):
            observed = []

            def observe(request, account_lookup, slot_lookup):
                start = time.perf_counter_ns()
                reads = []

                def account(address):
                    if interrupt:
                        raise OSError("qualification-only interruption at the first account read")
                    reply = account_lookup(address)
                    reads.append(["account", address, reply])
                    return reply

                def slot(address, key):
                    reply = slot_lookup(address, key)
                    reads.append(["slot", address, key, reply])
                    return reply

                result, accounts, slots = original_exchange(request, account, slot)
                elapsed = time.perf_counter_ns() - start
                exact = canonical([request, result, sorted(accounts),
                                   [list(pair) for pair in sorted(slots)], reads])
                observed.append({"wall_ns": elapsed, "transcript_sha256": sha256(exact).hexdigest()})
                return result, accounts, slots

            with patch.object(execution, "_exchange", observe):
                outcome = ledger.validate_proposal(archived)
            if outcome["state_root"] != archived["state_root"] or len(observed) != 1:
                raise ValueError("worker probe changed the archived proposal outcome")
            return observed[0]

        def interrupted():
            try:
                exercise(interrupt=True)
            except WorkerUnavailable:
                return "worker unavailable and certified parent unchanged"
            raise ValueError("interrupted V5 exchange did not fail closed")

        with Preloaded(source, worker_file) as supervisor:
            results = {"stock": [], "preloaded": []}
            for number in range(repeats):
                order = ("stock", "preloaded") if number % 2 == 0 else ("preloaded", "stock")
                for mode in order:
                    process = subprocess.Popen if mode == "stock" else supervisor.start_guest
                    with patch.object(execution, "Popen", process):
                        results[mode].append(exercise())
            controls = {"stock_interrupt": interrupted()}
            with patch.object(execution, "Popen", supervisor.start_guest):
                controls["preloaded_interrupt"] = interrupted()
                controls["interrupted_child_exit"] = supervisor.active.code
                if supervisor.active.code != -signal.SIGKILL:
                    raise ValueError("interrupted child was not killed and reaped")
                supervisor.inspect_filter = True
                controls["next_child_sandbox_and_recovery"] = exercise()
            if lane.state_head(ledger) != opening:
                raise ValueError("read-only worker probe advanced the certified parent")
            if len(set(supervisor.children)) != repeats + 2:
                raise ValueError("preloaded launch did not use an independent child per exchange")
            samples = [*results["stock"], *results["preloaded"], controls["next_child_sandbox_and_recovery"]]
            if len({row["transcript_sha256"] for row in samples}) != 1:
                raise ValueError("worker implementations produced different exchange transcripts")
            evidence = {
                "scope": "isolated Linux h16 proposal preview, no ledger commit or transport",
                "opening": opening,
                "height": 16,
                "worker_source_sha256": sha256(worker_file.read_bytes()).hexdigest(),
                "broker_source_sha256": sha256(Path(execution.__file__).read_bytes()).hexdigest(),
                "preload_wall_ns": supervisor.preload_ns,
                "fresh_children_count": len(supervisor.children),
                "samples": results,
                "median_wall_ns": {name: median(row["wall_ns"] for row in rows) for name, rows in results.items()},
                "controls": controls,
            }
    with destination.open("x") as output:
        json.dump(evidence, output, indent=2)
        output.write("\n")
    print(json.dumps({key: evidence[key] for key in ("preload_wall_ns", "median_wall_ns", "controls")}))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--serve":
        serve(int(sys.argv[2]), sys.argv[3])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--public", required=True, type=Path)
        parser.add_argument("--output", required=True, type=Path)
        parser.add_argument("--libcrypto", type=Path)
        parser.add_argument("--repeats", type=int, default=3, choices=range(3, 10))
        args = parser.parse_args()
        run(args.public, args.output, args.libcrypto, args.repeats)
