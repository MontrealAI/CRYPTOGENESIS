"""Linux controls for the opt-in Prague V5 launcher and stock broker."""

from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
import os
from pathlib import Path
from selectors import EVENT_READ, PollSelector
import signal
import socket
import subprocess
import sys
from tempfile import NamedTemporaryFile
from threading import Lock
import unittest
from unittest.mock import patch

from sovereign_compute import evm, prague_state_execution as execution
from sovereign_compute.isolated_vm import WorkerUnavailable
from sovereign_compute.prague_worker_supervisor import PragueWorkerSupervisor


_ROOT = Path(execution.__file__).parents[1]
_OWNER = evm.native_address(1)
_TARGET = "0a" * 20
_CODE = "60005460005260206000f3"
_INCREMENT = "6000546001018060005560005260206000f3"
_SPECIFICATION = ("a0910ebb52d271dac6e878c753bcf14b75d72931d390b3e24d9bf4dfe61de4304c4953c73c250b93087f60e64e2047c1"
                  ":3d328ee45b275a37bb7fe2936a6b43c25ccf797f36ccfc4ac72b20fe1c92aec4f596bdeb27c58a42120150804f79ac39")
_DEPENDENCIES = ("2388928b81ee7939815ef8a7846aa2482d8258ee3264cfa43f517cad1068ea0ea701251ed33154ca02e6aa18bad8731e"
                 ":0d4cb22cf519fd0c36764af51214ca078954c22b229c5f9db6537586d763bd538d15935720555ad827e23e6bf34c4155")


def _pool(workers=1, **overrides):
    pins = {"specification": _SPECIFICATION, "dependencies": _DEPENDENCIES}
    pins.update(overrides)
    return PragueWorkerSupervisor(_ROOT, workers=workers, **pins)


def _launch(pool, stream):
    return pool.start_guest(
        [sys.executable, "-I", "-B", str(pool.worker)], stdin=stream, stdout=stream,
        stderr=subprocess.DEVNULL, close_fds=True, env={"LANG": "C"})


def _fixture(word, *, observe=None, gas=100_000, transition=False):
    args = {"actor": 1, "chain": "1" * 193, "tip": "2" * 193, "height": 17,
            "timestamp": 1796400000, "static": not transition,
            "message": {"to": _TARGET, "gas": gas, "value": 0, "data": ""}}
    accounts = {
        _OWNER: {"nonce": 7, "balance": 10_000_000},
        _TARGET: {"nonce": 1, "balance": 0, "code": _INCREMENT if transition else _CODE, "storage_count": 1},
    }

    def account(address):
        if observe is not None:
            observe()
        return accounts.get(address)

    def slot(address, key):
        if address == _TARGET and key == "0" * 64:
            return f"{word:064x}"
        return None

    return execution._exchange(args, account, slot)


def _exited(pidfd):
    with PollSelector() as selector:
        selector.register(pidfd, EVENT_READ)
        return bool(selector.select(3))


@unittest.skipUnless(sys.platform == "linux" and hasattr(os, "pidfd_open")
                     and find_spec("ethereum") is not None, "requires the pinned Linux Prague environment")
