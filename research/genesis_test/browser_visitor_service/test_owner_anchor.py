"""Native, disposable regression for the owner's checkpoint construction only.

Run from the repository root with PYTHONPATH=. python3 -B
research/genesis_test/browser_visitor_service/test_owner_anchor.py
No live custody, enrollment, unlock, cloud or grant requests.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from types import SimpleNamespace
import unittest

from cryptogenesis import history, ledger, wallet
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from community_window import LocalOwner, NAMES, Window, durable_claims


class OwnerCheckpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = crypto = StandardCrypto()
        seats = tuple(f"validator-{i}" for i in range(4))
        governors = tuple(f"governor-{i}" for i in range(4))
        witnesses = (*NAMES, "witness-3")
        balances = {"alice": 100, "bob": 100, "fees": 0, "sponsor": 9700}
        keys = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                for n in (*seats, *governors, *witnesses, *balances)}

        def policy(name):
            return ledger.make_policy(keys[name].values())

        genesis = ledger.make_genesis(
            {n: dict(balance=b, policy=policy(n)) for n, b in balances.items()},
            {n: policy(n) for n in seats}, name="Disposable owner checkpoint TEST", pq_only=True,
            validator_replacement=True, validator_capacity="valueless-bounded-validator-expansion-v2",
            native_rounds=True, sustained_rounds=True, governors={n: policy(n) for n in governors},
            native_asset=dict(symbol="TEST", decimals=0),
            native_fees=dict(collector="fees", transfer=9, registration=14))
        fixture = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
        for i in range(6):
            body = fixture.ledger.transaction("transfer", "alice", dict(to="bob", amount=1))
            signatures = wallet.sign_message(crypto, keys["alice"], ledger.tx_message(body))
            fixture.include(ledger.envelope(body, signatures))
            if i == 4:
                cls.head = fixture.ledger
        cls.next_head, cls.seal = fixture.ledger, fixture.seals[-1]
        cls.witnesses = {n: keys[n] for n in NAMES}
        cls.policy = dict(schema=history.POLICY, chain_id=cls.head.chain_id, version=1,
                          witness_threshold=2, minimum_height=1, maximum_age_seconds=3600,
                          witnesses={n: {k: v for k, v in policy(n).items() if k != "version"}
                                     for n in witnesses})
        history.require_dual_family_witnesses(cls.policy)
        cls.pin = history.policy_digest(cls.policy)
        issued = int(time()) - 10
        statement = dict(schema=history.STATEMENT, chain_id=cls.head.chain_id, policy_digest=cls.pin,
                         policy_version=1, height=5, block_id=cls.head.tip,
                         state_root=cls.head.state_commitment(), issued_at=issued, valid_until=issued + 3600)
        previous = history.assemble([history._sign(n, keys[n], statement, cls.policy, crypto) for n in NAMES])
        cls.anchor, _ = history.authenticate(cls.policy, cls.pin, previous, at_unix=issued, backend=crypto)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.owner = SimpleNamespace(
            window=Window("a" * 64, int(time()) + 300, lambda *_: True),
            anchor=self.anchor, profile={"pin": self.pin}, policy=self.policy,
            backend=self.crypto, claim=durable_claims(Path(temp.name).resolve()),
            _keys=self.witnesses, proposed=None)

    def exercise(self, head, seal):
        cp, fragments = LocalOwner._checkpoint(self.owner, head, seal)
        self.assertEqual(cp, history.assemble(fragments))
        self.assertEqual(set(cp["approvals"]), set(NAMES))
        self.assertEqual(cp["statement"]["schema"], history.STATEMENT)
        self.assertIn("valid_until", cp["statement"])
        anchor, witness_keys = history.authenticate(self.policy, self.pin, cp,
            at_unix=cp["statement"]["issued_at"], minimum_height=head.height,
            previous=self.anchor, backend=self.crypto)
        self.assertEqual(anchor, history.retained_anchor(cp["statement"]))
        self.assertEqual(anchor["schema"], history.ANCHOR)
        self.assertNotIn("valid_until", anchor)
        self.assertEqual(self.owner.proposed, (head, anchor, witness_keys, cp))
        with self.assertRaises(FileExistsError):
            LocalOwner._checkpoint(self.owner, head, seal)
        return cp

    def test_same_height_renewal(self):
        cp = self.exercise(self.head, None)
        self.assertGreater(cp["statement"]["issued_at"], self.anchor["issued_at"])
        self.assertEqual(cp["statement"]["block_id"], self.anchor["block_id"])

    def test_newly_certified_block(self):
        self.assertEqual(len(self.seal["native_block"]["certificate"]), 3)
        self.assertEqual(self.exercise(self.next_head, self.seal)["statement"]["height"], 6)

    def test_conflicting_retained_history(self):
        self.owner.anchor = dict(self.anchor, block_id=self.next_head.tip)
        with self.assertRaises(history.HistoryError):
            LocalOwner._checkpoint(self.owner, self.head, None)
        self.assertIsNone(self.owner.proposed)


if __name__ == "__main__":
    unittest.main()
