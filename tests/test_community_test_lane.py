"""Native functional TEST qualification with ephemeral fixture signers."""
from importlib.util import find_spec
import unittest

from cryptogenesis import ledger, wallet
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture, verify_certified
from sovereign_compute import assets, community_test_lane as lane, native_sdk
from sovereign_compute.runtime import compile_contract
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "the pinned Compute engine is not installed")
class CommunityTestLaneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SetupFixture = test_native_compute.NativeComputeTests
        SetupFixture.setUpClass()
        cls.genesis = {**SetupFixture.genesis, "native_asset": {"symbol": "TEST", "decimals": 0}}
        cls.crypto, cls.keys, cls.seats = SetupFixture.crypto, SetupFixture.keys, SetupFixture.validators

    def setUp(self):
        self.fixture = SealingFixture(StandardNativeLedger(self.genesis, self.crypto), self.seats, self.keys)
        self.pin = self.fixture.ledger.chain_id
        self.intents = []

    def commit(self, proposal):
        chain = self.fixture.ledger
        body = chain.transaction("compute", proposal["actor"],
                                 native_sdk.read_proposal(chain, proposal["actor"], proposal), valid_for=1)
        signed = ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[body["actor"]], ledger.tx_message(body)))
        with self.assertRaisesRegex(ledger.LedgerError, "no retained|verified certified"):
            lane.read_certified_receipt(chain, self.pin, signed, chain.state_commitment())
        self.fixture.include(signed)
        self.intents.append(signed)
        certified = self.fixture.ledger
        packet = lane.read_certified_receipt(certified, self.pin, signed, certified.state_commitment())
        self.assertEqual((packet["receipt"]["status"], packet["receipt"]["height"]), ("committed", certified.height))
        return packet

    def test_native_contract_and_assets_certify_and_replay(self):
        module = compile_contract(
            '(module (func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0)'
            ' (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const 1))')
        self.commit(lane.prepare_contract(self.fixture.ledger, self.pin, "member", "deploy",
                                          {"contract": 2, "module": module}))
        record = self.fixture.ledger.state["compute"]["contracts"]["2"]
        call = self.commit(lane.prepare_contract(
            self.fixture.ledger, self.pin, "member", "invoke",
            {"contract": 2, "code": record["code"], "epoch": record["epoch"], "value": 0,
             "dependencies": {}, "call": {"operation": 0, "args": [0, 0, 0], "fuel": 6}}))
        self.assertEqual(call["receipt"]["result"], 1)

        self.commit(lane.prepare_asset(self.fixture.ledger, self.pin, "member", "deploy", 1))
        for asset, kind, cap, transfer in ((1, 1, 9, 4), (2, 2, 1, 1)):
            for action, other, amount in (("define", kind, cap), ("mint", "member", cap),
                                          ("transfer", "worker", transfer)):
                self.commit(lane.prepare_asset(self.fixture.ledger, self.pin, "member", action, 1,
                                               asset=asset, other=other, amount=amount))
        self.assertEqual(self.fixture.ledger.height, 9)
        replay = StandardNativeLedger(self.genesis, self.crypto)
        for seal in self.fixture.seals:
            replay = verify_certified(replay, seal)
        root = replay.state_commitment()
        self.assertEqual(root, self.fixture.ledger.state_commitment())
        self.assertEqual(sum(account["balance"] for account in replay.state["accounts"].values()), 50_000)
        self.assertEqual((assets.inspect(replay, 1, 1, "worker")["balance"],
                          assets.inspect(replay, 1, 2, "worker")["balance"]), ("4", "1"))
        self.assertEqual(assets.inspect(replay, 1, 2, "worker")["kind"], "unique")
        for signed in self.intents:
            self.assertEqual(lane.read_certified_receipt(replay, self.pin, signed, root)["receipt"]["status"], "committed")
        with self.assertRaisesRegex(ledger.LedgerError, "verified certified"):
            lane.read_certified_receipt(replay, self.pin, self.intents[-1], "0" * len(root))

    def test_refuses_unpinned_non_test_and_unadmitted_actions(self):
        chain = self.fixture.ledger
        for alternate, pin in ((chain, "0" * len(self.pin)),
                               (StandardNativeLedger({**self.genesis, "native_asset": {"symbol": "SOV", "decimals": 9}},
                                                     self.crypto), None)):
            with self.assertRaisesRegex(ledger.LedgerError, "pinned valueless"):
                lane.prepare_asset(alternate, pin or alternate.chain_id, "member", "deploy", 1)
        with self.assertRaisesRegex(ledger.LedgerError, "deploy or call"):
            lane.prepare_contract(chain, self.pin, "member", "upgrade", {})
