"""Check the dedicated replay opt-in and failure cleanup contract."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.ledger import LedgerError
from qualification import native_observer_replay as replay, prague_supervised_broker as broker
from sovereign_compute import prague_state_execution as issued


class NativeObserverReplayTests(unittest.TestCase):
    def test_main_hands_off_to_isolated_verifier(self):
        with patch.object(replay.os, "execv") as execute:
            replay.main(["--help"])
        execute.assert_called_once_with(
            sys.executable, [sys.executable, "-I", "-B", "-m", replay.MODULE, "--help"])

    def test_supervisor_requires_explicit_mode_and_pins(self):
        base = ["--genesis", "genesis.json", "--seals", "seals", "--expected-chain-id", "pin",
                "--expected-height", "43", "--expected-tip", "tip", "--expected-state-root", "state"]
        for flags in (["--execution", "supervised"], ["--supervisor-pins", "pins.json"]):
            with self.subTest(flags=flags), patch.object(replay, "_replay") as run:
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as refused:
                    replay._isolated_main([*base, *flags])
                self.assertEqual(refused.exception.code, 2)
                run.assert_not_called()
        with patch.object(replay, "_replay", return_value={}) as run, redirect_stdout(StringIO()):
            self.assertEqual(replay._isolated_main(base), 0)
        self.assertEqual(run.call_args.args[0].execution, "stock")

    def test_worker_pins_reject_altered_source_or_dependencies(self):
        module = Path(replay.__file__)
        pins = {"specification": issued.specification(), "dependencies": issued.dependencies()}
        for name, file in (("broker_sha256", "prague_supervised_broker.py"),
                           ("supervisor_sha256", "prague_worker_supervisor.py")):
            pins[name] = sha256(module.with_name(file).read_bytes()).hexdigest()
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "pins.json"
            path.write_text(json.dumps(pins), encoding="utf-8")
            self.assertEqual(replay._load_pins(path), pins)
            for field, value in pins.items():
                with self.subTest(field=field):
                    path.write_text(json.dumps({**pins, field: "0" * len(value)}), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        replay._load_pins(path)

    def test_failed_replay_restores_worker_binding_and_closes_pool(self):
        original = issued._exchange
        events = []

        @contextmanager
        def supervisor(*, specification, dependencies):
            events.append("opened")
            try:
                yield lambda *args: {"limit": True}
            finally:
                events.append("closed")

        with patch.object(broker, "supervised", supervisor), self.assertRaisesRegex(LedgerError, "terminal"):
            with replay._broker({"specification": "spec32", "dependencies": "dep32"}) as counts:
                self.assertIsNot(issued._exchange, original)
                self.assertEqual(issued._exchange({}, None, None), {"limit": True})
                self.assertEqual(counts["supervised_exchanges"], 1)
                raise LedgerError("wrong terminal")
        self.assertIs(issued._exchange, original)
        self.assertEqual(events, ["opened", "closed"])


if __name__ == "__main__":
    unittest.main()
