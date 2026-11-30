from gzip import decompress
from itertools import combinations
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import policy_foundry as foundry, portfolio_dependencies as incumbent, threat_graph as graph
from cryptogenesis.archive import verify_archive
from cryptogenesis.ledger import Ledger, make_genesis, make_policy
from cryptogenesis.node import NodeError
from cryptogenesis.sovereign_portfolio import HASH, LATTICE, RSA
from cryptogenesis.wallet import new_keys, read_json


FIXTURES = Path(__file__).parent / "fixtures" / "historical"


class ThreatGraphTests(unittest.TestCase):
    def test_pinned_archives_adopt_deployed_thresholds_and_retirements(self):
        entries = read_json(FIXTURES / "manifest.json")["archives"]
        for item in entries:
            with self.subTest(item=item["name"]), tempfile.TemporaryDirectory() as root:
                archive = Path(root) / "ledger.jsonl"
                archive.write_bytes(decompress((FIXTURES / item["archive"]).read_bytes()))
                ledger = verify_archive(archive, expected_chain_id=item["chain_id"], expected_tip=item["tip"])
                report = graph.ThreatGraph(ledger, "alice").export()
                self.assertEqual(report["height"], item["height"])
                self.assertEqual(report["retired_families"], ledger.state["retired_families"])
                self.assertEqual(report["enrollments"]["spend:alice"]["threshold"],
                                 ledger.state["accounts"]["alice"]["policy"]["threshold"])
                expected = incumbent.matrix(ledger, "alice")["scenarios"]
                for name, comparator in (("healthy", "normal"), ("correlated-classical-compromise", "shor"),
                                         ("module-lattice-compromise", "lattice"), ("hash-signature-compromise", "hash-signatures")):
                    current = report["incidents"][name]["current"]
                    old = expected[comparator]["policies"]["ledger"]
                    self.assertEqual(current["clean_spend_and_quorum_available"],
                                     old["honest_transaction_authorization_and_quorum"])
                    self.assertEqual(current["conditional_honest_quorum_intersection"],
                                     old["consensus_safety_from_honest_intersection"])
                    self.assertEqual(current["scoped_accounts_outside_ownership_bound"],
                                     len(old["funded_accounts_outside_ownership_safety"]))
                with self.assertRaisesRegex(NodeError, "trusted final checkpoint"):
                    graph.load_graph(archive, "alice", item["chain_id"], "wrong")

    def test_native_immutable_dual_pq_policy_and_shared_trust(self):
        algorithms = ("ml-dsa-65", "slh-dsa-sha2-128f")
        from cryptogenesis.crypto import OpenSSLCrypto
        backend = OpenSSLCrypto()
        enrollments = [make_policy(new_keys(backend, algorithms).values()) for _ in range(5)]
        genesis = make_genesis({"alice": {"balance": 10, "policy": enrollments[0]}},
                               {f"v{i}": policy for i, policy in enumerate(enrollments[1:])}, pq_only=True)
        compiled = graph.ThreatGraph(Ledger(genesis, backend), "alice")
        report = compiled.export()
        self.assertEqual(report["history_verification_requires"], [graph.CHECKPOINT, graph.COMMITMENT, graph.VERIFIER])
        self.assertEqual(report["abstract_minimal_ownership_compromise_sets"], [[graph.LATTICE, graph.HASH]])
        self.assertTrue(report["incidents"]["correlated-classical-compromise"]["current"]["clean_spend_and_quorum_available"])
        for family, scenario in ((LATTICE, "module-lattice-compromise"), (HASH, "hash-signature-compromise")):
            result = report["incidents"][scenario]
            self.assertFalse(result["one_family_retirement"][family]["native_admissible"])
            self.assertTrue(result["current"]["spend"]["compromise_within_policy_bound"])
            self.assertFalse(result["current"]["clean_spend_and_quorum_available"])
        self.assertEqual(report["incidents"]["shared-verifier-integrity-unknown"]["status"], "outside-verified-model")
        self.assertEqual(report["incidents"]["checkpoint-trust-lost"]["historical_claim"], "requires-new-independent-trust")
        self.assertEqual(report["incidents"]["shared-signing-service-unavailable"]["current"]["available_validator_count"], 0)
        self.assertIn(RSA, compiled._affected_families((graph.SHOR,)))
        comparison = foundry.qualify(compiled)
        self.assertTrue(comparison["actual_pq_pair_profile_applicable"])
        self.assertEqual(comparison["decision"], "retain-certified-policy")
        self.assertIsNone(comparison["deployment_candidate"])

    def test_synthesis_matches_independent_finite_truth_table(self):
        labels = frozenset((LATTICE, HASH, foundry.RESERVE))
        subsets = tuple(frozenset(items) for size in range(len(labels) + 1) for items in combinations(labels, size))
        for universe in range(1 << len(subsets)):
            admitted_threats = tuple(threat for index, threat in enumerate(subsets) if universe & (1 << index))
            policy = foundry.synthesize(labels, 2, admitted_threats)
            for available in subsets:
                # An available set is itself the largest permitted argument.
                # If it is contained in a compromise, no subset can be safe.
                expected = len(available) >= 2 and not any(available <= threat for threat in admitted_threats)
                self.assertEqual(foundry.evaluate(policy, frozenset(), available)["authorized_clean_combination_available"],
                                 expected)

    def test_correlated_model_neither_relaxes_safety_nor_claims_redundancy(self):
        independent = foundry.reserve_profile(shared_assumption=False)
        shared = foundry.reserve_profile(shared_assumption=True)
        self.assertTrue(independent["one_family_loss_coverage"])
        self.assertTrue(all(not result["can_tolerate_each_further_single_family_loss"]
                            for result in independent["recovery_after_single_loss"].values()))
        self.assertFalse(shared["one_family_loss_coverage"])
        self.assertEqual(shared["equivalent_simpler_policy"], "two-assumption-groups")
        self.assertTrue(shared["comparators"]["synthesized"]["incident_results"][
            "shared-lattice-and-reserve-assumption"]["safe_under_incident"])
        self.assertFalse(shared["comparators"]["flat-two-of-three"]["incident_results"][
            "shared-lattice-and-reserve-assumption"]["safe_under_incident"])
