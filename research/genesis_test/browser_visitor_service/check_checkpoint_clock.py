"""TEST only. Exercise the original owner checkpoint method on synthetic native heads."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import history, ledger, wallet
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from community_window import LocalOwner, NAMES, Window, durable_claims


class CheckpointSeconds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backend = StandardCrypto()
        seats = tuple(f"seat-{i}" for i in range(4))
        governors = tuple(f"governor-{i}" for i in range(4))
        accounts = ("sponsor", "visitor", "fees")
        witnesses = (*NAMES, "witness-3")
        keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
                for name in seats + governors + accounts + witnesses}

        def policy(name):
            return ledger.make_policy(keys[name].values())

        genesis = ledger.make_genesis(
            {n: dict(balance=10000 if n == "sponsor" else 0, policy=policy(n)) for n in accounts},
            {n: policy(n) for n in seats}, name="Disposable TEST checkpoint clock", pq_only=True,
            validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={n: policy(n) for n in governors}, native_asset=dict(symbol="TEST", decimals=0),
            native_fees=dict(collector="fees", transfer=9, registration=14))
        initial = StandardNativeLedger(genesis, backend)
        net = SealingFixture(initial, seats, keys)
        cls.heads, cls.seals = {0: initial}, {}
        for number in range(1, 8):
            body = net.ledger.transaction("transfer", "sponsor", dict(to="visitor", amount=1))
            signed = wallet.sign_message(backend, keys["sponsor"], ledger.tx_message(body))
            net.include(ledger.envelope(body, signatures=signed))
            cls.seals[number] = net.seals[-1]
            cls.heads[number] = verify_certified(cls.heads[number - 1], cls.seals[number])
        cls.backend = backend
        cls.witnesses = {n: keys[n] for n in witnesses}
        cls.policy = dict(schema=history.POLICY, chain_id=initial.chain_id, version=1,
                          witness_threshold=2, minimum_height=1, maximum_age_seconds=3600,
                          witnesses={n: dict(threshold=2, keys={k: pair.public_key for k, pair in keys[n].items()})
                                     for n in witnesses})
        cls.pin = history.policy_digest(cls.policy)
        head = cls.heads[5]
        stmt = dict(schema=history.STATEMENT, chain_id=head.chain_id, height=5, block_id=head.tip,
                    state_root=head.state_commitment(), policy_digest=cls.pin, policy_version=1,
                    issued_at=1000, valid_until=4600)
        cp = history.assemble([history._sign(n, keys[n], stmt, cls.policy, backend) for n in NAMES])
        cls.floor, _ = history.authenticate(cls.policy, cls.pin, cp, at_unix=1000, backend=backend)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.wall = 1000.10
        self.steady = 0.0
        # A fixture of just the checkpoint inputs. No production scope,
        # journal, unlock, coordinator, network, or real owner is constructed.
        win = Window("a"*64, 1100, lambda *_: True, clock=lambda: self.wall, steady=lambda: self.steady)
        self.owner = SimpleNamespace(window=win, backend=self.backend, claim=durable_claims(self.root),
                                     policy=self.policy, profile={"pin": self.pin}, _keys=self.witnesses,
                                     anchor=self.floor.copy(), proposed=None)

    def issue(self, height, renew=False):
        child = self.heads[height]
        seal = None if renew else self.seals[height]
        old = self.owner.anchor
        cp, fragments = LocalOwner._checkpoint(self.owner, child, seal)
        self.assertEqual(history.assemble(fragments), cp)
        self.assertEqual(set(cp["approvals"]), set(NAMES))
        mark, keys = history.authenticate(self.policy, self.pin, cp, previous=old, minimum_height=height,
                                          at_unix=self.owner.window.guard(), backend=self.backend)
        self.assertEqual(mark, self.owner.proposed[1])
        self.assertEqual(mark["issued_at"], int(self.wall))
        self.assertEqual(mark["block_id"], child.tip)
        if seal is not None:
            observed = verify_certified(self.heads[height-1], seal, witness_keys=keys)
            history._observes_history(keys, mark)(observed, seal["native_block"])
            self.assertEqual(observed.state_commitment(), mark["state_root"])
        self.owner.anchor = mark
        self.owner.proposed = None

    def test_two_native_children_within_one_second(self):
        self.wall = 1000.35
        self.issue(6)
        self.wall = 1000.60
        self.issue(7)
        self.assertEqual({p.name for p in self.root.iterdir()}, {"block-6.claim", "block-7.claim"})

    def test_same_tip_renewal_requires_a_later_second(self):
        with self.assertRaises(ValueError):
            self.issue(5, renew=True)
        self.assertFalse(list(self.root.iterdir()))
        self.wall = 1001.10
        self.issue(5, renew=True)
        self.wall = 1001.35
        self.issue(6)

    def test_invalid_time_and_height_do_not_consume_claims(self):
        for h in (4, 5, 7):
            with self.assertRaises(ValueError):
                self.issue(h)
        self.owner.anchor["issued_at"] = 1001
        with self.assertRaises(ValueError):
            self.issue(6)
        self.assertFalse(list(self.root.iterdir()))

    def test_claim_survives_reopening(self):
        self.wall = 1001.0
        self.issue(6)
        self.owner.anchor = self.floor.copy()
        self.owner.claim = durable_claims(self.root)
        with self.assertRaises(FileExistsError):
            self.issue(6)

    def test_expiry_still_must_cover_stop(self):
        self.owner.window.stop = 4600
        with self.assertRaises(ValueError):
            self.issue(6)
        self.assertFalse(list(self.root.iterdir()))

    def test_exact_stop_refuses_before_claim(self):
        self.wall = 1100
        with self.assertRaises(ValueError):
            self.issue(6)
        self.assertFalse(list(self.root.iterdir()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
