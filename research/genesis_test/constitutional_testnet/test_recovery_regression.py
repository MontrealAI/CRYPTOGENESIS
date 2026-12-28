"""The elapsed rehearsal cannot pass on a truncated or stalled trace."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from qualification_gaps import recovery_regression


class RecoveryTrace(unittest.TestCase):
    def setUp(self):
        self.trace = dict(backend="EVP", height=123, seconds=254, partition_pause_ms=8000,
                          finality_gaps_ms=[2000]*4 + [9500] + [2000]*118,
                          max_finality_gap_ms=9500, restarts=13, rolling_recovery=[
            dict(seat=("seat-0", "seat-2", "seat-1", "seat-3")[i%4], stopped_height=h, offline_final_height=h+1,
                 rejoined_height=h+2, stop_ms=10, offline_payment_ms=1100,
                 boot_ms=1300, catchup_observed_ms=1500)
            for i, h in enumerate(range(10,121,10))])

    def test_hosted_timing_and_contradictions(self):
        # Timing fields from the 4f9d2615 run, not a live acceptance record.
        # https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52007395041/job/160801456692
        actual = json.loads(Path(__file__).with_name("h123-timing.json").read_bytes())
        self.assertEqual((actual["height"], actual["restarts"]), (123, 13))
        self.assertEqual(sum(actual["finality_gaps_ms"]), 225664)
        for original in (self.trace, actual):
            recovery_regression(original)
            gaps = original["finality_gaps_ms"]
            for field, value in (("partition_pause_ms", gaps[4] + 1),
                                 ("partition_pause_ms", 7999),
                                 ("partition_pause_ms", 8000.0),
                                 ("seconds", 120), ("seconds", float(original["seconds"]))):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    recovery_regression(dict(original, **{field: value}))
            with self.assertRaises(ValueError):
                recovery_regression(dict(original, height=122, finality_gaps_ms=gaps[:-1]))
            for index, row in enumerate(original["rolling_recovery"]):
                h = row["stopped_height"]
                for field, limit in (("stop_ms", gaps[h] - row["offline_payment_ms"]),
                                     ("catchup_observed_ms", gaps[h+1] + gaps[h+2])):
                    with self.subTest(height=h, field=field):
                        changed = deepcopy(original)
                        changed["rolling_recovery"][index][field] = limit + 1
                        recovery_regression(changed)
                        changed["rolling_recovery"][index][field] += 1
                        with self.assertRaises(ValueError):
                            recovery_regression(changed)
                changed = deepcopy(original)
                changed["rolling_recovery"][index]["seat"] = original["rolling_recovery"][index-1]["seat"]
                with self.subTest(height=h), self.assertRaises(ValueError):
                    recovery_regression(changed)

    def test_regression(self):
        recovery_regression(self.trace)
        self.trace["rolling_recovery"][-1]["catchup_observed_ms"] = 90000
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_unobserved_seat(self):
        for row in self.trace["rolling_recovery"]:
            row["seat"] = "seat-0"
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_truncated(self):
        self.trace["rolling_recovery"].pop()
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_stall(self):
        self.trace["finality_gaps_ms"][120] = self.trace["max_finality_gap_ms"] = 91000
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_noninteger_restart_count(self):
        self.trace["restarts"] = float(self.trace["restarts"])
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_whole_heights_only(self):
        self.trace["rolling_recovery"][0]["offline_final_height"] = 11.0
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_missing_payment(self):
        self.trace["rolling_recovery"][0]["offline_final_height"] = 12
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)


class IntegratedRecovery(unittest.TestCase):
    """Rehearsal status must match both wallets, observers and the enrolled TEST variant."""

    @staticmethod
    def results():
        import hashlib
        import json
        from pathlib import Path
        from build_authority import INSTALLED_TEST

        here = Path(__file__).resolve().parent
        data = json.loads((here / "browser-fixture-receipt.json").read_bytes())
        ipfs = json.loads((here / "ipfs-fixture-receipt.json").read_bytes())
        register = (here / "constitution-parity-register.json").read_bytes()
        data.update(
            schema="sovereign.constitutional-testnet.native-rehearsal.v888.1",
            native_test_payments=3, native_variant_sha256=INSTALLED_TEST.copy(),
            native_authority_drill=dict(register_sha256=hashlib.sha256(register).hexdigest()),
            elapsed_trial=dict(independent_custody=False, live_qualification="HOLD"),
            ipfs_peer_qualification=ipfs["ipfs_peer_qualification"],
            browser_ui_qualification=dict(
                verified_receipts=4, languages=["en-CA", "fr-CA"],
                cross_network_receipt_or_profile_refusals=6, public_deployment=False,
                browser_signing_or_recovery="NOT TESTED"),
            integrated_recovery=dict(
                fresh_observer_processes=2, cold_ipfs_observers=2, origin_offline=True,
                restored_wallet_packets=2, live_qualification="HOLD", authorization="NONE"))
        return data

    def test_complete_results(self):
        from qualification_gaps import integrated_recovery
        integrated_recovery(self.results())

    def test_stock_ledger_is_not_the_installed_successor(self):
        from build_authority import TEST
        from qualification_gaps import integrated_recovery
        data = self.results()
        data["native_variant_sha256"] = TEST.copy()
        with self.assertRaisesRegex(ValueError, "native_variant_sha256"):
            integrated_recovery(data)

    def test_conflicting_results(self):
        from qualification_gaps import integrated_recovery
        for section, key, value in (
            (None, "receipt_verification", "0/2 FAIL"),
            (None, "native_finality", "1-of-4"),
            (None, "keyless_cold_node_restore", "0/2 FAIL"),
            (None, "operational_keys_exported", True),
            (None, "wallet_encrypted_restore", "0/2 FAIL"),
            (None, "duplicate_payment", "0/2 REFUSED"),
            ("supply_atoms", "constitutional_fixture", "1000000000000000001"),
            ("native_variant_sha256", "ledger.py", "0"*64),
            ("native_authority_drill", "register_sha256", "0"*64),
            ("integrated_recovery", "restored_wallet_packets", 0),
            ("integrated_recovery", "authorization", "UNEXPECTED"),
            ("browser_module_qualification", "verified_receipts", 0),
            ("browser_ui_qualification", "languages", ["en-CA"]),
            ("browser_ui_qualification", "verified_receipts", 4.0),
            ("browser_ui_qualification", "cross_network_receipt_or_profile_refusals", 0),
            ("ipfs_peer_qualification", "native_replays", 0),
            ("ipfs_peer_qualification", "fresh_reader_after_origin_loss", "FAIL"),
            ("elapsed_trial", "independent_custody", True),
            ("elapsed_trial", "live_qualification", "UNEXPECTED"),
        ):
            with self.subTest(section=section, key=key):
                data = self.results()
                record = data[section] if section else data
                record[key] = value
                with self.assertRaises(ValueError):
                    integrated_recovery(data)
                del record[key]
                with self.assertRaises(ValueError):
                    integrated_recovery(data)
