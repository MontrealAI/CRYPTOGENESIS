"""Admission tests. No scope, signer, client, endpoint or live campaign is started."""
from pathlib import Path
import resource
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import operations as op


class Layout(unittest.TestCase):
    def test_rungs_and_non_rung(self):
        for n in (7, 25, 37, 49, 50, 64, 100, 256, 512, 1024, 1537, 2048, 4096):
            self.assertEqual(op.assess(n, n, 1, n, 1, "rotating"), [])
            full = op.assess(n, n, 1, n, 1, "full")
            self.assertEqual(bool(full), n > 49)
            if full:
                self.assertIn("full TEST genesis", full[0])

    def test_invalid_numbers(self):
        for value in (False, 0, -3, "7", 4.0):
            for position in range(5):
                args = [25, 25, 1, 25, 1, "full"]
                args[position] = value
                self.assertIn("positive integer", op.assess(*args)[0])
        self.assertTrue(op.assess(3, 3, 1, 3, 1, "full"))
        self.assertTrue(op.assess(6, 6, 1, 6, 1, "rotating"))
        self.assertTrue(op.assess(25, 25, 1, 25, 1, "other"))

    def test_distinct_holds(self):
        errors = op.assess(25, 4, 3, 2, 6, "full")
        self.assertEqual(len(errors), 4)
        for phrase in ("peer states", "custody", "EL/BN", "slashing"):
            self.assertTrue(any(phrase in e for e in errors))

    def test_multi_committee_is_reader_limit(self):
        self.assertFalse(op.assess(8191, 8191, 1, 8191, 1, "rotating"))
        errors = op.assess(8192, 8192, 1, 8192, 1, "rotating")
        self.assertIn("verifier", errors[0])
        self.assertIn("assigns 2", errors[0])


class Allowance(unittest.TestCase):
    def test_workers_preserve_network_and_history(self):
        source = (Path(__file__).resolve().parents[2] / "workload184/eth_net.py").read_text()
        text = op.eth_launcher(source, 16)
        for k in ("GOMAXPROCS", "RAYON_NUM_THREADS", "TOKIO_WORKER_THREADS"):
            self.assertEqual(text.count(f"{k}='16'"), 1)
            text = text.replace(f"{k}='16'", f"{k}='2'")
        self.assertEqual(text, source)
        self.assertEqual(op.eth_launcher(source, 2), source)
        self.assertRaises(ValueError, op.eth_launcher, source.replace("GOMAXPROCS='2'", "GOMAXPROCS='4'"), 16)
        self.assertRaises(ValueError, op.eth_launcher, source, True)
        self.assertRaises(ValueError, op.eth_launcher, source, 0)

    def limits(self, *, n=25, free=80, available=112, nofile=128, ancestor=None):
        cfg = dict(min_free=50, growth=32, stop_free=12, memory=96, min_available_outside_budget=16)
        scope = {"pids.max": "512", "pids.current": "1", "cpu.max": "max 100000"}
        return op._capacity(n, cfg, free, available, nofile, [("scope", scope), ("ancestor 1", ancestor or {})])

    def test_positive_and_margins(self):
        self.assertEqual(self.limits(), [])
        self.assertEqual(self.limits(ancestor={"pids.max":"53", "pids.current":"2"}), [])
        self.assertEqual(self.limits(nofile=resource.RLIM_INFINITY), [])
        self.assertIn("task slots", self.limits(n=256, nofile=2048)[0])
        self.assertIn("descriptor", self.limits(nofile=27)[0])
        self.assertIn("MemAvailable", self.limits(available=111)[0])
        self.assertIn("SSD", self.limits(free=49)[0])

    def test_hidden_parent_limits(self):
        errors = self.limits(ancestor={"cpu.max": "150000 100000", "pids.max": "56", "pids.current": "6",
                                       "memory.high": "88", "memory.max": "90"})
        self.assertEqual(len(errors), 4)
        self.assertTrue(all("ancestor 1" in e for e in errors))

    def test_dependency_failure_redaction(self):
        with patch.object(op, "import_module", side_effect=ImportError("/private/operator/path")):
            errors = op._installation()
        self.assertTrue(any("Wasmtime" in e for e in errors))
        self.assertTrue(any("py_ecc" in e for e in errors))
        self.assertFalse(any("/private/" in e for e in errors))

    def test_installed_drift_and_missing_tls(self):
        fake = SimpleNamespace(VALIDATORS=4, COMPONENT_TEST_LIMIT=50, RemoteComponentNetwork=True,
                               engine=lambda: None, G2ProofOfPossession=True, Web3=True, Account=True,
                               HexaryTrie=True)
        with patch.object(op, "import_module", return_value=fake), patch.object(op.shutil, "which", return_value=None):
            errors = op._installation()
        self.assertEqual(len(errors), 2)
        self.assertIn("OpenSSL", errors[0])
        self.assertIn("bounds differ", errors[1])

    def test_non_target_refused_before_loading(self):
        with patch.object(op.platform, "freedesktop_os_release", return_value={"ID":"debian"}), \
                patch.object(op, "_installation") as probe:
            self.assertIn("Ubuntu", op.preflight(Path("/"), {})[0])
            probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
