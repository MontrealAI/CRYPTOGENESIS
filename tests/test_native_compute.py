"""Qualification of the new consensus, escrow and wallet trust boundaries."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import custody, ledger, state_pages, submission, wallet, wallet_sdk
from cryptogenesis.codec import digest
from cryptogenesis.wallet_app import WalletApplication
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native, native_sdk


@unittest.skipUnless(find_spec("wasmtime"), "the opt-in Compute engine is not installed")
class NativeComputeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = StandardCrypto()
        cls.validators = tuple(f"validator-{index}" for index in range(4))
        governors = tuple(f"governor-{index}" for index in range(4))
        accounts = ("member", "worker", "reviewer", "arbiter", "collector")
        cls.keys = {name: wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS)
                    for name in (*cls.validators, *governors, *accounts)}

        def policy(name):
            return ledger.make_policy(cls.keys[name].values())

        cls.genesis = ledger.make_genesis(
            {name: {"policy": policy(name), "balance": 10_000} for name in accounts},
            {name: policy(name) for name in cls.validators},
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={name: policy(name) for name in governors},
            native_fees={"collector": "collector", "transfer": 2, "registration": 5},
            native_compute={"profile": native.PROFILE, "base_fee": 2, "fuel_price": 1})
        cls.spec = digest("test-acceptance", "frozen")
        cls.commission = {"job": "qualification-test", "worker": "worker", "reviewer": "reviewer",
                          "arbiter": "arbiter", "spec": cls.spec, "amount": 20, "expires": 9}

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)

    def body(self, actor, action, data):
        return self.chain.transaction("compute", actor, {"action": action, "input": data})

    def sign(self, body):
        return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[body["actor"]], ledger.tx_message(body)))

    def test_profile_is_opt_in_and_financial_genesis_refuses_it(self):
        legacy = deepcopy(self.genesis)
        del legacy["native_compute"]
        unchanged = StandardNativeLedger(legacy, self.crypto)
        self.assertEqual(state_pages.index(unchanged.state)["schema"], state_pages.SCHEMA)
        with self.assertRaisesRegex(ledger.LedgerError, "disabled"):
            unchanged.transaction("compute", "member", {"action": "job_commission", "input": self.commission})
        financial = {**self.genesis, "financial_authority": self.spec, "native_asset": {"symbol": "UNIT", "decimals": 0},
                     "validator_economics": {"share_bps": 1, "payees": {}}}
        with self.assertRaises(ledger.LedgerError):
            StandardNativeLedger(financial, self.crypto)

    def test_installed_campaign_refuses_an_unpinned_pack_before_creating_state(self):
        from sovereign_compute import native_campaign

        original = Path(__file__).parent / "fixtures" / "historical" / "manifest.json"
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "campaign"
            pack = root / "archives"
            pack.mkdir()
            with self.assertRaisesRegex(ValueError, "complete frozen historical fixture directory"):
                native_campaign.run(output, historical_pack=pack)
            (pack / "manifest.json").write_bytes(original.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "differs from its independently retained SHA-256"):
                native_campaign.run(output, historical_pack=pack)
            self.assertFalse(output.exists())

    def test_wallet_reads_certified_job_and_never_auto_signs(self):
        with TemporaryDirectory() as temporary:
            from types import SimpleNamespace

            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(Path(temporary) / "vault"))
            suggested = native_sdk.proposal(self.chain, "member", "job_commission", self.commission)
            from cryptogenesis.codec import canonical, loads

            imported = app.prepare_compute({"account": "member", "proposal": canonical(suggested).decode()})
            self.assertEqual(imported["review"]["compute_status"], "committed")
            self.assertEqual(imported["review"]["fee"], "2")
            self.assertEqual(loads(imported["request"])["transaction"]["valid_until"], 1)
            self.assertEqual(self.chain.state["compute"]["jobs"], {})
            with self.assertRaises(ledger.LedgerError):
                app.prepare_compute({"account": "worker", "proposal": canonical(suggested).decode()})
            request = loads(imported["request"])
            inspected = custody.inspect_request(self.chain, request)
            self.assertEqual(inspected["request_id"], imported["review"]["approval"])
            self.assertIsNone(inspected["possession_policy"])
            fixture = SealingFixture(self.chain, self.validators, self.keys)
            fixture.include(self.sign(request["transaction"]))
            self.chain = fixture.ledger
            record = loads(app.inspect_compute({"section": "jobs", "key": self.commission["job"]})["document"])
            self.assertEqual(record["record"]["escrow"], 20)
            self.assertEqual(record["state_root"], self.chain.state_commitment())

    def test_checkpoint_proofs_and_supply_after_paid_execution(self):
        commission = self.sign(self.body("member", "job_commission", self.commission))
        candidate = self.chain._execute([commission], 1)
        self.assertEqual(candidate["accounts"]["member"]["balance"], 9978)
        self.assertEqual(candidate["accounts"]["member"]["nonce"], 1)
        self.assertEqual(native.locked_supply(candidate), 20)
        index = state_pages.index(candidate)
        pages = dict(zip(index["pages"], state_pages.contents(candidate), strict=True))
        self.assertEqual(state_pages.restore(index, pages.__getitem__), candidate)
        fixture = SealingFixture(self.chain, self.validators, self.keys)
        fixture.include(commission)
        root = fixture.ledger.state_commitment()
        proof = native_sdk.record_proof(fixture.ledger, "receipts", submission.transaction_id(commission))
        self.assertEqual(native_sdk.verify_record_proof(proof, root, "receipts", proof["key"])["fee"], 2)
        altered = deepcopy(proof)
        altered["page"][0][1]["fee"] = 0
        with self.assertRaises(ledger.LedgerError):
            native_sdk.verify_record_proof(altered, root, "receipts", proof["key"])
        with self.assertRaises(ledger.LedgerError):
            native_sdk.verify_record_proof(proof, self.spec, "receipts", proof["key"])

    def test_cancelled_job_cannot_reopen_or_pay_twice(self):
        fixture = SealingFixture(self.chain, self.validators, self.keys)
        fixture.include(self.sign(self.body("member", "job_commission", self.commission)))
        self.chain = fixture.ledger
        job = {"job": self.commission["job"]}
        with self.assertRaises(ledger.LedgerError):
            self.chain.prepare_block([self.sign(self.body("member", "job_cancel", job))])
        fixture.include(self.sign(self.body("worker", "job_cancel", job)))
        self.chain = fixture.ledger
        self.assertEqual(self.chain.state["accounts"]["member"]["balance"], 9998)
        self.assertEqual(native.locked_supply(self.chain.state), 0)
        for action in ("job_cancel", "job_settle", "job_refund"):
            with self.assertRaises(ledger.LedgerError):
                self.chain.prepare_block([self.sign(self.body("worker", action, job))])

    def test_transaction_fee_and_pq_signatures_remain_enforced(self):
        body = self.body("member", "job_commission", self.commission)
        bad_fee = deepcopy(body)
        bad_fee["payload"]["fee"] += 1
        with self.assertRaisesRegex(ledger.LedgerError, "fee"):
            self.chain.prepare_block([self.sign(bad_fee)])
        missing = self.sign(body)
        missing["signatures"].pop("slh-dsa-sha2-128f")
        with self.assertRaises(ledger.LedgerError):
            self.chain.prepare_block([missing])
        self.assertEqual(self.chain.state["accounts"]["member"]["nonce"], 0)
