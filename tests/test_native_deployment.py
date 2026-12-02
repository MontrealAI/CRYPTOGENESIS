"""Controls for the declared deployment model and public certificate checks."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification.native_deployment import _check_leaf, _planned_endpoint, simulate
from qualification.peer_tls_fixture import lab_transport


class NativeDeploymentTests(unittest.TestCase):
    def test_path_only_partition_preserves_host_count_and_loses_quorum(self):
        validators = ("a", "b", "c", "d")
        plan = {
            "validators": {name: {"provider": name} for name in validators},
            "witnesses": {"w1": {"provider": "a"}, "w2": {"provider": "b"}},
            "custodians": {"c1": {"provider": "a"}, "c2": {"provider": "b"}},
            "pin_distributors": {"p1": {"provider": "a"}, "p2": {"provider": "b"}},
            "validator_paths": {source: {target: ["link-" + target] for target in validators if source != target}
                                for source in validators},
            "joint_losses": [["a", "b"]],
        }
        plan["validator_paths"]["a"]["c"] = ["shared"]
        plan["validator_paths"]["a"]["d"] = ["shared"]
        plan["validator_paths"]["b"]["c"] = ["shared"]
        plan["validator_paths"]["b"]["d"] = ["shared"]
        report = simulate(plan, 3, 1, 1)
        shared = next(case for case in report["single"] if case["lost"] == ["shared"])
        self.assertEqual(shared["validator_hosts_remaining"], 4)
        self.assertEqual(len(shared["direct_validator_group"]), 2)
        self.assertEqual(shared["deficits"], ["validators"])
        self.assertEqual(set(report["joint"][0]["deficits"]), {"validators", "witnesses", "custodians", "pin_distributors"})
        plan["joint_losses"].append(["a", "undeclared"])
        with self.assertRaisesRegex(ValueError, "invalid or duplicate compound outage"):
            simulate(plan, 3, 1, 1)

    def test_public_leaf_controls_require_the_pinned_name_and_ca(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = lab_transport(root / "first", {"first": 7410})
            second = lab_transport(root / "second", {"second": 7411})
            credential = first.credentials["first"]
            valid = first.endpoints["first"].name
            _check_leaf(credential.certificate, credential.ca, valid)
            with self.assertRaisesRegex(ValueError, "exact DNS"):
                _check_leaf(credential.certificate, credential.ca, "other.test")
            with self.assertRaisesRegex(ValueError, "does not verify"):
                _check_leaf(credential.certificate, second.credentials["second"].ca, valid)

    def test_lab_loopback_is_separate_from_a_planned_overlay_endpoint(self):
        for address in ("127.2.1.1", "0.0.0.0", "::1", "::ffff:127.0.0.1", "ff02::1", "169.254.1.1"):
            self.assertFalse(_planned_endpoint(address), address)
        self.assertTrue(_planned_endpoint("10.20.1.1"))


if __name__ == "__main__":
    unittest.main()
