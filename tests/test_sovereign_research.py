"""Research acceptance and dependency controls over authenticated public history."""

from copy import deepcopy
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from cryptogenesis import archive, codec, crypto, ledger, sovereign_research as research
from cryptogenesis.frontier_adapter import PINS, connect
from cryptogenesis.frontier_research import retain, retained


def fixture(root):
    backend = crypto.OpenSSLCrypto()
    algorithms = crypto.DEFAULT_ALGORITHMS[:2]
    credentials = {name: [backend.generate(name_algorithm) for name_algorithm in algorithms]
                   for name in ("alice", "validator1", "validator2", "validator3", "validator4")}
    genesis = ledger.make_genesis(
        {"alice": {"balance": 7, "policy": ledger.make_policy(credentials["alice"])}},
        {name: ledger.make_policy(keys) for name, keys in credentials.items() if name != "alice"},
    )
    state = ledger.Ledger(genesis, backend)
    blocks = []
    for _ in range(3):
        body = state.prepare_block([])
        certificate = {
            name: {key.algorithm: backend.sign(key, ledger.block_message(body)) for key in keys}
            for name, keys in credentials.items() if name in {"validator1", "validator2", "validator3"}
        }
        block = {"body": body, "certificate": certificate}
        state.commit(block)
        blocks.append(block)
    history = root / "archive.jsonl"
    archive.write_archive(history, genesis, blocks)
    anchor = root / "checkpoint.json"
    checkpoint = {"schema": 1, "chain_id": state.chain_id, "height": state.height, "block_id": state.tip}
    anchor.write_bytes(codec.canonical(checkpoint))
    return history, anchor, checkpoint


class SovereignResearchTests(unittest.TestCase):
    def test_prefix_replays_without_any_terminal_signature_work(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            historical, anchor, expected = fixture(root)
            _full, terminal, prefix, earlier = research.collect_inputs(historical, anchor)
            self.assertEqual(terminal, expected)
            self.assertEqual(earlier["height"], expected["height"] - 1)
            path = root / "prefix.jsonl"
            path.write_bytes(prefix)
            shorter = research.summary(archive.verify_archive(path, checkpoint=earlier))
            final = research.summary(archive.verify_archive(historical, checkpoint=terminal))
            self.assertTrue(research.claim_matches(final, shorter, expected))
            self.assertFalse(research.claim_matches({**final, "supply": 8}, shorter, expected))
            anchor.write_bytes(codec.canonical(earlier))
            with self.assertRaisesRegex(ValueError, "exact terminal block"):
                research.collect_inputs(historical, anchor)

    def test_retained_instrument_declines_dependency_change(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            scope = {"dependencies": {"library": "a" * 64}}
            seeded = {"schema": research.SCHEMA, "scope": scope, "prefix": {}, "measurements": {},
                      "signature_fingerprints": ["c" * 64]}
            receipt = retain(root / "seeds", seeded)
            self.assertEqual(research.load_seed(root, receipt, scope), seeded)
            updated = deepcopy(scope)
            updated["dependencies"]["library"] = "b" * 64
            with self.assertRaisesRegex(ValueError, "no longer applies"):
                research.load_seed(root, receipt, updated)

    def test_false_upstream_source_fails_before_loading_any_code(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for filename in PINS:
                path = root / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"invalid Python")
            with self.assertRaisesRegex(ValueError, "source bytes differ"):
                connect(root)

    @unittest.skipUnless(os.environ.get("FRONTIER_TEST_SOURCE") and shutil.which("ldd"),
                         "set FRONTIER_TEST_SOURCE to the pinned upstream checkout on Linux")
    def test_actual_harness_graph_successor_and_flywheel_in_separate_phases(self):
        source = Path(os.environ["FRONTIER_TEST_SOURCE"])
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            history, anchor, _ = fixture(root)
            state = root / "state"
            _full, _anchor, prefix, early = research.collect_inputs(history, anchor)
            prior_archive, prior_anchor = root / "old-archive.jsonl", root / "old-checkpoint.json"
            prior_archive.write_bytes(prefix)
            prior_anchor.write_bytes(codec.canonical(early))
            first = research.execute(prior_archive, prior_anchor, state, source, phase="retain",
                                     prefix_height=early["height"])
            result = research.execute(history, anchor, state, source, phase="compare",
                                      receipt=first["seed_receipt"], setup_receipt=first["setup_receipt"])
            self.assertTrue(result["decisions_match"])
            self.assertTrue(result["qualification_passed"])
            self.assertEqual(result["decision"]["recommendation"], "retain-baseline")
            self.assertEqual(result["comparisons"]["baseline"]["decision"]["status"], "review-ready")
            self.assertEqual(result["comparisons"]["persistent"]["decision"], result["decision"])
            cold, conventional, connected = (result["costs"][name] for name in ("baseline", "persistent", "candidate"))
            for arm in (cold, conventional, connected):
                self.assertEqual(arm["next_cycle"]["workload_checks"], 4)
                self.assertEqual(arm["both_cycles_openssl_calls"],
                                 arm["first_cycle"]["openssl_calls"] + arm["next_cycle"]["openssl_calls"])
            self.assertEqual(connected["next_cycle"]["harness_new_checks"], 4)
            self.assertTrue(connected["next_cycle"]["dependency_drift"]["changed_requires_verification"])
            self.assertNotIn("harness_new_checks", conventional["next_cycle"])
            self.assertTrue(conventional["next_cycle"]["dependency_drift"]["changed_seed_rejected"])
            self.assertLess(connected["both_cycles_openssl_calls"], cold["both_cycles_openssl_calls"])
            self.assertEqual(connected["both_cycles_openssl_calls"], conventional["both_cycles_openssl_calls"])
            self.assertGreater(conventional["next_cycle"]["reuse_hits"], 0)
            self.assertGreater(conventional["retention_setup"]["seed_bytes"], 0)
            advisory = research.load_advisory(state, result["upgrade_proposal_sha256"])
            self.assertFalse(advisory["production_authorized"])
            self.assertEqual(advisory["status"], "retain-conventional-verifier")
            self.assertEqual(advisory["evaluation"], result["evaluation_id"])
            self.assertIn(first["seed_receipt"], advisory["reproduce"])
            self.assertTrue(advisory["checks_and_costs"]["candidate"]["security_cases"]["dependency_drift"])
            graph = retained(state / "graphs", result["graph_sha256"])
            self.assertIn({"from": "successor/parent", "type": "inherits", "to": "seed/artifact:seed-receipt"},
                          graph["edges"])
            self.assertTrue((state / "flywheel" / first["seed_receipt"] / (result["flywheel_record"] + ".json")).exists())
            control_state = state / "persistent-control" / "seeds"
            control_receipt = result["persistent_control_seed_receipt"]
            self.assertEqual(first["cost"]["persistent"]["seed_receipt"], control_receipt)
            self.assertNotEqual(first["seed_receipt"], control_receipt)
            seed = retained(control_state, control_receipt)
            self.assertNotIn("frontier_sources", seed["scope"]["dependencies"])
            (control_state / (control_receipt + ".json")).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "retained record fails content verification"):
                research.execute(history, anchor, state, source, phase="compare",
                                 receipt=first["seed_receipt"], setup_receipt=first["setup_receipt"])


if __name__ == "__main__":
    unittest.main()
