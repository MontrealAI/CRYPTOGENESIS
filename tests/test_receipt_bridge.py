"""Public seven-seat producer bytes, artifact 16585830134. Zero qualifying credit."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import dynamic_roster_policy as roster, ledger, native_committee_handoff as election
from cryptogenesis import native_federation as federation
from scripts.scale_test import federation_capacity as cap, federation_stage, receipt_bridge as bridge


class HandoffTests(TestCase):
    def setUp(self):
        root = Path(__file__).parent / "fixtures"
        receipt = root / "receipt-bridge-16585830134.json"
        proofs = root / "retained-16585830134.json"
        self.assertEqual(bridge.digest(receipt), "e2aeb4938c0006d316c8e0c22ae10870e2e7e63768534bd4b2831a5e440e142f")
        self.assertEqual(bridge.digest(proofs), "6a7c99a3a022b7736134f968bb3805bd86411d61c3ef07f011fecbd792d68633")
        self.receipt, self.proofs = bridge.read(receipt), bridge.read(proofs)

    def test_public_fixture_then_negative_controls(self):
        self.assertEqual(cap.diagnostic_seven(self.receipt)["qualifying_trials"], 0)
        with self.assertRaises(ledger.LedgerError):
            federation_stage.verified_trial(self.receipt)
        self.assertEqual(bridge.refuse_mutations(self.receipt, cap.diagnostic_seven), 70)

    def test_consistent_badge_cannot_supply_new_instrumentation(self):
        receipt = self.receipt
        for key in ("resource_split", "retained_public_bytes", "full_preflight_window", "rotation_and_fencing"):
            receipt["checks"].pop(key)
        self.assertTrue(receipt["gate_pass"] and all(receipt["checks"].values()))
        with self.assertRaises(ValueError):
            cap.diagnostic_seven(receipt)

    def test_inventory_and_boundaries_must_add_up(self):
        audit = self.receipt["duty_audit"]
        bridge.retention(self.proofs, audit)
        for key in ("remaining_bytes","saved_bytes","reserved_bytes","legacy_layout_bytes_for_same_manifests"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                bridge.retention({**self.proofs,key:self.proofs[key]+1}, audit)
        for key, column in (("rotations", 1), ("rotations", 2), ("checkpoints", 2), ("checkpoints", 3), ("checkpoints", 4)):
            data = deepcopy(self.proofs)
            data[key][1][column] += 1
            with self.subTest(key=key, column=column), self.assertRaises(ValueError):
                bridge.retention(data, audit)

    def test_tampering_still_requires_external_authentication(self):
        before = cap.fingerprint(self.receipt)
        self.receipt["metrics"]["duty_resource_cost"]["operators"]["sampled_write_bytes"] += 1
        self.assertNotEqual(cap.fingerprint(self.receipt), before)

    def test_epoch_two_single_pool_policy_is_scoped_to_opted_in_test(self):
        for test, genesis, rule, enabled in (
            (True, {}, election.SINGLE_POOL_COVERAGE, True),
            (False, {}, election.SINGLE_POOL_COVERAGE, False),
            (True, {}, election.COVERAGE_RULE, False),
            (True, {}, election.STANDBY_RULE, False),
            (True, {federation.FIELD: {"profile": federation.ROTATING_PROFILE}}, election.SINGLE_POOL_COVERAGE, False),
        ):
            chain = SimpleNamespace(committee_test=test, _genesis=genesis)
            state = {roster.FIELD: {"active": {"eligibility_rules": rule}}}
            self.assertIs(election.coverage_enabled(chain,state), enabled)
            if not enabled:
                self.assertEqual(election.exclusions(chain,state,2), ())

    def test_parked_store_requires_matching_locked_identity_and_anchor(self):
        import sqlite3
        from contextlib import closing
        from qualification.component_consensus import ComponentBlockStore
        from cryptogenesis.node import NodeError
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT)")
            state = SimpleNamespace(committee_test=True, height=482, genesis={"validators": {"a": {}}},
                                    _state={"validators": {}})
            store = SimpleNamespace(validator=None, _pinned_validator="a", ledger=state, keys=None, _lock=object(), db=db)
            with self.assertRaises(NodeError):
                ComponentBlockStore.bind_existing(store, "other", None)
            store._pinned_validator = "x"
            with self.assertRaises(NodeError):
                ComponentBlockStore.bind_existing(store, "x", None)
            store._pinned_validator = "a"
            store._lock = None
            with self.assertRaises(NodeError):
                ComponentBlockStore.bind_existing(store, "a", None)
            store._lock = object()
            ComponentBlockStore.bind_existing(store, "a", lambda *_: self.fail("loaded a parked wallet"))
            self.assertIsNone(store.keys)
            self.assertEqual(store.validator,"a")
            with self.assertRaises(NodeError):
                ComponentBlockStore.bind_existing(store, "a", None)

    def test_authenticated_index_rejects_missing_and_swapped_block(self):
        import sqlite3
        from contextlib import closing
        from hashlib import sha256
        from cryptogenesis.codec import canonical
        from qualification.component_consensus import ComponentBlockStore
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE blocks (height INTEGER PRIMARY KEY, data TEXT)")
            store = SimpleNamespace(db=db, reference=ComponentBlockStore.reference)
            block = {"height":482}
            db.execute("INSERT INTO blocks VALUES (?,?)",(482,store.reference+sha256(canonical(block)).hexdigest()))
            self.assertTrue(ComponentBlockStore.indexed_match(store,482,block))
            self.assertFalse(ComponentBlockStore.indexed_match(store,483,block))
            self.assertFalse(ComponentBlockStore.indexed_match(store,482,{"height":483}))

    def test_history_fingerprint_accepts_large_stored_vote_without_relaxing_wire_limits(self):
        from cryptogenesis.codec import CodecError, MAX_STRING, canonical
        from qualification.committee_rotation_campaign import history_row_digest
        doc = canonical(["a" * MAX_STRING, "b"]).decode("ascii")
        with self.assertRaises(CodecError):
            canonical(["id", doc])
        digest = history_row_digest("id", doc)
        self.assertEqual(digest, history_row_digest("id", doc))
        self.assertNotEqual(digest, history_row_digest("other", doc))
        self.assertNotEqual(digest, history_row_digest("id", doc.replace("b", "c")))
