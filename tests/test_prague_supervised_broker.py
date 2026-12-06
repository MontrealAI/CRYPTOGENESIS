"""Compare the qualification-only launcher seam to issued Prague V5."""

from importlib.util import find_spec
import os
import signal
import sys
import unittest

from qualification import prague_supervised_broker as broker
from qualification.prague_live_launcher import operator_launcher
from sovereign_compute import evm, prague_state_execution as issued
from sovereign_compute.isolated_vm import WorkerUnavailable


SPECIFICATION = (
    "a0910ebb52d271dac6e878c753bcf14b75d72931d390b3e24d9bf4dfe61de4304c4953c73c250b93087f60e64e2047c1"
    ":3d328ee45b275a37bb7fe2936a6b43c25ccf797f36ccfc4ac72b20fe1c92aec4f596bdeb27c58a42120150804f79ac39"
)
DEPENDENCIES = (
    "2388928b81ee7939815ef8a7846aa2482d8258ee3264cfa43f517cad1068ea0ea701251ed33154ca02e6aa18bad8731e"
    ":0d4cb22cf519fd0c36764af51214ca078954c22b229c5f9db6537586d763bd538d15935720555ad827e23e6bf34c4155"
)
OWNER = evm.native_address(1)
TARGET = "0a" * 20
SLOT = "0" * 64
READ_CODE = "60005460005260206000f3"
INCREMENT_CODE = "6000546001018060005560005260206000f3"


def run(exchange, word, *, write=False, on_account_read=None):
    request = {"actor": 1, "chain": "1" * 193, "tip": "2" * 193, "height": 17,
               "timestamp": 1796400000, "static": not write,
               "message": {"to": TARGET, "gas": 100_000, "value": 0, "data": ""}}
    accounts = {
        OWNER: {"nonce": 7, "balance": 10_000_000},
        TARGET: {"nonce": 1, "balance": 0, "storage_count": 1,
                 "code": INCREMENT_CODE if write else READ_CODE},
    }

    def account(address):
        if on_account_read is not None:
            on_account_read()
        return accounts.get(address)

    def slot(address, key):
        return f"{word:064x}" if (address, key) == (TARGET, SLOT) else None

    return exchange(request, account, slot)


@unittest.skipUnless(sys.platform == "linux" and hasattr(os, "pidfd_open")
                     and hasattr(signal, "pidfd_send_signal") and find_spec("ethereum") is not None,
                     "requires the pinned Linux Prague environment")
class PragueSupervisedBrokerTests(unittest.TestCase):
    def test_stock_and_supervised_match_issued_read_and_write(self):
        self.assertEqual(issued.specification(), SPECIFICATION)
        self.assertEqual(issued.dependencies(), DEPENDENCIES)
        issued_launcher = issued.Popen
        with broker.supervised(specification=SPECIFICATION, dependencies=DEPENDENCIES) as supervised:
            for write in (False, True):
                for word in (7, 31):
                    with self.subTest(write=write, word=word):
                        stock = run(issued._exchange, word, write=write)
                        self.assertEqual(stock[1:], ({OWNER, TARGET}, {(TARGET, SLOT)}))
                        self.assertEqual(stock[0]["receipt"]["output"], f"{word + int(write):064x}")
                        self.assertEqual(run(broker.exchange, word, write=write), stock)
                        self.assertEqual(run(supervised, word, write=write), stock)
        self.assertIs(issued.Popen, issued_launcher)

    def test_saturation_refuses_and_stock_stays_available(self):
        stock = run(issued._exchange, 19)
        capacity_checked = False
        with broker.supervised(specification=SPECIFICATION, dependencies=DEPENDENCIES) as supervised:
            def while_busy():
                nonlocal capacity_checked
                if not capacity_checked:
                    with self.assertRaisesRegex(WorkerUnavailable, "authenticated Prague worker unavailable"):
                        run(supervised, 23)
                    capacity_checked = True

            self.assertEqual(run(supervised, 19, on_account_read=while_busy), stock)
            self.assertTrue(capacity_checked)
            self.assertEqual(run(supervised, 19), stock)
            self.assertEqual(run(issued._exchange, 19), stock)

    def test_unavailable_explicit_launcher_never_falls_back(self):
        def unavailable(*args, **kwargs):
            raise OSError("qualification-only launch refusal")

        def attempt(request, accounts, slots):
            return broker.exchange(request, accounts, slots, start_worker=unavailable)

        with self.assertRaises(WorkerUnavailable) as caught:
            run(attempt, 7, on_account_read=lambda: self.fail("refused launch reached the broker"))
        self.assertEqual(str(caught.exception.__cause__), "qualification-only launch refusal")

    def test_invalid_profile_pin_does_not_open_a_supervisor(self):
        with self.assertRaises(OSError):
            with broker.supervised(specification="0" * 193, dependencies=DEPENDENCIES):
                self.fail("an altered governed profile pin opened the launcher")

    def test_live_launcher_recovers_after_an_interrupted_guest(self):
        stock_launcher = issued.Popen
        stock = run(issued._exchange, 27, write=True)
        with operator_launcher(1):
            slot = issued.Popen.supervisor.slots[0]

            def interrupt_read():
                with self.assertRaises(WorkerUnavailable):
                    run(issued._exchange, 31)
                slot.active.kill()

            with self.assertRaises(WorkerUnavailable):
                run(issued._exchange, 27, write=True, on_account_read=interrupt_read)
            self.assertIsNone(slot.active)
            self.assertEqual(run(issued._exchange, 27, write=True), stock)
        self.assertIs(issued.Popen, stock_launcher)

    def test_live_launcher_uses_bounded_stock_after_supervisor_exit(self):
        stock = run(issued._exchange, 37, write=True)
        with operator_launcher(1):
            supervisor = issued.Popen.supervisor.slots[0].process
            supervisor.kill()
            supervisor.wait(timeout=5)

            def check_bound():
                with self.assertRaises(WorkerUnavailable):
                    run(issued._exchange, 41)

            with self.assertLogs("qualification.prague_live_launcher", "WARNING"):
                self.assertEqual(run(issued._exchange, 37, write=True, on_account_read=check_bound), stock)
            self.assertEqual(run(issued._exchange, 37, write=True), stock)


if __name__ == "__main__":
    unittest.main()
