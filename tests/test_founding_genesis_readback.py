from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import codec, financial_gate, genesis_ceremony, ledger, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from qualification import founding_control
from qualification import founding_genesis_readback as readback
from qualification.founding_monetary_rehearsal import PROFILE, exact_allocations


class FoundingGenesisReadbackTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proposal = {
            "schema": PROFILE, "status": "owner-review", "symbol": "SOV", "decimals": 9,
            "genesis_supply_whole_units": 1_000_000_000, "post_genesis_issuance_atoms": 0,
            "allocation_basis_points": {"frontier-reserve": 5_000, "network-security": 2_000,
                                        "ecosystem": 1_500, "treasury": 978, "founder": 522},
        }
        _, allocations = exact_allocations(cls.proposal)
        validators = tuple(f"validator-{index}" for index in range(4))
        governors = tuple(f"governor-{index}" for index in range(4))
        accounts = (*allocations, "fees")
        crypto = OpenSSLCrypto()
        keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                for name in (*accounts, *validators, *governors)}
        policies = {name: ledger.make_policy(key.values()) for name, key in keys.items()}
        cls.authority_keys = {f"activation-{i}": wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for i in range(4)}
        cls.founder_keys = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
        cls.activation_policy = {
            "schema": financial_gate.FOUNDING_POLICY,
            "authorities": {name: ledger.make_policy(bundle.values()) for name, bundle in cls.authority_keys.items()},
            "founder": {"identity": "founder-activation", "policy": ledger.make_policy(cls.founder_keys.values())},
        }
        cls.genesis = ledger.make_genesis(
            {name: {"balance": allocations.get(name, 0), "policy": policies[name]} for name in accounts},
            {name: policies[name] for name in validators}, "Disposable SOV readback fixture",
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={name: policies[name] for name in governors},
            native_asset={"symbol": "SOV", "decimals": 9},
            native_fees={"collector": "fees", "transfer": 1, "registration": 1},
            validator_economics={"share_bps": 1_000, "payees": dict(zip(validators, allocations))},
            financial_authority=financial_gate.policy_pin(cls.activation_policy),
        )
        chain = ledger.Ledger(cls.genesis)
        ports = {name: 9010 + index for index, name in enumerate(validators)}
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": cls.genesis,
                     "chain_id": chain.chain_id, "ports": ports}
        cls.consents = {"chain_id": chain.chain_id, "ports": ports, "approvals": [
            genesis_ceremony.approve(candidate, chain.chain_id, role, name, keys[name])
            for role, names in (("owner", accounts), ("validator", validators), ("governor", governors))
            for name in names
        ]}
        cls.topology = {"format": "cryptogenesis.peer-topology.v1", "chain_id": chain.chain_id,
                        "peers": {name: {"address": "127.0.0.1", "port": port, "name": "localhost",
                                         "pin": sha256(name.encode()).hexdigest()}
                                  for name, port in ports.items()},
                        "observer_pins": [sha256(b"test observer").hexdigest()]}
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.topology_path = Path(directory.name) / "topology.json"
        source = codec.canonical(cls.topology)
        cls.topology_path.write_bytes(source)
        cls.review = {"schema": readback.REVIEW, "chain_id": chain.chain_id, "source": "a" * 40,
                      "topology_sha256": sha256(source).hexdigest(), "proposal": codec.digest(PROFILE, cls.proposal),
                      "allocation_accounts": {role: role for role in allocations}}
        cls.expected_review = codec.digest(readback.REVIEW, cls.review)

    def verify(self, **changes):
        return readback.verify(**({"genesis": self.genesis, "consents": self.consents, "proposal": self.proposal,
                                   "review": self.review, "expected_review": self.expected_review,
                                   "topology_path": self.topology_path} | changes))

    def test_reconciles_disposable_genesis_without_authorizing_activation(self):
        receipt = self.verify()
        self.assertEqual(receipt["opening_supply_atoms"], "1000000000000000000")
        self.assertEqual(receipt["allocations_atoms"]["founder"], "52200000000000000")
        self.assertEqual((receipt["validators"], receipt["observer_leaves"]), (4, 1))
        self.assertFalse(receipt["activation_checked"])

    def test_rejects_changes_to_reviewed_amounts_and_role_consents(self):
        with self.assertRaisesRegex(ValueError, "independently retained commitment"):
            self.verify(expected_review=codec.digest(readback.REVIEW, {}))
        proposal = {**self.proposal, "genesis_supply_whole_units": 900_000_000}
        with self.assertRaisesRegex(ValueError, "monetary proposal differs"):
            self.verify(proposal=proposal)
        genesis = deepcopy(self.genesis)
        genesis["accounts"]["founder"]["balance"] -= 1
        genesis["accounts"]["fees"]["balance"] += 1
        review = {**self.review, "chain_id": ledger.Ledger(genesis).chain_id}
        with self.assertRaisesRegex(ValueError, "exact reviewed allocations"):
            self.verify(genesis=genesis, review=review, expected_review=codec.digest(readback.REVIEW, review))
        consents = {**self.consents, "approvals": self.consents["approvals"][:-1]}
        with self.assertRaisesRegex(ValueError, "must attest"):
            self.verify(consents=consents)
        with self.assertRaisesRegex(ValueError, "different genesis"):
            self.verify(consents={**self.consents, "chain_id": "TEST"})

    def test_retains_a_separately_pinned_valueless_test_genesis(self):
        genesis = deepcopy(self.genesis)
        del genesis["financial_authority"]
        genesis["native_asset"] = {"symbol": "TEST", "decimals": 9}
        chain_id = ledger.Ledger(genesis).chain_id
        review = {**self.review, "test_chain_id": chain_id}
        pins = {"review": review, "expected_review": codec.digest(readback.REVIEW, review)}
        self.assertEqual(self.verify(test_genesis=genesis, **pins)["test_chain_id"], chain_id)
        with self.assertRaisesRegex(ValueError, "valueless TEST"):
            self.verify(test_genesis=self.genesis, **pins)
        with self.assertRaisesRegex(ValueError, "separately retained chain"):
            self.verify(test_genesis={**genesis, "name": "Another TEST ceremony"}, **pins)
        with self.assertRaises(ValueError):
            self.verify(**pins)

    def test_founder_review_only_reports_evidenced_progress(self):
        test_genesis = deepcopy(self.genesis)
        del test_genesis["financial_authority"]
        test_genesis["native_asset"] = {"symbol": "TEST", "decimals": 9}
        test_chain = ledger.Ledger(test_genesis).chain_id
        review = {**self.review, "test_chain_id": test_chain}
        package = founding_control.review_package(
            self.genesis, self.consents, self.proposal, review, codec.digest(readback.REVIEW, review),
            self.topology_path, test_genesis,
        )
        self.assertEqual(package["readback"]["test_chain_id"], test_chain)
        self.assertEqual(package["dimensions"]["genesis"]["state"], "QUALIFYING")
        self.assertIsNone(package["dimensions"]["constitution"]["state"])
        self.assertTrue(package["dimensions"]["constitution"]["evidence"])
        self.assertEqual(package["dimensions"]["security"], {"state": None, "evidence": []})
        self.assertFalse(package["financial_authorization"]["available"])
        with TemporaryDirectory() as directory:
            output = Path(directory) / "review"
            founding_control.write_review(output, package)
            self.assertEqual(wallet.read_json(output / "review.json"), package)
            for language, title in (("en", "The birth of a sovereign economy"),
                                    ("fr", "La naissance d’une économie souveraine")):
                page = (output / f"review-{language}.html").read_text(encoding="utf-8")
                self.assertIn(title, page)
                self.assertIn('<button type="button" disabled', page)
                self.assertNotIn("<script", page)
            with self.assertRaisesRegex(ValueError, "new review directory"):
                founding_control.write_review(output, package)

    def test_founder_review_distinguishes_signed_readiness_and_both_signed_decisions(self):
        test_genesis = deepcopy(self.genesis)
        del test_genesis["financial_authority"]
        test_genesis["native_asset"] = {"symbol": "TEST", "decimals": 9}
        review = {**self.review, "test_chain_id": ledger.Ledger(test_genesis).chain_id}
        context = (self.genesis, self.consents, self.proposal, review, codec.digest(readback.REVIEW, review),
                   self.topology_path, test_genesis)
        release = {"release_sha": review["source"], "topology_sha256": review["topology_sha256"]}
        crypto = OpenSSLCrypto()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            documents = root / "founding-package"
            documents.mkdir()
            for filename in financial_gate.FOUNDING_FILES.values():
                (documents / filename).write_text(f"Disposable test evidence {filename}\\n", encoding="utf-8")
            constitution = documents / financial_gate.FOUNDING_FILES["constitution"]
            constitution.write_text("Texte constitutionnel de qualification & review", encoding="utf-8")

            statement = {
                "schema": financial_gate.FOUNDING_APPROVAL, "chain_id": review["chain_id"], "release": review["source"],
                "topology_sha256": review["topology_sha256"], "issued_at": 100, "valid_until": 160,
                "founding_package": financial_gate.package_commitments(documents),
                "review_evidence": {label: codec.digest("test-evidence", label)
                                    for label in ("security", "operators", "hardware", "recovery", "economics", "legal")},
            }
            authority = {
                "statement": statement,
                "approvals": {name: wallet.sign_message(crypto, self.authority_keys[name], financial_gate.message(statement))
                              for name in tuple(self.authority_keys)[:3]},
            }
            wallet.write_json(root / "release.json", release)
            wallet.write_json(root / "activation-policy.json", self.activation_policy)
            wallet.write_json(root / "founding-review.json", authority)

            ready = founding_control.review_package(*context, admission=root, at_unix=110)
            self.assertEqual(ready["authority_review"]["valid_until"], 160)
            self.assertEqual(ready["dimensions"]["validators"]["evidence"], [statement["review_evidence"]["operators"]])
            self.assertFalse(ready["financial_authorization"]["checked"])
            self.assertIsNone(ready["dimensions"]["activation"]["state"])
            output = root / "verified-review"
            founding_control.write_review(output, ready, admission=root)
            self.assertIn("Texte constitutionnel de qualification &amp; review",
                          (output / "review-en.html").read_text(encoding="utf-8"))
            transcripts = {}
            for decision, filename in founding_control.DECISION_FILES.items():
                download = f'download="{filename}"'
                for language in ("en", "fr"):
                    self.assertIn(download, (output / f"review-{language}.html").read_text(encoding="utf-8"))
                request = wallet.read_json(output / filename)
                self.assertEqual(request["decision"], decision)
                self.assertEqual(request["statement"], statement)
                self.assertEqual(request["review_id"], ready["authority_review"]["review_id"])
                self.assertEqual(request["authority_policy"], self.genesis["financial_authority"])
                transcripts[decision] = b64decode(request["transcript_base64"], validate=True)
            self.assertEqual(transcripts["constitution_adoption"], financial_gate.constitution_message(statement))
            self.assertEqual(transcripts["founder_activation"], financial_gate.founder_activation_message(statement))
            self.assertNotEqual(*transcripts.values())

            activation = {
                **authority,
                "constitution_adoption": wallet.sign_message(
                    crypto, self.founder_keys, transcripts["constitution_adoption"]),
                "founder_activation": wallet.sign_message(
                    crypto, self.founder_keys, transcripts["founder_activation"]),
            }
            wallet.write_json(root / "activation-approval.json", activation)
            approved = founding_control.review_package(*context, admission=root, at_unix=110)
            self.assertEqual(approved["dimensions"]["constitution"]["state"], "QUALIFIED")
            self.assertEqual(approved["dimensions"]["activation"]["state"], "QUALIFIED")
            self.assertTrue(approved["financial_authorization"]["checked"])
            self.assertFalse(approved["financial_authorization"]["available"])
            complete_output = root / "verified-approvals"
            founding_control.write_review(complete_output, approved, admission=root)
            self.assertIn("Protected founder decisions verified",
                          (complete_output / "review-en.html").read_text(encoding="utf-8"))
            for filename in founding_control.DECISION_FILES.values():
                self.assertFalse((complete_output / filename).exists())

            with self.assertRaisesRegex(ValueError, "unavailable or expired"):
                founding_control.review_package(*context, admission=root, at_unix=160)
            constitution.write_text("Changed terms after verification", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed after verification"):
                founding_control.write_review(root / "substituted-review", approved, admission=root)

    def test_rejects_topology_changes_and_requires_an_observer_leaf(self):
        with TemporaryDirectory() as directory:
            topology_path = Path(directory) / "topology.json"
            source = codec.canonical({**self.topology, "observer_pins": []})
            topology_path.write_bytes(source)
            with self.assertRaisesRegex(ValueError, "independent SHA-256 pin"):
                self.verify(topology_path=topology_path)
            review = {**self.review, "topology_sha256": sha256(source).hexdigest()}
            with self.assertRaisesRegex(ValueError, "observer leaf"):
                self.verify(topology_path=topology_path, review=review,
                            expected_review=codec.digest(readback.REVIEW, review))
