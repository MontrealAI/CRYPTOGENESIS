"""Exercise the enrolled native SOV two-family floor with disposable credentials."""

from contextlib import closing
from copy import deepcopy
import unittest
from unittest.mock import patch

from cryptogenesis import governance, ledger, wallet
from cryptogenesis.node import NodeError
from qualification.distributed_peer import leader, signed_message
from qualification.native_history import NativeHistory
from qualification.native_signer import DeviceKey
from qualification.unified_rules import Routes, StandardNativeLedger, StandardNativeStore
from qualification.wallet_journey import SealingFixture
from tests import test_sov_constitution


class SovFamilyContinuityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_sov_constitution.ConstitutionalFoundingTests.setUpClass()

    def setUp(self):
        self.fixture = test_sov_constitution.ConstitutionalFoundingTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.fixed, _, _, _ = self.fixture.chartered_founder_genesis()

    def payment(self, chain, amount):
        body = chain.transaction("transfer", "founder", {"to": "payee-0", "amount": amount})
        return ledger.envelope(body, signatures=wallet.sign_message(
            chain.crypto, self.fixture.keys["founder"], ledger.tx_message(body),
        ))

    def _prove_round_abstention(self, chain, body, unavailable):
        roles = sorted(chain.state["validators"])
        rules = Routes(chain, [body], outages=(unavailable,), prepared_timeouts=True)
        candidate = rules.proposals[0]
        available = next(suite for suite in ledger.PQ_ONLY_ALGORITHMS if suite != unavailable)
        proposer = leader(roles, 0, body["height"])
        for role in roles:
            keys = {available: self.fixture.keys[role][available]}
            packets = [
                {"kind": "timeout", "validator": role, "round": 0},
                {"kind": "prevote", "validator": role, "round": 0, "proposal": candidate},
                {"kind": "precommit", "validator": role, "round": 0, "proposal": candidate},
                {"kind": "application", "validator": role, "proposal": candidate},
            ]
            if role == proposer:
                packets.append({"kind": "proposal", "validator": role, "round": 0,
                                "proposal": candidate, "prior": -1})
            self.assertFalse(rules.can_sign_proposal(keys, candidate))
            for packet in packets:
                self.assertIsNone(rules.sign_packet(keys, packet, signed_message(rules, packet)))

        # Genuine statements from the available fixture credentials do not
        # become a finality certificate by combining them across seats.
        statement = chain.finality_message(body)
        incomplete = {role: wallet.sign_message(chain.crypto, {available: self.fixture.keys[role][available]},
                                                  statement) for role in roles[:chain.quorum]}
        with self.assertRaisesRegex(ledger.LedgerError, "insufficient distinct active signature families"):
            chain.commit({"body": body, "certificate": incomplete})

    def test_one_unavailable_family_holds_native_sov_until_both_routes_return(self):
        dynamic = {**self.fixed.genesis, "validator_capacity": ledger.SOV_DYNAMIC_ROSTER_PROFILE,
                   "validator_roster_review": deepcopy(self.fixture.policy)}
        for genesis in (self.fixed.genesis, dynamic):
            chain = StandardNativeLedger(genesis, self.fixture.crypto)
            with self.subTest(dynamic=chain.dynamic_sov_roster):
                fixture = SealingFixture(chain, self.fixture.validators, self.fixture.keys)
                fixture.include(self.payment(chain, 12))
                parent = fixture.ledger
                checkpoint = {"height": parent.height, "chain_id": parent.chain_id, "block_id": parent.tip}
                before = parent.state
                outstanding = self.payment(parent, 27)
                candidate = parent.prepare_block([outstanding])
                for unavailable in ledger.PQ_ONLY_ALGORITHMS:
                    with self.subTest(unavailable=unavailable):
                        self._prove_round_abstention(parent, candidate, unavailable)
                        with self.assertRaisesRegex(ledger.LedgerError, "retirement must leave at least two"):
                            governance.prepare_request(parent, "retire_family",
                                                       {"family": parent._family(unavailable)})
                        with self.assertRaisesRegex(ledger.LedgerError, "reserve admission is unavailable"):
                            governance.prepare_request(parent, "admit_reserve",
                                                       {"algorithm": ledger.RESEARCH_RESERVE_ALGORITHM})
                        owner = deepcopy(outstanding)
                        del owner["signatures"][unavailable]
                        with self.assertRaisesRegex(ledger.LedgerError, "insufficient distinct active signature families"):
                            parent.prepare_block([owner])
                        self.assertEqual((checkpoint["height"], checkpoint["block_id"]), (parent.height, parent.tip))
                        self.assertEqual(before, parent.state)
                # Finish the same reviewed intent once its original two
                # signer families are available again. No policy is changed.
                fixture.include(outstanding)
                continued = fixture.ledger
                self.assertEqual(candidate, fixture.seals[-1]["native_block"]["body"])
                self.assertEqual(checkpoint["chain_id"], continued.chain_id)
                self.assertEqual(before["retired_families"], continued.state["retired_families"])
                self.assertEqual(before["validators"], continued.state["validators"])
                self.assertEqual(before["founder_authority"], continued.state["founder_authority"])
                self.assertEqual(before["accounts"]["founder"]["policy"], continued.state["accounts"]["founder"]["policy"])
                self.assertEqual(10**18, sum(row["balance"] for row in continued.state["accounts"].values()))
                with closing(NativeHistory(genesis, continued.chain_id, lambda index: fixture.seals[index - 1],
                                           backend=parent.crypto, retain_blocks=False)) as observer:
                    restored, _ = observer.advance(continued.height, continued.tip, checkpoint=checkpoint)
                self.assertEqual(continued.state_commitment(), restored.state_commitment())

    def test_device_family_preflight_does_not_invoke_any_broker_or_write_a_lock(self):
        genesis, crypto = self.fixed.genesis, self.fixed.crypto
        validator = self.fixture.validators[0]
        enrolled = self.fixture.keys[validator]
        devices = {suite: DeviceKey(suite, key.public_key, "/unconnected-disposable-broker", 1000)
                   for suite, key in enrolled.items()}
        proposal = self.fixed.prepare_block([self.payment(self.fixed, 31)])
        for index, unavailable in enumerate(ledger.PQ_ONLY_ALGORITHMS):
            for mode in ("missing", "unavailable"):
                with self.subTest(suite=unavailable, mode=mode):
                    configured = {suite: route for suite, route in devices.items()
                                  if mode != "missing" or suite != unavailable}
                    with closing(StandardNativeStore(
                        self.fixture.root / f"signer-{index}-{mode}", genesis, validator=validator, crypto=crypto,
                        wallet_resolver=lambda *_: configured,
                    )) as store:
                        store.device_decision = {"fixture": "disposable native decision"}
                        if mode == "unavailable":
                            store.outages = frozenset((unavailable,))
                        with patch.object(DeviceKey, "sign", autospec=True) as invoke:
                            with self.assertRaisesRegex(NodeError, "native finality route is unavailable"):
                                store.vote(proposal)
                            invoke.assert_not_called()
                        self.assertEqual(0, store.db.execute("SELECT count(*) FROM votes").fetchone()[0])
                        self.assertEqual((0, self.fixed.tip), (store.ledger.height, store.ledger.tip))

        def sign_disposable(route, backend, message, *, evidence):
            self.assertIs(evidence, store.device_decision)
            return backend.sign(enrolled[route.algorithm], message)

        with closing(StandardNativeStore(
            self.fixture.root / "restored-routes", genesis, validator=validator, crypto=crypto,
            wallet_resolver=lambda *_: devices,
        )) as store:
            store.device_decision = {"fixture": "disposable native decision"}
            with patch.object(DeviceKey, "sign", autospec=True, side_effect=sign_disposable) as invoke:
                vote = store.vote(proposal)
            self.assertEqual(2, invoke.call_count)
            self.assertEqual(set(ledger.PQ_ONLY_ALGORITHMS), set(vote["signatures"]))
            self.fixed.validate_vote(proposal, vote)
            self.assertEqual(1, store.db.execute("SELECT count(*) FROM votes").fetchone()[0])
