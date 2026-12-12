"""A TEST seal hint is disposable. No hint conveys signing or finality authority."""
from base64 import b64encode
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis.wallet_storage import private_lock
from qualification import proof_components as proofs
from qualification.component_transport import SharedPageCache, SHARED_SEAL_SLOTS
from qualification.remote_component_consensus import RemoteComponentNode
from qualification.shared_proof_reservation import SharedProofReservation


class PublicSealHints(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.cache = SharedPageCache(root / "disposable")
        self.pool = root / "pool"
        self.pool.mkdir()
        self.archive = root / "retained"
        self.scope = dict(chain_id="TEST-a", parent="tip-b", height=123, epoch=8, roster="governed")
        self.packet = {"seal": {"votes": [
            {family: b64encode(bytes([i]) * size).decode()
             for family, size in zip(proofs.SUITES, proofs.WIDTHS, strict=True)} for i in range(17)]}}
        self.prepared = proofs.prepare(self.packet, "seal", self.scope)
        SharedProofReservation.create(self.pool, 20_000_000)
        with closing(SharedProofReservation(self.pool, 20_000_000)) as budget:
            budget.publish(self.archive, self.prepared)
        self.manifest = self.archive / "manifest.json"
        self.cache.announce(self.scope, self.manifest)
        self.slot, self.key = self.cache._seal_slot(self.scope)

    def test_split_pages_reopen_and_independent_locked_history(self):
        self.assertEqual(self.slot.stat().st_size, 64)
        reopened = SharedPageCache(self.cache.root)
        self.assertEqual(reopened.candidate(self.scope, self.pool), self.packet["seal"])
        self.slot.unlink()
        with private_lock(self.cache.root / "writer.lock"):
            self.cache.announce(self.scope, self.manifest)
        self.assertIsNone(reopened.candidate(self.scope, self.pool))
        self.assertEqual(proofs.load(self.archive, "seal", self.scope), self.packet)

    def test_each_coordinate_is_bound_even_after_rekeying_hint(self):
        old = self.slot.read_bytes()
        for field, replacement in dict(chain_id="TEST-c", parent="fork-d", height=123+SHARED_SEAL_SLOTS,
                                       epoch=9, roster="different").items():
            scope = {**self.scope, field: replacement}
            with self.subTest(field):
                self.assertIsNone(self.cache.candidate(scope, self.pool))
                self.cache.announce(scope, self.manifest)
                self.assertIsNone(self.cache.candidate(scope, self.pool))
                self.slot.write_bytes(old)

    def test_ring_is_bounded_and_eviction_never_removes_history(self):
        for i in range(SHARED_SEAL_SLOTS + 1):
            self.cache.announce(dict(self.scope, height=i+123), self.manifest)
        self.assertEqual(len(list(self.cache.root.glob("seal-*.bin"))), SHARED_SEAL_SLOTS)
        self.assertIsNone(self.cache.candidate(self.scope, self.pool))
        self.assertEqual(proofs.load(self.archive, "seal", self.scope), self.packet)

    def test_missing_or_damaged_index_manifest_or_pair_is_a_miss(self):
        raw = self.slot.read_bytes()
        for bad in (raw[:-1], raw + b"!", self.key + bytes(32)):
            self.slot.write_bytes(bad)
            self.assertIsNone(self.cache.candidate(self.scope, self.pool))
        self.slot.write_bytes(raw)
        shared_manifest = self.pool / "manifests" / (raw[32:].hex() + ".bin")
        shared_manifest.unlink()
        shared_manifest.write_bytes(b"{}\n")
        self.assertIsNone(self.cache.candidate(self.scope, self.pool))
        shared_manifest.write_bytes(self.manifest.read_bytes())
        (self.pool / (next(iter(self.prepared.pages)) + ".pairs")).unlink()
        self.assertIsNone(self.cache.candidate(self.scope, self.pool))
        self.assertEqual(proofs.load(self.archive, "seal", self.scope), self.packet)

    def test_rejected_candidate_resumes_normal_peer_selection(self):
        visits = []
        node = SimpleNamespace(ledger=SimpleNamespace(_state={}), peer=None, active=False,
            _proof_scope=lambda: self.scope, shared_page_cache=self.cache, shared_certified_pool=self.pool,
            local_candidates=0, _inbound_context=None, inventory_poll=False, coalesced_poll=False,
            _discovery_roles=lambda identities, route: identities, remote_endpoints={"provider": 1},
            inbound=SimpleNamespace(seen={}, discovery=lambda endpoint, **opts: visits.append(endpoint),
                                    packet=lambda *args, **kwargs: {"seal": "remote"}),
            requests=SimpleNamespace(map=map))
        fetch = RemoteComponentNode._fetch_peers(node, ("provider",), "/certified/123")
        self.assertEqual(next(fetch), self.packet["seal"])
        self.assertEqual(visits, [])
        # A complete but invalid seal must not starve the next provider.
        self.assertEqual(next(fetch), "remote")
        self.assertEqual(visits, [1])
        node.active = True
        self.assertEqual(list(RemoteComponentNode._fetch_peers(node, ("provider",), "/certified/123")), ["remote"])

    def test_rehashed_wrong_signature_never_installs_before_valid_fallback(self):
        from copy import deepcopy

        from cryptogenesis import ledger, wallet
        from qualification.live_admission import LiveNode
        from qualification.unified_network import StandardCrypto
        from qualification.unified_rules import StandardNativeLedger
        from qualification.wallet_journey import SealingFixture

        crypto = StandardCrypto()
        roles = tuple(f"v-{i}" for i in range(4))
        governors = tuple(f"g-{i}" for i in range(4))
        keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                for name in (*roles, *governors, "alice", "bob")}
        policies = {name: ledger.make_policy(key.values()) for name, key in keys.items()}
        genesis = ledger.make_genesis(
            {name: dict(balance=500, policy=policies[name]) for name in ("alice", "bob")},
            {role: policies[role] for role in roles}, pq_only=True, native_rounds=True, sustained_rounds=True,
            validator_replacement=True, governors={name: policies[name] for name in governors},
            native_asset={"symbol": "TEST", "decimals": 0}, validator_capacity=ledger.COMPONENT_TEST_PROFILE)
        parent = StandardNativeLedger(genesis, crypto)
        fixture = SealingFixture(parent, roles, keys)
        body = parent.transaction("transfer", "alice", dict(to="bob", amount=10))
        fixture.include(ledger.envelope(body, wallet.sign_message(crypto, keys["alice"], ledger.tx_message(body))))
        valid = fixture.seals[0]
        scope = proofs.anchor(parent)
        for suite, width in zip(proofs.SUITES, proofs.WIDTHS, strict=True):
            with self.subTest(suite):
                forged = deepcopy(valid)
                forged["native_block"]["certificate"][roles[0]][suite] = b64encode(bytes(width)).decode()
                target = self.archive.parent / ("rehashed-" + suite)
                prepared = proofs.prepare({"seal": forged}, "seal", scope)
                with closing(SharedProofReservation(self.pool, 20_000_000)) as budget:
                    budget.publish(target, prepared)
                self.cache.announce(scope, target / "manifest.json")
                installs = []
                node = SimpleNamespace(ledger=parent, peer=None, active=False, identity="standby",
                    _proof_scope=lambda: scope, shared_page_cache=self.cache, shared_certified_pool=self.pool,
                    local_candidates=0, _inbound_context=None, inventory_poll=False, coalesced_poll=False,
                    _discovery_roles=lambda identities, route: identities, remote_endpoints={"provider": 1},
                    inbound=SimpleNamespace(seen={}, discovery=lambda endpoint, **opts: None,
                                            packet=lambda *args, **kwargs: {"seal": valid}),
                    requests=SimpleNamespace(map=map), _admit_local=lambda: None,
                    _certificate_neighbors=lambda: ("provider",), checkpoint_witnesses=(),
                    _after_install=lambda: None,
                    _install=lambda seal, source, advanced: installs.append((seal, source, advanced.tip)))
                node._fetch_peers = lambda peers, path: RemoteComponentNode._fetch_peers(node, peers, path)
                LiveNode.poll(node)
                self.assertEqual(node.local_candidates, 1)
                self.assertEqual(installs, [(valid, "peer-sync", fixture.ledger.tip)])
