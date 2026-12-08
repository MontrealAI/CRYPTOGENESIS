from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import history, ledger, submission, wallet, wallet_enrollment, wallet_sdk
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import JourneyNetwork, SealingFixture


class WalletJourneyCheckpointTests(TestCase):
    def test_checkpoint_covers_slow_hosted_journey_and_expires_at_policy_limit(self):
        with ExitStack() as resources:
            root = Path(resources.enter_context(TemporaryDirectory()))
            journey = JourneyNetwork(root, resources, in_process=True)
            bundle = wallet.read_json(journey.bundle_path)
            issued_at = bundle["statement"]["issued_at"]
            valid_until = bundle["statement"]["valid_until"]
            self.assertEqual(valid_until - issued_at, journey.witness_policy["maximum_age_seconds"])
            history.authenticate(journey.witness_policy, journey.witness_pin, bundle,
                                 at_unix=issued_at + 25 * 60, backend=journey.crypto)
            with self.assertRaisesRegex(history.HistoryError, "checkpoint is expired"):
                history.authenticate(journey.witness_policy, journey.witness_pin, bundle,
                                     at_unix=valid_until, backend=journey.crypto)


class SponsoredEnrollmentTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.roles = tuple(f"validator-{i}" for i in range(4))
        governors = tuple(f"governor-{i}" for i in range(4))
        names = ("sponsor", "treasury", "issuer", "first", "second", *cls.roles, *governors)
        cls.keys = {name: wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS) for name in names}
        policies = {name: ledger.make_policy(keys.values()) for name, keys in cls.keys.items()}
        genesis = ledger.make_genesis(
            {"sponsor": {"balance": 1000, "policy": policies["sponsor"]},
             "treasury": {"balance": 0, "policy": policies["treasury"]}},
            {role: policies[role] for role in cls.roles}, native_asset={"symbol": "TEST", "decimals": 0},
            pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
            governors={name: policies[name] for name in governors},
            native_fees={"collector": "treasury", "registration": 14, "transfer": 9},
        )
        cls.chain = StandardNativeLedger(genesis, cls.crypto)
        cls.policy = {
            "schema": wallet_enrollment.POLICY, "chain_id": cls.chain.chain_id, "sponsor": "sponsor",
            "issuer": policies["issuer"], "amount": 100, "fee_limit": 14, "budget": 114, "valid_until": 30,
        }

    def sponsor_fragments(self, chain, request, approved):
        self.sponsor_signs += 1
        return [wallet_sdk._fragment(chain, request, approved, key, "authorize")
                for key in self.keys["sponsor"].values()]

    def _input(self, chain, broker, owner, *, expiry=20):
        card = wallet_sdk.receive_card(chain.chain_id, owner, ledger.make_policy(self.keys[owner].values()))
        statement = {"schema": wallet_enrollment.GRANT, "policy": broker.pin, "card": card["fingerprint"],
                     "valid_until": expiry}
        grant = {"statement": statement, "signatures": wallet.sign_message(
            self.crypto, self.keys["issuer"], wallet_enrollment.grant_message(statement))}
        return card, grant

    def _possession(self, chain, broker, owner):
        card, grant = self._input(chain, broker, owner)
        prepared = broker.prepare(chain, card, grant)
        request, review = prepared["request"], prepared["review"]
        proof = [wallet_sdk._fragment(chain, request, review["request_id"], key, "proof")
                 for key in self.keys[owner].values()]
        return card, grant, request, proof

    def test_bounded_retry_reconciles_after_interrupted_delivery_and_certification(self):
        self.sponsor_signs = 0
        chain = self.chain.fork()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pool = submission.TransactionPool(root / "pool", chain.chain_id)
            pin = wallet_enrollment.policy_pin(self.policy)
            broker = wallet_enrollment.SponsoredEnrollment(root / "journal", self.policy, pin, pool, self.sponsor_fragments)
            card, grant, request, proof = self._possession(chain, broker, "first")
            different_card, _ = self._input(chain, broker, "second")
            with self.assertRaisesRegex(ValueError, "different sponsor policy or wallet"):
                broker.prepare(chain, different_card, grant)
            with self.assertRaisesRegex(ValueError, "invalid possession receipt"):
                broker.enroll(chain, card, grant, request, [{**proof[0], "receipt": "AAAA"}, proof[1]])
            self.assertEqual(self.sponsor_signs, 0)
            with patch.object(pool, "submit", side_effect=OSError("interrupted after durable sponsor reservation")):
                with self.assertRaises(OSError):
                    broker.enroll(chain, card, grant, request, proof)
            self.assertEqual(self.sponsor_signs, 1)

            restarted = wallet_enrollment.SponsoredEnrollment(
                root / "journal", self.policy, pin, pool, self.sponsor_fragments,
            )
            receipt = restarted.resume(chain, card, grant)
            self.assertEqual(receipt["state"], "queued")
            self.assertEqual(restarted.enroll(chain, card, grant, request, proof), receipt)
            with self.assertRaisesRegex(ValueError, "processing another registration"):
                restarted.enroll(chain, *self._possession(chain, restarted, "second"))
            self.assertEqual(self.sponsor_signs, 1)

            _, proposal = pool._plans(chain, [], reserve=False, count=1)[0]
            item = proposal["transactions"][0]
            native = SealingFixture(chain, self.roles, self.keys)
            native.include(item)
            verified = native.ledger
            pool._plans(verified, [native.seals[0]["native_block"]], reserve=False, count=1)
            certified = restarted.resume(verified, card, grant)
            self.assertEqual(certified["state"], "certified")
            self.assertEqual(certified["id"], receipt["id"])
            self.assertEqual(verified.state["accounts"]["first"]["balance"], 100)
            with self.assertRaisesRegex(ValueError, "budget is exhausted"):
                restarted.enroll(verified, *self._possession(verified, restarted, "second"))
            self.assertEqual(self.sponsor_signs, 1)

    def test_distinct_financial_asset_and_unpinned_policy_are_refused(self):
        self.sponsor_signs = 0
        other = StandardNativeLedger({**self.chain.genesis, "native_asset": {"symbol": "SOV", "decimals": 9}}, self.crypto)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pool = submission.TransactionPool(root / "pool", other.chain_id)
            policy = {**self.policy, "chain_id": other.chain_id}
            pin = wallet_enrollment.policy_pin(policy)
            with self.assertRaisesRegex(ValueError, "independently retained"):
                wallet_enrollment.SponsoredEnrollment(root / "journal", policy, "x", pool, self.sponsor_fragments)
            broker = wallet_enrollment.SponsoredEnrollment(root / "journal", policy, pin, pool, self.sponsor_fragments)
            with self.assertRaisesRegex(ValueError, "sponsored TEST chain"):
                broker.prepare(other, *self._input(other, broker, "first"))
            self.assertEqual(self.sponsor_signs, 0)
