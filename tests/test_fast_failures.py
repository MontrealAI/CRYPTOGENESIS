"""Read back the offline TEST fixture. These assertions confer no live credit."""
from copy import deepcopy
import json
from unittest import TestCase

from scripts.scale_test import fast_failures as fast


def load(name):
    return json.loads((fast.HERE / "receipts" / name).read_bytes())


class FastFailureTests(TestCase):
    def setUp(self):
        self.result = load("fast-failures.json")

    def test_input_pins_and_no_live_or_scale_credit(self):
        self.assertEqual(self.result["script_sha256"], fast.digest(fast.HERE / "fast_failures.py"))
        self.assertEqual(self.result["pinned_inputs"], fast.PINS)
        for name, pin in fast.PINS.items():
            self.assertEqual(fast.digest(fast.HERE / name), pin)
        self.assertEqual(self.result["artifact_16590156621_sha256"], fast.ARCHIVE)
        self.assertEqual(self.result["wheel_sha256"], fast.WHEEL)
        self.assertEqual(self.result["libcrypto_sha256"], fast.PROVIDER)
        self.assertIs(self.result["admission_authorized"], False)
        for key in ("live_performers", "live_included_identities", "qualifying_trials", "kernel_oom_delta"):
            self.assertEqual(self.result[key], 0)
        denied = fast.cap.evaluate(2, [], [self.result, self.result], verified_hosts=set(),
                                   verified_trials={fast.cap.fingerprint(self.result)})
        self.assertFalse(denied["capacity_pass"])
        self.assertEqual(denied["accepted_trial_count"], 0)

    def test_historical_prefixes_and_duplicate_store_open_stay_adverse(self):
        h444 = load("h444-input.json")
        h482 = load("parked-h482.json")
        self.assertFalse(h444["gate_pass"])
        self.assertFalse(h482["original"]["qualified"])
        self.assertEqual(h482["original"]["repeat"], "skipped")
        # Both isolated public replays met the deadline. Only the second
        # avoided opening and reading the native history twice.
        old, new = h482["before"], h482["after"]
        self.assertTrue(old["within_100s"])
        self.assertEqual(old["tip"], new["tip"])
        with self.assertRaises(ValueError):
            fast.check_restart(old, 482, new["tip"])
        fast.check_restart(new, 482, old["tip"])

    def test_reject_changed_parked_authority_tip_history_or_timing(self):
        observed = self.result["replay"]["parked_restart"]
        fast.check_restart(observed, 38, observed["tip"])
        for name, value in (("tip", "old"), ("active", True), ("signing", True), ("active", None),
                            ("height", 37), ("visible_ms", 100001), ("visible_ms", True),
                            ("within_100s", False)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                fast.check_restart({**observed, name: value}, 38, observed["tip"])
        for stage in observed["calls"]:
            altered = deepcopy(observed)
            altered["calls"][stage] += 1
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                fast.check_restart(altered, 38, observed["tip"])

    def test_installed_fixture_coverage_and_reservation_boundary(self):
        replay = self.result["replay"]
        self.assertEqual(replay["terminal_height"], 41)
        self.assertEqual((replay["original_performers"], replay["original_included_identities"]), (9, 8))
        self.assertEqual((replay["performed_duties"], replay["included_duties"]), (98, 78))
        self.assertEqual(replay["alternate_subsets"], 20)
        self.assertEqual(replay["legacy_first_refused_height"], 35)
        self.assertEqual(replay["synthetic_occupied_bytes"] + replay["compact_public_bytes"], 335544320)
        self.assertEqual(replay["legacy_public_bytes"] - replay["compact_public_bytes"], 4003630)
        self.assertTrue(replay["atomic_refusal_after_reopen"] and replay["duplicate_free"])

    def test_bounded_retention_and_recorded_kernel_kills_are_separate(self):
        memory = self.result["memory"]
        self.assertEqual(memory["released_per_height"]["heights"], 41)
        self.assertFalse(memory["released_per_height"]["stopped_at_threshold"])
        self.assertTrue(memory["deliberately_retained"]["stopped_at_threshold"])
        refused = self.result["rejected_diagnostic_variants"]
        for comment, pss, before, after in fast.OOM_CASES:
            self.assertLess(pss, fast.cap.LIMITS["peak_pss_kib"])
            self.assertEqual(refused["metrics"][f"oom_184_{comment}"],
                             dict(kernel_oom_kills=after-before, peak_pss_kib=pss))
        self.assertEqual(refused["metrics"]["proof_overflow"]["shared_pool_bytes"], fast.cap.PROOF_BYTES + 1)
        self.assertEqual(set(refused["parked_restart"]), {"timeout", "signing", "stale_tip", "incomplete"})
