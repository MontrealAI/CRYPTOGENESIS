"""Native TEST succession with a pending cross-domain obligation."""
from copy import deepcopy
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import governance, ledger, native_federation as federation, upgrade_review as review, wallet
from qualification import federated_succession as lab
from qualification.checkpoint_sync import _validate_state
from qualification.unified_rules import StandardNativeLedger

SOURCE = sha1(Path(__file__).read_bytes(), usedforsecurity=False).hexdigest()


class Succession(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.materials = [lab.material(SOURCE) for _ in range(2)]
        cls.raw = [row[-1] for row in cls.materials]
        cls.allocation, cls.geneses = federation.partition(cls.raw)

    def setUp(self):
        self.chains = [StandardNativeLedger(g, m[0]) for g, m in zip(self.geneses, self.materials)]
        self.chain = self.chains[0]

    def motion(self, payload, people=lab.ORIGINAL, index=0, role=None):
        _, _, keys, roles, _ = self.materials[index]
        return lab.govern(self.chains[index], keys, roles[role or payload["component"]], payload, people)

    def include(self, item, index=0):
        chain = self.chains[index]
        _, seats, keys, _, _ = self.materials[index]
        body = chain.prepare_block([item])
        message = chain.finality_message(body)
        votes = {seat: wallet.sign_message(chain.crypto, keys[seat], message) for seat in seats[:3]}
        block = dict(body=body, certificate=votes)
        chain.commit(block)
        _validate_state(StandardNativeLedger(chain.genesis, chain.crypto), chain.state, chain.height)
        return federation.receipt(chain, block)

    def test_predecessor_selects_rule_and_actual_governors_must_match_detached_review(self):
        first = lab.proposal(self.chain, review.COMPONENT, SOURCE)
        with self.assertRaisesRegex(ValueError, "not active"):
            self.chain.prepare_block([self.motion(dict(first, reviewed_governors=list(lab.ORIGINAL)))])
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.motion(first, role="wasm")])
        self.include(self.motion(first))
        next_edge = lab.proposal(self.chain, "storage", SOURCE)
        with self.assertRaisesRegex(ValueError, "named governors"):
            self.chain.prepare_block([self.motion(next_edge)])
        bound = review.bind(self.chain, next_edge, reversed(lab.ORIGINAL))
        request = governance.prepare_request(self.chain, "admit_capability", bound, valid_for=1)
        inspection = governance.inspect_request(self.chain, request)
        self.assertEqual(set(inspection["validators"]), set(lab.ORIGINAL))
        other = ("governor-0", "governor-1", "governor-3")
        with self.assertRaisesRegex(ValueError, "actual approvals differ"):
            self.chain.prepare_block([self.motion(bound, other)])
        with self.assertRaisesRegex(ValueError, "actual approvals differ"):
            self.chain.prepare_block([self.motion(bound, (*lab.ORIGINAL, "governor-3"))])
        request_id = inspection["request_id"]
        fragments = []
        with TemporaryDirectory() as directory:
            for name in (*lab.ORIGINAL, "storage", "governor-3"):
                path = Path(directory) / name
                role = name == "storage"
                keys = self.materials[0][3 if role else 2][name]
                wallet.save_wallet(path, keys)
                if name == "governor-3":
                    with self.assertRaisesRegex(ValueError, "unknown validator"):
                        governance.sign_request(self.chain, request, request_id, path, name, next(iter(keys)))
                    continue
                for algorithm in keys:
                    fragments.append(governance.sign_request(
                        self.chain, request, request_id, path, name, algorithm, purpose="proof" if role else "approve"))
        self.include(governance.combine_fragments(self.chain, request, request_id, fragments))
        bad = self.chain.state
        del bad["evolution_registry"]["transitions"][-1][review.BINDING]
        with self.assertRaisesRegex(ValueError, "named governors"):
            _validate_state(StandardNativeLedger(self.chain.genesis, self.chain.crypto), bad, 2)

    def test_no_unknown_rule_downgrade_or_invalid_quorum(self):
        p = lab.proposal(self.chain, review.COMPONENT, SOURCE)
        forged = dict(p, successor=dict(p["successor"], implementation="uninstalled-v3"))
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.motion(forged)])
        self.include(self.motion(p))
        downgrade = lab.proposal(self.chain, review.COMPONENT, SOURCE)
        downgrade["successor"] = lab.descriptor(review.ORIGINAL, SOURCE)
        with self.assertRaisesRegex(ValueError, "downgrade"):
            self.chain.prepare_block([self.motion(review.bind(self.chain, downgrade, lab.ORIGINAL))])
        for names in ([], list(reversed(lab.ORIGINAL)), [lab.ORIGINAL[0]]*3, [*lab.ORIGINAL, "unknown"]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                self.chain.prepare_block([self.motion(dict(downgrade, reviewed_governors=names))])

    def test_retired_governor_cannot_return_via_snapshot(self):
        _, _, keys, _, _ = self.materials[0]
        payload = dict(outgoing="governor-0", incoming="governor-4",
                       policy=ledger.make_policy(keys["governor-4"].values()))
        self.include(lab.govern(self.chain, keys, keys["governor-4"], payload, lab.ORIGINAL, "replace_governor"))
        for name in ("retired_governors", "revoked_governor_keys"):
            state = self.chain.state
            state[name] = []
            with self.assertRaisesRegex(ValueError, "epoch"):
                _validate_state(StandardNativeLedger(self.chain.genesis, self.chain.crypto), state, 1)

    def test_voters_and_certificate_preimages_are_immutable(self):
        for kind in ("add_validator", "replace_validator", "rotate_validator", "retire_family"):
            with self.assertRaises(ValueError):
                self.chain.transaction(kind, "governance", {})
        payload = dict(lab.proposal(self.chain, "storage", SOURCE), component="consensus")
        with self.assertRaisesRegex(ValueError, "fixed voting"):
            self.chain.prepare_block([self.motion(payload)])
        with self.assertRaises(ValueError):
            federation.partition([self.raw[0], {k: v for k, v in self.raw[1].items() if k != "evolution_registry"}])
        for key, change in (("native_asset", {"symbol": "SOV", "decimals": 9}),
                            ("native_compute", dict(self.raw[0]["native_compute"], profile=lab.native.PROFILE))):
            _, bound = federation.partition([dict(self.raw[0], **{key: change}), self.raw[1]])
            with self.assertRaises(ValueError):
                StandardNativeLedger(bound[0], self.chain.crypto)

    def test_remote_certificate_before_and_after_governance_epoch(self):
        origin, remote = self.chains
        def tx(i, actor, kind, data):
            return lab.signed(self.chains[i], self.materials[i][2], actor, kind, data)

        for n in (17, 7):
            outputs = [{"to": 1, "recipient": "worker-3", "amount": n}]
            item = tx(0, "sponsor-3", "domain_reserve", federation.reservation_payload(outputs))
            proof = self.include(item)
            identity = federation.entitlement(item["body"], 0)
            if n == 17:
                for i, chain in enumerate(self.chains):
                    self.include(self.motion(lab.proposal(chain, review.COMPONENT, SOURCE), index=i), i)
                bad = origin.state
                bad["epoch"] = bad["governance_nonce"] = 2
                with self.assertRaisesRegex(ValueError, "epoch"):
                    _validate_state(StandardNativeLedger(origin.genesis, origin.crypto), bad, 2)
            self.assertEqual(federation.reconcile(self.chains, self.allocation)["in_transit"], n)
            data = dict(entitlement=identity, output=0, receipt=proof)
            altered = deepcopy(data)
            altered["receipt"]["block"]["body"]["epoch"] ^= 1
            with self.assertRaises(ValueError):
                remote.prepare_block([tx(1, "worker-3", "domain_claim", altered)])
            claim = self.include(tx(1, "worker-3", "domain_claim", data), 1)
            with self.assertRaises(ValueError):
                remote.prepare_block([tx(1, "worker-3", "domain_cancel", data)])
            close = dict(entitlement=identity, receipt=claim)
            with self.assertRaises(ValueError):
                origin.prepare_block([tx(0, "sponsor-3", "domain_refund", close)])
            self.include(tx(0, "sponsor-3", "domain_settle", close))
            self.assertEqual(federation.reconcile(self.chains, self.allocation)["in_transit"], 0)
        self.assertEqual(remote.state["accounts"]["worker-3"]["balance"], 10024)
