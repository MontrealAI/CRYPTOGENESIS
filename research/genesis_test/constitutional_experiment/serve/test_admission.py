"""Local startup and reconciliation acceptance tests. No network or signer."""
import tempfile
import unittest
from pathlib import Path
from . import operate, client


class Startup(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data, self.wrapping, self.exchange = [Path(temporary.name) / key
                                                  for key in ("data", "wrapping", "public")]
        for d in (self.data, self.wrapping, self.exchange):
            d.mkdir()
        self.owner = {"test": "offline"}

    def gate(self, seat="node1", owner=None):
        operate.startup_gate(seat, self.data, self.wrapping, self.exchange, owner or self.owner)

    def test_blank_is_not_permission(self):
        with self.assertRaises(ValueError):
            self.gate()
        operate.provision("node1", self.wrapping, self.owner)
        with self.assertRaises(ValueError):
            self.gate("node2")
        with self.assertRaises(ValueError):
            self.gate(owner={"test": "other"})
        self.gate()
        self.assertFalse(list(self.wrapping.iterdir()))
        with self.assertRaises(ValueError):
            self.gate()

    def test_partial_startup_requires_recovery(self):
        operate.provision("node1", self.wrapping, self.owner)
        (self.exchange / "experiment.json").touch()
        with self.assertRaises(ValueError):
            self.gate()
        with self.assertRaises(ValueError):
            operate.provision("node1", self.wrapping, self.owner)

    def test_pending_wallet_stops_before_transport(self):
        (self.data / "intent-0").touch()
        with self.assertRaisesRegex(ValueError, "unresolved"):
            client.send(None, None, self.data, self.wrapping, None, 1)
        (self.data / "intent-2").touch()
        with self.assertRaisesRegex(ValueError, "missing durable intent"):
            client.reconcile(None, None, self.data, self.wrapping, None)
