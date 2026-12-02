from copy import deepcopy
from importlib.util import find_spec
import unittest

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import digest
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native, native_sdk
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "the opt-in Compute engine is not installed")
class ComputeBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_native_compute.NativeComputeTests.setUpClass()
        fixture = test_native_compute.NativeComputeTests
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"].update(
            profile=native.BATCH_PROFILE, batch={"actions": 4, "bytes": ledger.MAX_NATIVE_BATCH_BYTES,
                                                 "fuel": 10, "collect_ms": 1000},
            storage={"pages": state_pages.APP_PAGE_ENVELOPE, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE})
        cls.commission = fixture.commission

    def setUp(self):
        self.local = StandardNativeLedger(self.genesis, self.crypto)

    def signed(self, actor, action, inputs, *, batch=True):
        payload = {"action": action, "input": inputs}
        if batch:
            payload["batch"] = True
        body = self.local.transaction("compute", actor, payload)
        return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[actor], ledger.tx_message(body)))

    def commit(self, envelopes):
        body = self.local.prepare_block(envelopes)
        votes = {actor: wallet.sign_message(self.crypto, self.keys[actor], ledger.block_message(body))
                 for actor in self.validators[:3]}
        self.local.commit({"body": body, "certificate": votes})
        return body

    def test_batch_requires_consent_and_conflicts_leave_parent_unchanged(self):
        first = self.signed("member", "job_commission", self.commission)
        other = {**self.commission, "worker": "member"}
        conflict = self.signed("worker", "job_commission", other)
        without_consent = self.signed("worker", "job_commission", {**other, "job": "other"}, batch=False)
        root = self.local.state_commitment()
        with self.assertRaisesRegex(ValueError, "signed consent"):
            self.local.prepare_block([first, without_consent])
        with self.assertRaisesRegex(ValueError, "distinct senders"):
            self.local.prepare_block([first, first])
        with self.assertRaises(ValueError):
            self.local.prepare_block([first, conflict])
        self.assertEqual(self.local.state_commitment(), root)
        self.assertEqual(native.locked_supply(self.local.state), 0)

    def test_batch_certification_conserves_fees_and_retains_both_receipts(self):
        first = self.signed("member", "job_commission", self.commission)
        other = self.signed("worker", "job_commission", {**self.commission, "job": "other", "worker": "member"})
        block = self.commit([first, other])
        state = self.local.state
        self.assertEqual(state["accounts"]["collector"]["balance"], 10004)
        self.assertEqual(native.locked_supply(state), 40)
        self.assertEqual(len(state["compute"]["receipts"]), 2)
        for key in ("other", self.commission["job"]):
            proof = native_sdk.record_proof(self.local, "jobs", key)
            record = native_sdk.verify_record_proof(proof, block["state_root"], "jobs", key)
            self.assertEqual(record["escrow"], 20)

    def test_storage_reserves_room_for_later_escrow_transitions(self):
        packet = self.signed("member", "job_commission", self.commission)
        self.commit([packet])
        expanded = self.local.state
        sample = next(iter(expanded["compute"]["jobs"].values()))
        expanded["compute"]["jobs"] = {f"pooled-{index}": deepcopy(sample) for index in range(257)}
        expanded["accounts"]["member"]["balance"] -= 256 * sample["escrow"]
        manifest = state_pages.index(expanded)
        self.assertEqual(manifest["schema"], state_pages.POOLED_COMPUTE_SCHEMA)
        pages = dict(zip(manifest["pages"], state_pages.contents(expanded), strict=True))
        self.assertEqual(state_pages.restore(manifest, pages.__getitem__), expanded)
        native.validate_snapshot(self.local, expanded, 1)
        smaller = deepcopy(expanded)
        smaller["compute"]["storage"] = {"pages": 16, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE}
        with self.assertRaisesRegex(ValueError, "reservation"):
            state_pages.index(smaller)
        expanded["compute"]["jobs"]["pooled-256"].update(
            status="approved", evidence=digest("control", "evidence"), verdict=digest("control", "verdict"))
        manifest_after = state_pages.index(expanded)
        self.assertEqual(len(manifest_after["pages"]), len(manifest["pages"]))
        self.assertNotEqual(manifest_after["pages"], manifest["pages"])

    def test_signed_collective_fuel_limit(self):
        from sovereign_compute.runtime import compile_contract

        source = '(module (func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0)' \
                 ' (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const 1))'
        deploy = self.signed("member", "deploy", {"contract": 49, "module": compile_contract(source)}, batch=False)
        self.commit([deploy])
        outcome = self.local.state["compute"]["contracts"]["49"]
        value = {"contract": 49, "epoch": 1, "code": outcome["code"], "value": 0, "dependencies": {},
                 "call": {"operation": 0, "args": [0, 0, 0], "fuel": 6}}
        both = [self.signed(actor, "invoke", value) for actor in ("member", "worker")]
        with self.assertRaisesRegex(ValueError, "aggregate fuel"):
            self.local.prepare_block(both)
        with self.assertRaisesRegex(ValueError, "own block"):
            self.signed("member", "deploy", {"contract": 50, "module": compile_contract(source)})
        self.assertIsNotNone(self.local.prepare_block(both[:1]))