class PragueWorkerSupervisorTests(unittest.TestCase):
    def test_pins_wrong_source_or_dependencies(self):
        self.assertEqual(execution.specification(), _SPECIFICATION)
        self.assertEqual(execution.dependencies(), _DEPENDENCIES)
        for label in ("specification", "dependencies"):
            with self.subTest(label=label), self.assertRaises(OSError), _pool(**{label: "0" * 193}):
                self.fail("invalid profile became ready")

    def test_fresh_children_and_request_blind_descriptor_set(self):
        original = _fixture(19)
        with NamedTemporaryFile() as sentinel, patch.dict(os.environ, {"PRAGUE_TEST_SENTINEL": "fixture-canary"}):
            # The broker holds an explicitly inheritable canary. Closing other
            # descriptors must happen before the imported worker is entered.
            os.set_inheritable(sentinel.fileno(), True)
            with _pool() as pool, patch.object(execution, "Popen", pool.start_guest):
                children = set()
                sup = pool.slots[0].process.pid

                def observe():
                    guest = pool.slots[0].active.pid
                    directory = Path(f"/proc/{guest}/fd")
                    self.assertEqual(set(os.listdir(directory)), {"0", "1", "2"})
                    stdio = [os.readlink(directory / str(fd)) for fd in range(3)]
                    self.assertEqual(stdio[0], stdio[1])
                    self.assertEqual(stdio[2], "/dev/null")
                    self.assertEqual(Path(f"/proc/{guest}/environ").read_bytes(), b"LANG=C\x00")
                    sup_fds = [os.readlink(fd) for fd in Path(f"/proc/{sup}/fd").iterdir()]
                    self.assertNotIn(stdio[0], sup_fds)
                    self.assertNotIn(sentinel.name, sup_fds)
                    children.add(guest)

                self.assertEqual(_fixture(19, observe=observe), original)
                self.assertEqual(_fixture(31, observe=observe)[0]["receipt"]["output"], f"{31:064x}")
                self.assertEqual(_fixture(19, observe=observe), original)
                self.assertEqual(len(children), 3)

    def test_supervisor_loss_refuses_result_and_fresh_pool_recovers(self):
        original = _fixture(23)
        identities = []

        def disconnect():
            slot = pool.slots[0]
            identities.append(os.pidfd_open(slot.active.pid))
            slot.process.kill()
            self.assertEqual(slot.process.wait(timeout=3), -signal.SIGKILL)
            self.assertTrue(_exited(identities[-1]))

        try:
            with _pool() as pool, patch.object(execution, "Popen", pool.start_guest):
                with self.assertRaises(WorkerUnavailable):
                    _fixture(23, observe=disconnect)
                self.assertEqual(len(identities), 1)
                self.assertTrue(_exited(identities[0]))
                with self.assertRaises(WorkerUnavailable):
                    _fixture(23)
            with _pool() as pool, patch.object(execution, "Popen", pool.start_guest):
                self.assertEqual(_fixture(23), original)
            self.assertEqual(_fixture(23), original)
        finally:
            for pidfd in identities:
                os.close(pidfd)

    def test_pool_survives_the_shutdown_of_the_startup_executor(self):
        original = _fixture(37)
        pool = _pool()
        self.addCleanup(pool.close)
        with ThreadPoolExecutor(1) as startup:
            self.assertIs(startup.submit(pool.__enter__).result(timeout=10), pool)
        supervisor = pool.slots[0].process
        with patch.object(execution, "Popen", pool.start_guest):
            self.assertEqual(_fixture(37), original)
        pool.close()
        self.assertIsNotNone(supervisor.poll())
        self.assertEqual(_fixture(37), original)

    def test_broker_exit_terminates_supervisor_and_blocked_guest(self):
        script = """
import socket
import sys
from tests.test_prague_worker_supervisor import _launch, _pool
external, internal = socket.socketpair()
with _pool() as pool, external, internal:
    worker = _launch(pool, internal)
    print(pool.slots[0].process.pid, worker.pid, flush=True)
    sys.stdin.buffer.read(1)
"""
        identities = []
        with subprocess.Popen(
            [sys.executable, "-B", "-c", script], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={"PYTHONPATH": str(_ROOT), "LANG": "C"}
        ) as broker:
            try:
                with PollSelector() as selector:
                    selector.register(broker.stdout, EVENT_READ)
                    self.assertTrue(selector.select(10))
                supervisor, guest = (int(word) for word in broker.stdout.readline().split())
                identities.append(os.pidfd_open(supervisor))
                identities.append(os.pidfd_open(guest))
                broker.kill()
                self.assertEqual(broker.wait(timeout=3), -signal.SIGKILL)
                self.assertTrue(all(_exited(identity) for identity in identities))
            finally:
                broker.kill()
                for identity in identities:
                    os.close(identity)

    def test_saturated_pool_refuses_excess_and_reuses_capacity_after_exit(self):
        original = _fixture(7)
        left, first = socket.socketpair()
        right, second = socket.socketpair()
        with _pool(2) as pool, left, right, first, second, patch.object(execution, "Popen", pool.start_guest):
            workers = [_launch(pool, first), _launch(pool, second)]
            self.assertNotEqual(workers[0].pid, workers[1].pid)
            for _ in range(128):
                with self.assertRaises(WorkerUnavailable):
                    _fixture(7)
            self.assertTrue(all(worker.poll() is None for worker in workers))
            for worker in workers:
                worker.kill()
                self.assertEqual(worker.wait(3), -signal.SIGKILL)
            self.assertEqual(_fixture(7), original)

    def test_parallel_calls_have_distinct_fresh_children_and_exact_values(self):
        lock = Lock()
        launches = set()
        with _pool(2) as pool:
            def launch(*args, **kwargs):
                guest = pool.start_guest(*args, **kwargs)
                with lock:
                    self.assertNotIn(guest.pid, launches)
                    launches.add(guest.pid)
                return guest

            with patch.object(execution, "Popen", launch), ThreadPoolExecutor(2) as threads:
                operations = list(threads.map(_fixture, range(1, 41)))
            self.assertEqual(len(launches), 40)
            self.assertEqual([receipt["receipt"]["output"] for receipt, _, _ in operations],
                             [f"{word:064x}" for word in range(1, 41)])
            self.assertTrue(all(accounts == {_OWNER, _TARGET} and slots == {(_TARGET, "0" * 64)}
                                for _, accounts, slots in operations))

    def test_limit_exhaustion_rejects_and_followup_is_unchanged(self):
        original = _fixture(29)
        gas_exhaustion = _fixture(29, gas=1)
        self.assertEqual(gas_exhaustion[0]["receipt"]["outcome"], "reverted")
        with _pool() as pool, patch.object(execution, "Popen", pool.start_guest):
            self.assertEqual(_fixture(29, gas=1), gas_exhaustion)
            with patch.object(execution, "MAX_STATE_REPLY_BYTES", 4), self.assertRaises(WorkerUnavailable):
                _fixture(29)
            self.assertEqual(_fixture(29), original)


if __name__ == "__main__":
    unittest.main()
