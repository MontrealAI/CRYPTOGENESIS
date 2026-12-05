"""Certified time composes with the pinned direct quorum and durable vote storage."""

from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from cryptogenesis import evolution_constitution, evolution_registry as registry, evolution_transitions, ledger, wallet
from cryptogenesis.codec import digest, loads
from qualification import direct_round, direct_timed_round
from qualification.unified_rules import StandardNativeStore
from qualification.wallet_journey import SealingFixture
from sovereign_compute import prague_temporal_execution, prague_temporal_intent
from tests import test_certified_time_governance as temporal


class DirectTimedRound(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = temporal.CertifiedTimeGovernance
        cls.fixture.setUpClass()

    def direct_parent(self, previous, timestamp=None):
        fixture = self.fixture
        component = "consensus"
        terms = {
            "component": component,
            "successor": registry.descriptor(evolution_transitions.CONSENSUS_V2, temporal.SOURCE,
                                              fixture.evidence, evolution_transitions.specification(component),
                                              fixture.evidence),
            "constitution": evolution_constitution.pin(),
            "previous": digest("evolution-capability-v1", registry.active(previous.state, component)),
            "parent": previous.tip, "state_root": previous.state_commitment(), "height": previous.height + 1,
        }
        body = previous.transaction(registry.KIND, "governance", terms, valid_for=1)
        approvals = {name: wallet.sign_message(fixture.backend, fixture.keys[name], ledger.tx_message(body))
                     for name in sorted(previous.state["governors"])[:previous.quorum]}
        review = wallet.sign_message(fixture.backend, fixture.reviewers[component], ledger.proof_message(body))
        archive = SealingFixture(previous, fixture.seats, fixture.keys)
        archive.include(ledger.envelope(body, approvals=approvals, proof=review), timestamp=timestamp)
        return archive.ledger

    def qualify(self, parent, adapter, timestamp):
        fixture = self.fixture
        height = parent.height + 1
        proposer = evolution_transitions.proposer(parent.state, height)
        participants = [proposer, *(name for name in fixture.seats if name != proposer)][:parent.quorum]
        context = {"chain_id": parent.chain_id, "height": height, "parent_hash": parent.tip}
        packet = fixture.payment(parent)
        installed, exchange = [], {}

        def peer(store):
            return SimpleNamespace(ledger=store.ledger, store=store, identity=store.validator,
                                   queue=SimpleNamespace(pending=lambda: []), server=SimpleNamespace(sealed={}),
                                   _fetch_peers=lambda names, channel: [exchange.get(name) for name in names],
                                   _install=lambda seal, provenance: installed.append(seal), _after_install=lambda: None)

        def store(root, name):
            current = StandardNativeStore(root / name, fixture.genesis, validator=name, crypto=fixture.backend,
                                          wallet_resolver=lambda policy, retired: fixture.keys[name], certified_base=parent)
            current.outages = frozenset()
            clock_sample = temporal.ANCHOR + 30
            current.live_clock = SimpleNamespace(observe=Mock(return_value=clock_sample))
            return current

        def round_once(current):
            neighbors = [name for name in participants if name != current.identity]
            adapter.poll(current, neighbors)
            return loads(current.server.sealed[direct_round.CHANNEL])

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            with closing(store(root, proposer)) as first:
                node = peer(first)
                adapter.poll(node, [])
                self.assertIsNone(first.pending_vote(context)["record"])
                node.queue.pending = lambda: [packet]
                exchange[proposer] = round_once(node)
                self.assertEqual(first.pending_vote(context)["record"]["proposal"], exchange[proposer]["proposal"])
            with ExitStack() as open_peers:
                for name in participants[1:]:
                    follower = open_peers.enter_context(closing(store(root, name)))
                    exchange[name] = round_once(peer(follower))
                    self.assertEqual(exchange[name]["proposal"], exchange[proposer]["proposal"])
                prior = open_peers.enter_context(closing(store(root, proposer)))
                vote = prior.pending_vote(context)["record"]["vote"]
                prior.live_clock.observe.side_effect = AssertionError("durable retry sampled the clock")
                self.assertEqual(round_once(peer(prior)), exchange[proposer])
                self.assertEqual(vote, exchange[proposer]["vote"])
                advanced = direct_round.verify(parent, installed[-1])
                body = installed[-1]["native_block"]["body"]
                self.assertEqual((advanced.height, body["height"]), (height, height))
                if timestamp is None:
                    self.assertNotIn("timestamp", body)
                    self.assertNotIn("slot", body)
                else:
                    self.assertEqual((body["timestamp"], body["slot"]), (timestamp, timestamp - temporal.ANCHOR))
                self.assertEqual(len(installed[-1]["native_block"]["certificate"]), parent.quorum)

    def test_certified_time_uses_pinned_seal_and_exact_durable_retry(self):
        fixture = self.fixture
        parent = self.direct_parent(fixture.resource)
        archive = SealingFixture(parent, fixture.seats, fixture.keys)
        archive.include(fixture.admission(parent, prague_temporal_intent.PROFILE,
                                         prague_temporal_execution.specification()))
        self.assertTrue(archive.ledger.requires_certified_time)
        self.qualify(archive.ledger, direct_timed_round, temporal.ANCHOR + 28)

    def test_legacy_direct_quorum_still_certifies_untimed_bodies(self):
        parent = self.direct_parent(self.fixture.resource)
        self.qualify(parent, direct_round, None)
        with self.assertRaisesRegex(ledger.LedgerError, "certified-time activation"):
            direct_timed_round.poll(SimpleNamespace(ledger=parent), [])
        self.assertEqual(sha256(Path(direct_round.__file__).read_bytes()).hexdigest(),
                         evolution_transitions.ADAPTER_SHA256["consensus"])

    def test_timed_governance_binds_the_signed_outgoing_checkpoint(self):
        previous = self.fixture.activation
        timestamp = temporal.ANCHOR + 10
        admitted = self.direct_parent(previous, timestamp=timestamp)
        transition = admitted.state[registry.FIELD]["transitions"][-1]
        self.assertEqual((transition["parent"], transition["state_root"]), (previous.tip, previous.state_commitment()))
        self.assertEqual(admitted.state["certified_time"], {"timestamp": timestamp, "slot": 10,
                                                           "height": admitted.height, "activation_height": previous.height})
        self.qualify(admitted, direct_timed_round, temporal.ANCHOR + 28)
