from base64 import b64encode
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import archive, custody, ledger, sdk, submission, wallet_sdk
from qualification.live_admission import TransferQueue
from tests.test_mainnet_readiness import MainnetReviewFixture


class NativeFeeSponsorshipTests(MainnetReviewFixture, unittest.TestCase):
    def setUp(self):
        genesis = self.chain().genesis
        genesis["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        self.amount = 2**53 + 1
        genesis["accounts"]["alice"]["balance"] = self.amount
        genesis["accounts"]["bob"]["balance"] = 10
        self.network = ledger.Ledger(genesis, crypto=self.backend)
        self.client = object.__new__(sdk.WitnessedClient)
        self.client._current = lambda: self.network

    def request(self):
        return self.client.transfer_request("alice", "treasury", self.amount, fee_sponsor="bob")

    def make_signed(self, request):
        approval = custody.inspect_request(self.network, request)["request_id"]
        fragments = [wallet_sdk._fragment(self.network, request, approval, key, purpose)
                     for name, purpose in (("alice", "authorize"), ("bob", "sponsor"))
                     for key in self.keys[name].values()]
        return custody.combine_fragments(self.network, request, approval, fragments)

    def test_review_dual_consent_certified_settlement_and_independent_replay(self):
        request = self.request()
        review = custody.inspect_request(self.network, request)
        self.assertEqual(self.network.state["accounts"]["bob"]["policy"], review["fee_sponsor_policy"])
        self.assertIsNone(review["possession_policy"])
        self.assertEqual(request["transaction"]["payload"]["fee_sponsor"],
                         {"account": "bob", "nonce": 0, "policy_version": 1})
        with self.assertRaisesRegex(ValueError, "explicit fee sponsorship"):
            wallet_sdk._fragment(self.network, request, review["request_id"],
                                 next(iter(self.keys["bob"].values())), "proof")
        signed = self.make_signed(request)
        initial = self.network.state
        for altered in ({**signed, "proof": {}}, {**signed, "proof": signed["signatures"]}):
            with self.assertRaises(ValueError):
                self.network.prepare_block([altered])
        self.assertEqual(self.network.state, initial)
        finished = self.certify(self.network, [signed])
        expected = {"alice": 0, "bob": 8, "treasury": self.amount + 2}
        self.assertEqual({name: rec["balance"] for name, rec in self.network.state["accounts"].items()}, expected)
        self.assertEqual([self.network.state["accounts"][name]["nonce"] for name in ("alice", "bob")], [1, 1])
        with self.assertRaisesRegex(ValueError, "stale account nonce"):
            self.network.prepare_block([signed])
        with TemporaryDirectory() as work:
            path = Path(work) / "history.jsonl"
            archive.write_archive(path, self.network.genesis, [finished])
            replay = archive.verify_archive(path, expected_chain_id=self.network.chain_id, expected_tip=self.network.tip)
            self.assertEqual(replay.state, self.network.state)

    def test_sponsor_nonce_conflicts_in_public_and_peer_admission_and_recovery(self):
        sponsored = self.make_signed(self.request())
        body = self.network.transaction("transfer", "bob", {"to": "treasury", "amount": 1})
        own = ledger.envelope(body, self.sign("bob", ledger.tx_message(body)))
        with TemporaryDirectory() as work:
            path = Path(work)
            pool = submission.TransactionPool(path / "public", self.network.chain_id)
            peer = TransferQueue(path / "peer.sqlite", self.network)
            self.addCleanup(peer.close)
            pending = pool.submit(sponsored, self.network)
            self.assertEqual(pending, pool.submit(sponsored, self.network))
            self.assertTrue(peer.admit(self.network, sponsored)["accepted"])
            self.assertTrue(peer.admit(self.network, sponsored)["duplicate"])
            with self.assertRaises(submission.ConflictingNonce):
                pool.submit(own, self.network)
            with self.assertRaisesRegex(ValueError, "already occupies"):
                peer.admit(self.network, own)
            block = self.certify(self.network, [own])
            peer.prune(self.network)
            self.assertFalse(peer.pending())
            self.assertEqual(pool._plans(self.network, [block], reserve=False, count=1), [])
            self.assertEqual(pool.receipt(pending["id"])["state"], "superseded")
            with self.assertRaisesRegex(ValueError, "stale fee sponsor"):
                self.network.prepare_block([sponsored])

    def test_sponsor_must_be_opted_in_funded_current_and_distinct(self):
        genesis = self.network.genesis
        del genesis["native_fees"]["sponsorship"]
        old = ledger.Ledger(genesis, crypto=self.backend)
        payload = self.request()["transaction"]["payload"]
        with self.assertRaisesRegex(ValueError, "transfer payload"):
            custody.prepare_request(old, "transfer", "alice", payload)
        for name, value in (("account", "alice"), ("account", "absent"), ("nonce", True), ("policy_version", 2)):
            altered = deepcopy(payload)
            altered["fee_sponsor"][name] = value
            with self.assertRaises(ValueError):
                custody.prepare_request(self.network, "transfer", "alice", altered)
        genesis["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        genesis["accounts"]["bob"]["balance"] = 1
        with self.assertRaisesRegex(ValueError, "insufficient fee sponsor balance"):
            custody.prepare_request(ledger.Ledger(genesis, crypto=self.backend), "transfer", "alice", payload)
        genesis["native_fees"]["sponsorship"] = 1
        with self.assertRaisesRegex(ValueError, "unknown native transfer sponsorship"):
            ledger.Ledger(genesis, crypto=self.backend)

    def test_wallet_reviews_and_signs_each_exact_debit_and_shows_sponsor_history(self):
        from cryptogenesis import backup, wallet
        from cryptogenesis.codec import canonical, loads
        from cryptogenesis.wallet_app import WalletApplication

        secret = "disposable wallet fixture"
        password = b64encode(secret.encode()).decode()
        with TemporaryDirectory() as work:
            vault = wallet_sdk.Vault(work, self.backend)
            for name in ("alice", "bob"):
                keys = self.keys[name]
                vault._save(name, keys, backup._seal(canonical(wallet.wallet_document(keys)), secret))
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.network), vault)
            self.assertTrue(app.overview({"account": "alice"})["transfer_sponsorship"])
            draft = app.prepare({"operation": "transfer", "actor": "alice",
                                 "input": {"to": "treasury", "amount": str(self.amount), "fee_sponsor": "bob"}})
            review = draft["review"]
            self.assertEqual((review["total"], review["fee_sponsor"], review["fee"]), (str(self.amount), "bob", "2"))
            self.assertEqual(app.inspect({"request": draft["request"]}), review)
            base = {"request": draft["request"], "approval": review["approval"]}
            parts = [app.sign({**base, "credentials": [{"vault": name, "password": password, "purpose": role}]})
                     for name, role in (("alice", "authorize"), ("bob", "sponsor"))]
            with self.assertRaises(ValueError):
                app.assemble({**base, "fragments": [parts[0]["fragments"]]})
            signed = app.assemble({**base, "fragments": [part["fragments"] for part in parts]})
            block = self.certify(self.network, [loads(signed["envelope"])])
            for who in ("alice", "bob", "treasury"):
                entry, = wallet_sdk.activity([block], who)["entries"]
                self.assertEqual((entry["fee_sponsor"], entry["fee"], entry["id"]), ("bob", "2", signed["id"]))
