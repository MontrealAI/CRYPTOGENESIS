from copy import deepcopy
from hashlib import sha1, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import active_commissions, application_storage, delayed_settlement, evolution_archive, evolution_constitution
from cryptogenesis import evolution_registry as registry, evolution_transitions, finality_construction, ledger
from cryptogenesis import state_pages, wallet
from cryptogenesis.codec import digest
from qualification import direct_round, versioned_seals
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute.batch_campaign import material


def descriptor(label, spec=None):
    data = label.encode("ascii")
    return registry.descriptor(label, sha1(data).hexdigest(), digest("dependency", label),
                               spec or digest("specification", label), digest("evidence", label))


class CertifiedContinuityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, cls.seats, cls.keys, cls.base = material()

    def test_signed_evolution_archival_and_mixed_format_cold_replay(self):
        components = {**registry.BASE, finality_construction.COMPONENT: finality_construction.ORIGINAL}
        roles = {k: wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for k in components}
        cfg = {"history": evolution_archive.PROFILE, "constitution": evolution_constitution.pin(),
               "active": {k: descriptor(v) for k, v in components.items()},
               "reviewers": {k: ledger.make_policy(key.values()) for k, key in roles.items()}}
        genesis = {**self.base, registry.FIELD: cfg}
        net = SealingFixture(StandardNativeLedger(genesis, self.crypto), self.seats, self.keys)
        transitions = [
            ("cryptography", finality_construction.PREHASHED, finality_construction.SPECIFICATION),
            ("consensus", evolution_transitions.CONSENSUS_V2, evolution_transitions.specification("consensus")),
            ("storage", evolution_transitions.STORAGE_V2, evolution_transitions.specification("storage")),
        ]
        segments = registry.MAX_TRANSITIONS // evolution_archive.WINDOW + 1
        archived = segments * evolution_archive.WINDOW
        transitions += [("verification", f"auditor-{i}", None) for i in range(archived)]
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            for i, (component, implementation, spec) in enumerate(transitions):
                chain = net.ledger
                installed = registry.active(chain.state, component)
                plan = {"component": component, "previous": digest("evolution-capability-v1", installed),
                        "successor": descriptor(implementation, spec), "constitution": cfg["constitution"],
                        "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}
                body = chain.transaction(registry.KIND, "governance", plan, valid_for=1)
                approvals = {name: wallet.sign_message(self.crypto, self.keys[name], ledger.tx_message(body))
                             for name in sorted(chain.state["governors"])[:chain.quorum]}
                reviewer = wallet.sign_message(self.crypto, roles[component], ledger.proof_message(body))
                packet = ledger.envelope(body, proof=reviewer, approvals=approvals)
                if i == 0:
                    for change in ({"approvals": {}}, {"proof": {}}):
                        with self.assertRaises(ValueError):
                            chain.prepare_block([packet | change])
                net.include(packet)
                seal = net.seals[-1]
                if i >= 2:
                    self.assertEqual(seal["format"], direct_round.FORMAT)
                if evolution_transitions.uses(chain._state, "storage", evolution_transitions.STORAGE_V2):
                    versioned_seals.write(directory, net.ledger.height, {"source": "local-quorum", "seal": seal})
                else:
                    wallet.write_json(directory / f"{net.ledger.height:08d}.json", seal)
            tip = net.ledger
            state = tip.state
            from qualification.checkpoint_sync import _validate_state
            _validate_state(tip, state, tip.height)
            registry.validate_snapshot(genesis, state, tip.height)
            self.assertGreater(archived, registry.MAX_TRANSITIONS)
            self.assertEqual(state[registry.FIELD]["archive"]["count"], archived)
            self.assertEqual(len(state[registry.FIELD]["transitions"]), 3)
            cold = NativeHistory(genesis, tip.chain_id, seal_reader(directory), retain_blocks=False)
            restored, _ = cold.advance(tip.height, tip.tip)
            self.assertEqual(restored.state_commitment(), tip.state_commitment())
            self.assertEqual(restored.state["accounts"], state["accounts"])
            self.assertEqual(sum(v["balance"] for v in state["accounts"].values()),
                             sum(v["balance"] for v in genesis["accounts"].values()))

    def test_disconnected_intent_conflict_and_certified_inclusion(self):
        origin = StandardNativeLedger(self.base, self.crypto)
        actor = "worker-0"
        def transfer(units):
            body = origin.transaction("transfer", actor, {"to": "worker-1", "amount": units,
                                      "fee": self.base["native_fees"]["transfer"]}, valid_for=3)
            return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[actor], ledger.tx_message(body)))
        packet, alternative = transfer(3), transfer(4)
        first = delayed_settlement.pack(origin, packet, self.keys[actor])
        second = delayed_settlement.pack(origin, alternative, self.keys[actor])
        self.assertEqual(delayed_settlement.reconcile(origin, origin, first, ancestor_tip=origin.tip)["status"], "eligible-to-forward")
        with self.assertRaises(ValueError):
            delayed_settlement.inspect(origin, {**first, "provenance": second["provenance"]})
        net = SealingFixture(origin, self.seats, self.keys)
        net.include(packet)
        self.assertEqual(delayed_settlement.reconcile(origin, net.ledger, second, ancestor_tip=origin.tip)["status"], "nonce-consumed")
        inclusion = (net.ledger, net.seals[0]["native_block"], net.ledger.tip)
        self.assertEqual(delayed_settlement.reconcile(origin, net.ledger, first, ancestor_tip=origin.tip, inclusion=inclusion)["status"], "certified")
        with self.assertRaises(ValueError):
            delayed_settlement.reconcile(origin, net.ledger, second, ancestor_tip=origin.tip, inclusion=inclusion)

    def test_witnesses_renew_the_same_signed_history_under_new_archive_keys(self):
        from cryptography.hazmat.primitives import serialization
        from cryptogenesis import evidence_renewal as renewal
        origin = StandardNativeLedger(self.base, self.crypto)
        body = origin.transaction("transfer", "worker-0", {"to": "worker-1", "amount": 1})
        packet = ledger.envelope(body, wallet.sign_message(self.crypto, self.keys["worker-0"], ledger.tx_message(body)))
        net = SealingFixture(origin, self.seats, self.keys)
        net.include(packet)
        pins = delayed_settlement.pins(net.ledger)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "seals").mkdir()
            wallet.write_json(root / "genesis.json", self.base)
            wallet.write_json(root / "seals" / "00000001.json", net.seals[0])
            certificates, policies, trusted = [], [], []
            for suite, (key_type, *_) in renewal.SUITES.items():
                keys = {f"witness-{i}": key_type.generate() for i in range(3)}
                roster = {name: key.public_key().public_bytes(serialization.Encoding.Raw,
                          serialization.PublicFormat.Raw).hex() for name, key in keys.items()}
                policy = {"suite": suite, "roster": roster, "threshold": 3}
                pin = renewal.policy_pin(policy)
                from unittest.mock import patch
                with patch.object(renewal, "version", return_value="0"), self.assertRaisesRegex(
                        ValueError, "exact historical witness dependency profile"):
                    renewal.validate_policy(policy, pin)
                statement = renewal.prepare(root, pins, policy, pin, certificates[-1] if certificates else None)
                endorsements = {name: renewal.witness_sign(statement, policy, pin, name, key) for name, key in keys.items()}
                certificates.append({"statement": statement, "signatures": endorsements})
                policies.append(policy)
                trusted.append(pin)
            result = renewal.verify(root, pins, certificates, policies, trusted)
            self.assertEqual(result["verified_suites"], list(renewal.SUITES))
            self.assertFalse(result["monetary_authority"])
            with self.assertRaises(ValueError):
                renewal.verify(root, pins, certificates[::-1], policies, trusted)

    def test_governed_growth_at_129_concurrent_funded_jobs(self):
        from cryptogenesis import commission_archive, frontier_institution as institution, monetary_constitution
        from qualification import institution_fixture as fixture
        from qualification.checkpoint_sync import _validate_state

        backend, seats, keys, genesis = fixture.material()
        genesis[monetary_constitution.FIELD]["annual_limit"] = 129
        genesis[active_commissions.FIELD] = {"profile": active_commissions.PROFILE, "pages": 8}
        net = SealingFixture(StandardNativeLedger(genesis, backend), seats, keys)
        index = commission_archive.Index()
        def include(packet):
            net.include(packet)
            index.record(packet, net.ledger.height)
        def instrument(start, stop):
            chain = net.ledger
            steps = []
            for i in range(start, stop):
                identity = f"work-{i:03}"
                tag = sha256(identity.encode("ascii")).hexdigest()
                steps.append({"job": identity, "work_id": tag, "criteria": tag, "payee": "worker-0",
                              "beneficiary": "sponsor-0", "amount": 1, "deadline": 100 + 4*i, "category": "verification"})
            return fixture.govern(chain, keys, institution.ISSUE, institution.prepare(chain, index, "research", steps[0]["criteria"], steps))
        for start in range(0, 128, 16):
            include(instrument(start, start + 16))
        with self.assertRaisesRegex(ValueError, "capacity"):
            net.ledger.prepare_block([instrument(128, 129)])
        grow = fixture.govern(net.ledger, keys, active_commissions.KIND, {"pages": 9})
        with self.assertRaises(ValueError):
            net.ledger.prepare_block([grow | {"approvals": {}}])
        include(grow)
        include(instrument(128, 129))
        chain = net.ledger
        orders = chain.state["omega_reserve"]["commissions"]
        self.assertEqual(len(orders), 129)
        self.assertEqual(institution.held(genesis, chain.state), 129)
        record = active_commissions.proof(chain, "work-128")
        self.assertEqual(active_commissions.verify(record, chain.state_commitment(), "work-128"), orders["work-128"])
        with self.assertRaisesRegex(ValueError, "annual"):
            chain.prepare_block([instrument(129, 130)])
        _validate_state(chain, chain.state, chain.height)

    def test_physical_pages_and_implementation_commitments(self):
        for name, module in (("consensus", direct_round), ("storage", versioned_seals)):
            self.assertEqual(sha256(Path(module.__file__).read_bytes()).hexdigest(), evolution_transitions.ADAPTER_SHA256[name])
        initial = StandardNativeLedger(self.base, self.crypto)
        state = initial.state
        state["omega_reserve"] = {"active_pages": 9, "commissions": {f"task-{i:03}": {"amount": i+1} for i in range(144)}}
        manifest = state_pages.index(state)
        pages = dict(zip(manifest["pages"], state_pages.contents(state), strict=True))
        self.assertEqual(state_pages.restore(manifest, pages.__getitem__), state)
        self.assertIn(("commissions", active_commissions.SIZE, 144), state_pages.layout(manifest))
        bad = deepcopy(manifest)
        bad["metadata"]["omega_reserve"]["active_pages"] = 8
        with self.assertRaises(ValueError):
            state_pages.layout(bad)
        for used in (state_pages.APP_PAGE_ENVELOPE + 1, application_storage.MAX_PAGES):
            state_pages.validate_storage({"profile": application_storage.PROFILE, "pages": used, "reserved_bytes": 1})
        with self.assertRaises(ValueError):
            state_pages.validate_storage({"pages": state_pages.APP_PAGE_ENVELOPE+1, "reserved_bytes": 1})
