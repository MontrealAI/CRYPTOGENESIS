"""Exact denomination conversion over a retained certified native checkpoint."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import canonical, digest
from qualification.checkpoint_sync import state_head
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, omega_campaign, prague, prague_rpc


class PragueNativeUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backend = StandardCrypto()
        _, seats, keys, genesis = batch_campaign.material(backend)
        omega_campaign.policies(genesis)
        reviewers = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
        evidence = digest("prague-unit-qualification", "exact native denomination")
        source = "bb86e849926b9a11059f538e42849289c835905e"
        genesis[registry.FIELD] = {
            "constitution": evolution_constitution.pin(),
            "active": {name: registry.descriptor(profile, source, evidence, evidence, evidence)
                       for name, profile in registry.BASE.items()},
            "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()},
        }
        cls.views = {}
        cls.fixtures = {}
        for asset in (None, {"symbol": "SOV", "decimals": 9}, {"symbol": "TEST", "decimals": 18}):
            configured = deepcopy(genesis)
            if asset is not None:
                configured["native_asset"] = asset
            fixture = SealingFixture(StandardNativeLedger(configured, backend), seats, keys)
            chain = fixture.ledger
            change = chain.transaction(registry.KIND, "governance", {
                "component": "evm", "successor": registry.descriptor(
                    evm.PROFILE, source, prague.dependencies(), evm.specification(), evidence),
                "previous": digest("evolution-capability-v1", registry.active(chain.state, "evm")),
                "constitution": evolution_constitution.pin(), "parent": chain.tip,
                "state_root": chain.state_commitment(), "height": 1,
            }, valid_for=1)
            approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(change))
                         for name in sorted(chain.state["governors"])[:chain.quorum]}
            proof = wallet.sign_message(backend, reviewers["evm"], ledger.proof_message(change))
            fixture.include(ledger.envelope(change, approvals=approvals, proof=proof))
            label = asset["symbol"] if asset else "absent"
            head = state_head(fixture.ledger)
            cls.fixtures[label] = (configured, fixture.seals[0], head)
            with TemporaryDirectory() as scratch:
                seals = Path(scratch)
                wallet.write_json(seals / "00000001.json", fixture.seals[0])
                cls.views[label] = prague_rpc.load_view(configured, seals, head)

    @staticmethod
    def request(view, method, params):
        return view.dispatch(canonical({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}))

    def convert(self, direction, amount, asset="SOV"):
        return self.request(self.views[asset], "sov_convertUnits", [direction, amount])

    def test_exact_nine_to_eighteen_and_back(self):
        view = self.views["SOV"]
        before = self.fixtures['SOV'][2]
        self.assertEqual(state_head(view.chain), before)
        expected = {"asset_symbol": "SOV", "native_decimals": 9, "display_decimals": 18,
                    "native_atomic_amount": "0x1", "display_amount": "0x3b9aca00",
                    "display_unit": "SOV (18 decimal places)"}
        self.assertEqual(self.convert("native_to_display", "0x1")["result"], expected)
        self.assertEqual(self.convert("display_to_native", "0x3b9aca00")["result"], expected)
        self.assertEqual(self.convert("display_to_native", "0x0")["result"]["native_atomic_amount"], "0x0")
        self.assertEqual(self.convert("native_to_display", hex(10**9))["result"]["display_amount"], hex(10**18))
        self.assertEqual(state_head(view.chain), before)

    def test_fractional_noncanonical_unknown_and_overflow_are_refused(self):
        largest = ((1 << 256) - 1) // 10**9
        upper_display = hex(largest * 10**9)
        self.assertEqual(self.convert("native_to_display", hex(largest))["result"]["display_amount"], upper_display)
        self.assertEqual(self.convert("display_to_native", upper_display)["result"]["native_atomic_amount"], hex(largest))
        for direction, amount in (("display_to_native", "0x1"), ("display_to_native", hex(10**9 + 1)),
                                  ("native_to_display", hex(largest + 1)), ("native_to_display", hex(1 << 256)),
                                  ("display_to_native", hex(1 << 256)), ("native_to_display", "0x00"),
                                  ("native_to_display", "-0x1"), ("native_to_display", 1), ("eth_to_sov", "0x1")):
            with self.subTest(direction=direction, amount=amount):
                reply = self.convert(direction, amount)
                self.assertEqual(reply["error"]["code"], -32602)
                self.assertNotIn("result", reply)

    def test_uses_certified_metadata_without_changing_ethereum_namespaced_reads(self):
        reply = self.convert("native_to_display", "0x1", "absent")
        self.assertEqual(reply["error"]["code"], -32000)
        self.assertNotIn("result", reply)
        largest = hex((1 << 256) - 1)
        unchanged = self.convert("display_to_native", largest, "TEST")["result"]
        self.assertEqual((unchanged["display_amount"], unchanged["native_atomic_amount"]), (largest, largest))
        self.assertEqual(unchanged["display_unit"], "TEST (18 decimal places)")
        view = self.views["SOV"]
        address = "0x" + next(key for key, owner in view.accounts.items() if owner == "sponsor-0")
        balance = self.request(view, "eth_getBalance", [address, "latest"])["result"]
        self.assertEqual(balance, hex(view.chain.state["accounts"]["sponsor-0"]["balance"]))
        reply = self.request(view, "eth_sendRawTransaction", ["0x01"])
        self.assertEqual(reply["error"]["code"], -32601)
