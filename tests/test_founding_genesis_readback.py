from base64 import b64decode
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
from http.client import HTTPConnection
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import (
    archive, browser_access, codec, financial_gate, founder_continuity, genesis_ceremony, history, history_renewal,
    ledger, multihost, pre_genesis_continuity, reserve_mandates, sov_constitution, submission, wallet, wallet_enrollment,
    wallet_sdk,
)
from cryptogenesis.crypto import OpenSSLCrypto
from qualification import financial_continuity, founding_control, founding_publication, operational_succession, production_release
from qualification import founding_genesis_readback as readback
from qualification import deployment_runtime, founding_bootstrap, founding_session, founding_web, genesis_release_ops
from qualification import repository_distribution, repository_financial_admission
from qualification.founding_monetary_rehearsal import PROFILE, exact_allocations
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from scripts import check_genesis_ownership
from tests.production_qualification_fixture import qualification_records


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
        cls.fixture_keys = keys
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

    def test_private_ownership_and_funding_review_binds_the_native_candidate(self):
        assurance = check_genesis_ownership
        evidence = codec.digest('disposable-ownership-evidence', {'fixture': True})
        private_review = {
            'schema': assurance.SCHEMA, 'genesis_review': self.expected_review,
            'allocations': {role: {'account': account, 'basis': 'direct', 'ownership': evidence,
                                   'custody': evidence, 'control': evidence}
                            for role, account in self.review['allocation_accounts'].items()},
            'financial_assessment': evidence, 'financial_disposition': 'covered-material-liabilities',
            'funding': [{'payer': evidence, 'currency': 'CAD', 'due_minor': 10,
                         'authorized_minor': 12, 'available_minor': 15, 'evidence': evidence}],
        }

        def verify(record, pin=None):
            return assurance.verify(self.genesis, self.proposal, self.review, self.expected_review,
                                    self.topology_path, record, pin or codec.digest(record['schema'], record))

        receipt = verify(private_review)
        self.assertEqual(receipt['allocation_bindings_checked'], 5)
        self.assertEqual(receipt['funding_positions_checked'], 1)
        self.assertFalse(receipt['legal_ownership_verified'])
        self.assertFalse(receipt['activation_checked'])
        self.assertNotIn(evidence, json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, 'independently retained review'):
            verify(private_review, codec.digest(assurance.SCHEMA, {}))
        with self.assertRaisesRegex(ValueError, 'native candidate'):
            verify(private_review | {'genesis_review': evidence})

        changed = deepcopy(private_review)
        changed['allocations']['ecosystem']['account'] = 'treasury'
        with self.assertRaisesRegex(ValueError, 'account differs for ecosystem'):
            verify(changed)
        changed = deepcopy(private_review)
        changed['allocations']['ecosystem']['personal_information'] = 'disposable test field'
        with self.assertRaisesRegex(ValueError, 'unexpected fields'):
            verify(changed)

        position = private_review['funding'][0]
        for field in ('authorized_minor', 'available_minor'):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, 'declared material liabilities exceed'):
                    verify(private_review | {'funding': [position | {field: 9}]})
        with self.assertRaisesRegex(ValueError, 'combine obligations'):
            verify(private_review | {'funding': [position, position]})
        with self.assertRaisesRegex(ValueError, 'reviewed financial disposition'):
            verify(private_review | {'funding': []})
        self.assertEqual(verify(private_review | {'funding': [], 'financial_disposition': 'no-material-liability'})[
            'funding_positions_checked'], 0)

        source = {'currency': 'CAD', 'capacity_minor': 10, 'available_from': '2026-12-10',
                  'available_through': '2026-12-10', 'evidence': evidence}
        liability = {key: position[key] for key in assurance.POSITION_FIELDS}
        liability.update(due_on='2026-12-10', draws={evidence: 10})
        shared = private_review | {'schema': assurance.SHARED_FUNDING_SCHEMA,
                                   'funding_sources': {evidence: source}, 'funding': [liability]}
        shared_receipt = verify(shared)
        self.assertEqual(shared_receipt['schema'], 'sovereign.genesis-ownership-review-receipt.v2')
        self.assertEqual(shared_receipt['funding_sources_checked'], 1)
        self.assertFalse(shared_receipt['legal_ownership_verified'])
        self.assertNotIn(evidence, json.dumps(shared_receipt))
        with self.assertRaisesRegex(ValueError, 'independently retained review'):
            verify(shared, codec.digest(assurance.SCHEMA, shared))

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
                self.assertIn('<button type="button" disabled aria-describedby="activation-hold">', page)
                self.assertEqual(page.count('id="activation-hold"'), 1)
                self.assertIn(f'<p id="activation-hold">{founding_control.COPY[language]["held"]}</p>', page)
                self.assertNotIn("<script", page)
            with self.assertRaisesRegex(ValueError, "new review directory"):
                founding_control.write_review(output, package)

    def test_bilingual_readback_displays_the_sealed_founder_and_accounts(self):
        genesis = deepcopy(self.genesis)
        crypto = OpenSSLCrypto()
        keys = dict(self.fixture_keys)
        for index, validator in enumerate(genesis["validators"]):
            name = f"payout-{index}"
            keys[name] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            genesis["accounts"][name] = {"balance": 0, "policy": ledger.make_policy(keys[name].values())}
            genesis["validator_economics"]["payees"][validator] = name
        founder = self.activation_policy["founder"]
        bindings = self.review["allocation_accounts"]
        terms = {role: {"purpose": codec.digest("test-reserve-purpose", role), "recipients": ["payout-0"],
                        "total_atoms": 500, "per_payment_atoms": 100, "from_height": 1, "through_height": 90}
                 for role in reserve_mandates.ROLES}
        genesis["founder_authority"] = {
            "schema": reserve_mandates.SCHEMA, **founder, "allocation_accounts": bindings,
            reserve_mandates.FIELD: terms,
        }
        chain_id = StandardNativeLedger(genesis, crypto).chain_id
        ports = self.consents["ports"]
        roles = [(role, name) for role, group in (("owner", "accounts"), ("validator", "validators"),
                                                 ("governor", "governors")) for name in genesis[group]]
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": genesis,
                     "chain_id": chain_id, "ports": ports}
        consents = {"chain_id": chain_id, "ports": ports, "approvals": [
            genesis_ceremony.approve(candidate, chain_id, role, name, keys[name]) for role, name in roles
        ]}
        consents["approvals"].append(genesis_ceremony.approve(
            candidate, chain_id, "founder", founder["identity"], self.founder_keys))
        test = deepcopy(self.genesis)
        del test["financial_authority"]
        test["native_asset"] = {"symbol": "TEST", "decimals": 9}
        topology_bytes = codec.canonical({**self.topology, "chain_id": chain_id})
        review = {**self.review, "chain_id": chain_id, "topology_sha256": sha256(topology_bytes).hexdigest(),
                  "test_chain_id": StandardNativeLedger(test, crypto).chain_id}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "topology.json"
            path.write_bytes(topology_bytes)
            package = founding_control.review_package(
                genesis, consents, self.proposal, review, codec.digest(readback.REVIEW, review), path, test)
        self.assertEqual(package["readback"]["founder_authority"]["allocation_accounts"], bindings)
        mandates = package["readback"]["reserve_mandates"]
        self.assertEqual({role: record["terms"] for role, record in mandates.items()}, terms)
        for language, title, mandates_title in (
            ("en", "Permanent Founder Authority", "Constitutional reserve mandates"),
            ("fr", "Autorité constitutionnelle permanente de la fondation", "Mandats constitutionnels des réserves"),
        ):
            page = founding_control.render(package, language)
            self.assertIn(title, page)
            self.assertIn(mandates_title, page)
            self.assertIn(mandates["treasury"]["id"], page)
            self.assertIn(terms["network-security"]["purpose"], page)
            self.assertIn("payout-0", page)
            self.assertIn(founder["identity"], page)
            self.assertIn("<td>frontier-reserve</td>", page)
            self.assertNotIn('download="genesis-activation-request.json"', page)

    def chartered_founding_fixture(self, root, *, release_manifest=None):
        crypto = OpenSSLCrypto()
        documents = root / "founding-package"
        documents.mkdir()
        for name in financial_gate.FOUNDING_FILES.values():
            (documents / name).write_text("Disposable founding input", encoding="utf-8")
        if release_manifest is not None:
            (documents / financial_gate.FOUNDING_FILES["release_manifest"]).write_bytes(release_manifest)
        charter = "Charte de continuité <test>"
        charter_hash = financial_gate.document_commitment(charter.encode())
        (documents / pre_genesis_continuity.FILES[pre_genesis_continuity.CHARTER]).write_text(charter, encoding="utf-8")
        bindings = self.review["allocation_accounts"]
        policy = {
            **self.activation_policy, "schema": financial_gate.DYNASTY_POLICY,
            "monetary_terms": {
                "schema": sov_constitution.TERMS, "allocation_accounts": bindings,
                "document": financial_gate.document_commitment(b"Disposable founding input"),
            },
        }
        genesis = deepcopy(self.genesis)
        keys = dict(self.fixture_keys)
        for validator in genesis["validators"]:
            name = f"payout-{validator}"
            keys[name] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            genesis["accounts"][name] = {"balance": 0, "policy": ledger.make_policy(keys[name].values())}
            genesis["validator_economics"]["payees"][validator] = name
        founder = policy["founder"]
        genesis["financial_authority"] = financial_gate.policy_pin(policy)
        genesis["founder_authority"] = {
            "schema": founder_continuity.SCHEMA, **founder, "allocation_accounts": bindings,
            pre_genesis_continuity.CHARTER: charter_hash, reserve_mandates.FIELD: {
                role: {"purpose": codec.digest("reserve-review", role), "recipients": [],
                       "total_atoms": 0, "per_payment_atoms": 0, "from_height": 1, "through_height": 100}
                for role in reserve_mandates.ROLES
            },
        }
        chain_id = StandardNativeLedger(genesis, crypto).chain_id
        ports = self.consents["ports"]
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": genesis,
                     "chain_id": chain_id, "ports": ports}
        consents = {"chain_id": chain_id, "ports": ports, "approvals": [
            genesis_ceremony.approve(candidate, chain_id, role, name, keys[name])
            for role, group in (("owner", "accounts"), ("validator", "validators"), ("governor", "governors"))
            for name in genesis[group]
        ]}
        consents["approvals"].append(genesis_ceremony.approve(candidate, chain_id, "founder", founder["identity"],
                                                            self.founder_keys))
        test = deepcopy(self.genesis)
        del test["financial_authority"]
        test["native_asset"] = {"symbol": "TEST", "decimals": 9}
        topology = root / "topology.json"
        topology_bytes = codec.canonical({**self.topology, "chain_id": chain_id})
        topology.write_bytes(topology_bytes)
        review = {**self.review, "chain_id": chain_id, "topology_sha256": sha256(topology_bytes).hexdigest(),
                  "test_chain_id": ledger.Ledger(test).chain_id}
        inputs = (genesis, consents, self.proposal, review, codec.digest(readback.REVIEW, review), topology, test)
        wallet.write_json(root / "activation-policy.json", policy)
        wallet.write_json(root / "release.json", {"release_sha": review["source"], "topology_sha256": review["topology_sha256"]})
        budget = documents / sov_constitution.BUDGET_FILE
        wallet.write_json(budget, {
            "schema": sov_constitution.BUDGET, "chain_id": chain_id, "transition": [],
            "evidence": {name: codec.digest("budget-review", name) for name in sov_constitution.EVIDENCE},
            "steady_state": {"interval": "steady", "gross_fee_floor_atoms": "0", "operators": {
                name: {"routine_cost_atoms": "0", "recovery_cost_atoms": "0", "reserve_cap_atoms": "0"}
                for name in genesis["validators"]
            }},
        })
        evidence = {name: codec.digest("review", name) for name in (
            "security", "operators", "hardware", "recovery", "legal", "founder-authority", "reserve-mandates",
            "founder-continuity",
        )}
        evidence["economics"] = financial_gate.document_commitment(budget.read_bytes())
        instrument = documents / pre_genesis_continuity.FILES[pre_genesis_continuity.RECORD]
        private = {field: codec.digest("private-continuity", field) for field in (
            "legal_authority", "designation", "independent_retention", "disposition_evidence",
        )}

        def record(state):
            instrument.write_bytes(codec.canonical({
                "schema": pre_genesis_continuity.SCHEMA, "holder": founder["identity"], "disposition": state, **private,
            }))
            statement = {
                "schema": financial_gate.FOUNDING_APPROVAL, "chain_id": chain_id, "release": review["source"],
                "topology_sha256": review["topology_sha256"], "issued_at": 100, "valid_until": 160,
                "founding_package": financial_gate.package_commitments(documents, continuity=True), "review_evidence": evidence,
            }
            review_packet = {
                "statement": statement, "approvals": {
                    name: wallet.sign_message(crypto, self.authority_keys[name], financial_gate.message(statement))
                    for name in tuple(self.authority_keys)[:3]
                },
            }
            wallet.write_json(root / "founding-review.json", review_packet, replace=True)
            return review_packet

        return inputs, candidate, policy, keys, private, record

    def test_dynasty_review_verifies_the_protected_request_and_redacts_public_assurance(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        inputs, _, policy, _, private, record = self.chartered_founding_fixture(root)
        for state, can_sign in (("holder-cleared", True), ("held", False)):
            packet = record(state)
            package = founding_control.review_package(*inputs, admission=root, at_unix=110)
            output = root / state
            founding_control.write_review(output, package, admission=root)
            request = output / founding_control.SIGNING_FILES["continuity_adoption"]
            self.assertEqual(request.is_file(), can_sign)
            for language in ("en", "fr"):
                review_html = (output / f"review-{language}.html").read_text()
                public_html = (output / f"continuity-assurance-{language}.html").read_text()
                self.assertIn("Charte de continuité &lt;test&gt;", review_html)
                self.assertNotIn("Charte de continuité <test>", public_html)
                self.assertNotIn(policy["founder"]["identity"], public_html)
                self.assertTrue(all(value not in public_html for value in private.values()))
            if can_sign:
                with patch.object(founding_control, "time", return_value=110):
                    verified = founding_control.verify_signing_request(
                        *inputs, admission=root, decision="continuity_adoption", request=request,
                    )
                self.assertEqual(b64decode(verified["request"]["transcript_base64"], validate=True),
                                 pre_genesis_continuity.adoption_message(packet["statement"]))

    def signed_ceremony_stage(self, stage, source, tree, *, issued=105, expires=140, software_only=False):
        stage.mkdir(mode=0o700)
        crypto = OpenSSLCrypto()
        identity = {"source": source, "tree": tree, "tag": production_release.TAG,
                    "repository": production_release.delivery.REPO}
        roles = {name: {"wheel": "validator.whl", "interpreter_sha256": "c" * 64, "configuration_sha256": "d" * 64}
                 for name in self.genesis["validators"]}
        files = {"validator.whl": ("validator", b"disposable wheel fixture")}
        for product in production_release.REQUIRED_PRODUCTS - {"validator"}:
            files[product + ".bin"] = (product, product.encode())
        if not software_only:
            for name in financial_gate.FOUNDING_RUNTIME_FILES.values():
                files[name] = ("validator", codec.canonical({"schema": deployment_runtime.SCHEMA, "roles": roles}))
        for name, (_, data) in files.items():
            (stage / name).write_bytes(data)
        manifest_path = stage / "release-manifest.json"
        wallet.write_json(manifest_path, {**identity, "schema": production_release.MANIFEST, "files": {
            name: {"product": product, "bytes": len(data), "sha256": sha256(data).hexdigest()}
            for name, (product, data) in files.items()
        }})
        schema, evidence = ((production_release.SOFTWARE_ACCEPTANCE, production_release.SOFTWARE_REVIEW_EVIDENCE)
                            if software_only else (production_release.ACCEPTANCE, production_release.REVIEW_EVIDENCE))
        wallet.write_json(stage / "acceptance-record.json", {**identity, "schema": schema,
                          "evidence": {name: codec.digest("fixture-acceptance", name) for name in evidence}})
        wallet.write_json(stage / "qualified-main-runs.json", qualification_records())
        signers = {f"publish-{i}": wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for i in range(3)}
        policy = {"schema": production_release.POLICY, "threshold": 3, "signers": {
            name: {family: key.public_key for family, key in bundle.items()} for name, bundle in signers.items()
        }}
        wallet.write_json(stage / "publication-policy.json", policy)
        statement = {**identity, "schema": production_release.APPROVAL, "purpose": "software-publication",
                     "issued_at": issued, "valid_until": expires}
        for kind, name in (("manifest", "release-manifest"), ("acceptance", "acceptance-record"),
                           ("main_qualification", "qualified-main-runs")):
            statement[kind + "_sha256"] = sha256((stage / (name + ".json")).read_bytes()).hexdigest()
        wallet.write_json(stage / "publication-approval.json", {"statement": statement, "signatures": {
            name: wallet.sign_message(crypto, bundle, production_release.signing_message(statement))
            for name, bundle in signers.items()
        }})
        return production_release.policy_pin(policy), manifest_path.read_bytes()

    def test_genesis_on_demand_builds_and_resumes_an_independently_signed_draft(self):
        self._exercise_genesis_on_demand(release_first=False)

    def test_published_software_can_found_and_commission_after_its_publication_window(self):
        self._exercise_genesis_on_demand(release_first=True)

    def test_repository_software_requires_detached_native_admission_and_replays_after_commissioning(self):
        self._exercise_genesis_on_demand(release_first=True, repository_profile=True)

    def test_separately_versioned_repository_software_requires_exact_case_and_witnessed_commissioning(self):
        self._exercise_genesis_on_demand(release_first=True, repository_profile=True,
                                        release_identity=RepositoryReleaseIdentity("sovereign-v9.8.7"))

    def test_atomic_repository_enrollment_binds_the_renewable_book_through_commissioning(self):
        self._exercise_genesis_on_demand(release_first=True, repository_profile=True,
                                        release_identity=RepositoryReleaseIdentity("sovereign-v3.3.3"))

    def _repository_fixture(self, software, source, tree, crypto, identity):
        profile = repository_distribution
        software.mkdir()
        for name in profile.expected_products(source, identity=identity):
            (software / name).write_bytes(name.encode("ascii"))
        if identity != LEGACY_IDENTITY:
            with ZipFile(software / identity.wheel, "w") as wheel:
                wheel.writestr(identity.dist_info + "/METADATA",
                               f"Name: cryptogenesis-omega\nVersion: {identity.package_version}\n")
            # This fixture starts after software qualification. Only its synthetic
            # successor artifact stands in for the independently reviewed evidence.
            def check_fixture(directory, candidate, candidate_tree, selected_identity):
                self.assertEqual((candidate, candidate_tree), (source, tree))
                self.assertEqual(selected_identity, identity)
                self.assertEqual((directory / profile.EVIDENCE).read_bytes(), profile.EVIDENCE.encode("ascii"))
                return identity.manifest_identity(source, tree)

            check = self.enterContext(patch.object(profile, "_successor_evidence", side_effect=check_fixture))
        wallet.write_json(software / profile.RUNS, qualification_records(successor=not identity.legacy))
        wallet.write_json(software / profile.MANIFEST, profile.build_manifest(software, source, tree, identity=identity))
        digest = sha256((software / profile.MANIFEST).read_bytes()).hexdigest()
        profile.write_checksums(software, {
            path.name: sha256(path.read_bytes()).hexdigest() for path in software.iterdir()
        })
        (software / profile.PROOF).write_bytes(b"isolated fixture, GitHub attestation transport mocked")
        self.enterContext(patch.object(profile, "verify_attestation"))
        verified = profile.verify_directory(software, source, tree, digest, identity=identity)
        if identity != LEGACY_IDENTITY:
            self.assertEqual(check.call_count, 2)
            check.assert_called_with(software, source, tree, identity)
        published = {**verified, "id": 42, "published_at": "1970-01-01T00:02:00Z",
                     "immutable_release_verified": True}
        acceptance = codec.canonical({**identity.document(source, tree), "schema": production_release.SOFTWARE_ACCEPTANCE,
                                      "evidence": {name: codec.digest("repository-fixture", name)
                                                   for name in production_release.SOFTWARE_REVIEW_EVIDENCE}}) + b"\n"
        signers = {f"repository-{index}": wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for index in range(3)}
        policy = {"schema": production_release.POLICY, "threshold": 3, "signers": {
            name: {family: key.public_key for family, key in bundle.items()} for name, bundle in signers.items()
        }}
        pin = production_release.policy_pin(policy)
        statement = repository_financial_admission.prepare(
            published, acceptance, policy_pin=pin, issued_at=130, valid_until=195, identity=identity,
        )
        signed = {"statement": statement, "signatures": {name: wallet.sign_message(
            crypto, bundle, repository_financial_admission.signing_message(statement)) for name, bundle in signers.items()
        }}
        return pin, published, acceptance, policy, signed

    def _exercise_genesis_on_demand(self, *, release_first, repository_profile=False, release_identity=LEGACY_IDENTITY):
        crypto = OpenSSLCrypto()
        root = Path(self.enterContext(TemporaryDirectory()))
        work = root / "ceremony"
        work.mkdir(mode=0o700)
        staging = root / "staging"
        staging.mkdir(mode=0o700)
        source, tree = self.review["source"], "b" * 40
        now = 142
        remote = {}
        published = None
        publication_pin = None
        repository_release = None
        repository_scope = None
        trusted_repository = {}
        if repository_profile:
            software = root / "published"
            publication_pin, published, acceptance, publication_policy, signed = self._repository_fixture(
                software, source, tree, crypto, release_identity,
            )
            repository_release = published["id"], published["manifest_sha256"]
            if release_identity != LEGACY_IDENTITY:
                repository_scope = repository_financial_admission.release_scope(release_identity, source, tree,
                                                                                *repository_release)
                trusted_repository = {"repository_release": repository_scope, "repository_policy_pin": publication_pin}

            def fetch_repository(approved_source, approved_tree, pin, identifier, destination, *, identity=LEGACY_IDENTITY):
                self.assertEqual((approved_source, approved_tree, identifier, pin), (source, tree, *repository_release))
                self.assertEqual(identity, release_identity)
                copytree(software, destination)
                return published
            self.enterContext(patch.object(repository_distribution, "fetch_published", side_effect=fetch_repository))
        elif release_first:
            software = root / "published"
            publication_pin, manifest = self.signed_ceremony_stage(software, source, tree, software_only=True)
            published = {"source": source, "tree": tree, "tag": production_release.TAG,
                         "manifest_sha256": sha256(manifest).hexdigest(), "published_at": "1970-01-01T00:02:00Z"}

        def fetch_release(approved_source, approved_tree, pin, destination):
            self.assertEqual((approved_source, approved_tree, pin), (source, tree, publication_pin))
            copytree(software, destination)
            return published

        def fetch(pins, destination):
            self.assertFalse(release_first, "opening from published software cannot depend on an Actions artifact")
            copytree(remote[pins["staged_artifact_id"]], destination)
            return pins["staged_artifact_id"] + 30

        def start(*, identity=release_identity):
            return founding_bootstrap.FoundingBootstrap(
                work, source, tree, staging, clock=lambda: now, fetch_stage=fetch, published_verifier=lambda *args: published,
                publication_pin=publication_pin if release_first else None, fetch_release=fetch_release,
                repository_release=repository_release, release_identity=identity,
            )

        bootstrap = start()
        app = founding_web.GenesisApplication(bootstrap)
        initial = app.state({})
        self.assertEqual(initial["milestone"], "uninitialized")
        if release_first:
            self.assertEqual(initial["publication"], published)
        self.assertEqual(list(work.iterdir()), [])
        with self.assertRaisesRegex(ValueError, "independent founding evidence"):
            app.receipt({"step": "founder_activation", "evidence": "{}"})
        opened = app.initiate({})
        self.assertEqual(opened["milestone"], "enrolling")
        if repository_scope is not None:
            marker = wallet.read_json(work / "ceremony.json")
            self.assertEqual(marker["repository_release"], repository_scope)
            self.assertEqual(marker["publication_policy"], publication_pin)
            with self.assertRaisesRegex(ValueError, "different engine or immutable release"):
                start(identity=LEGACY_IDENTITY).state()
        self.assertEqual(founding_web.GenesisApplication(start()).initiate({}), opened)
        self.assertFalse((work / "genesis-package").exists())
        request = (work / "enrollment-request.json").read_bytes()
        self.assertEqual(opened["enrollment_request"].encode("ascii"), request)
        self.assertEqual(codec.loads(request)["ceremony"], opened["ceremony"])

        preexisting = root / "disposable"
        preexisting.mkdir(mode=0o700)
        inputs, _, policy, keys, continuity, _ = self.chartered_founding_fixture(preexisting)
        genesis, _, _, _, _, _, test = inputs
        founder = genesis["founder_authority"]
        registrations = []
        for role, port in self.consents["ports"].items():
            registration = {"schema": multihost.REGISTRATION_SCHEMA, "validator": role, "port": port,
                            "policy": genesis["validators"][role]}
            registrations.append({**registration, "signatures": wallet.sign_message(
                crypto, keys[role], multihost.REGISTRATION_DOMAIN + codec.canonical(registration),
            )})
        intake = work / "intake"
        for filename in founding_bootstrap.INSTRUMENTS.values():
            (intake / filename).write_bytes((preexisting / "founding-package" / filename).read_bytes())
        opening = {
            "schema": founding_bootstrap.ENROLLMENT, "ceremony": opened["ceremony"], "network": "Disposable bootstrap",
            "allocation_accounts": founder["allocation_accounts"],
            "account_policies": {name: account["policy"] for name, account in genesis["accounts"].items()},
            "governors": genesis["governors"], "review_authorities": policy["authorities"], "founder": policy["founder"],
            "reserve_mandates": founder[reserve_mandates.FIELD], "native_fees": genesis["native_fees"],
            "validator_economics": genesis["validator_economics"], "registrations": registrations,
            "peers": self.topology["peers"], "observer_pins": self.topology["observer_pins"],
            "constitution": policy["monetary_terms"]["document"], "charter": founder[pre_genesis_continuity.CHARTER],
            "capability_profile": {"scope": "disposable fixture"}, "test_genesis": test, "native_options": {},
        }
        atomic = release_identity.tag == "sovereign-v3.3.3"
        if atomic:
            from tests.test_atomic_continuity import AtomicOffice
            from cryptogenesis import atomic_continuity as ac
            AtomicOffice.setUpClass()
            g = deepcopy(genesis)
            g["name"] = opening["network"]
            g["founder_authority"].update(schema=founder_continuity.ATOMIC, continuity_book={})
            root_pin = ac.origin(g)
            self.assertEqual(codec.loads(request)["response_schema"], founding_bootstrap.ATOMIC_ENROLLMENT)
            book = AtomicOffice.make_book(root_pin,"t",founder["identity"],1)
            challenge = ac.challenge(root_pin, book["plans"])
            book["holder"] = wallet.sign_message(crypto, self.founder_keys, ac.message(challenge,"holder"))
            book["governors"] = {v: wallet.sign_message(crypto,keys[v],ac.message(challenge,"governors"))
                                 for v in sorted(g["governors"])[:3]}
            opening.update(schema=founding_bootstrap.ATOMIC_ENROLLMENT, continuity_book=book)
            continuity["designation"] = codec.digest("sovereign.initial-continuity-book.v1", book)
        wallet.write_json(intake / "enrollment.json", opening | {"ceremony": "wrong"})
        with self.assertRaisesRegex(ValueError, "different Genesis session"):
            bootstrap.state()
        self.assertFalse((work / "genesis-package").exists())
        bad = deepcopy(opening)
        bad["registrations"][0]["port"] += 100
        wallet.write_json(intake / "enrollment.json", bad, replace=True)
        with self.assertRaisesRegex(ValueError, "registration proof"):
            bootstrap.state()
        self.assertFalse((work / "genesis-package").exists())
        wallet.write_json(intake / "enrollment.json", opening, replace=True)
        draft = start().state()
        self.assertEqual(draft["milestone"], "awaiting_review" if release_first else "awaiting_stage")
        self.assertEqual(draft["draft"]["opening_supply_atoms"], "1000000000000000000")
        package = work / "genesis-package"
        self.assertFalse((package / "sealed").exists())
        self.assertFalse((package / "handoff").exists())
        candidate = wallet.read_json(package / "candidate.json")
        self.assertNotEqual(candidate["chain_id"], draft["draft"]["test_chain_id"])
        review_pin = draft["draft"]["review"]
        chain = genesis_ceremony.inspect(candidate, candidate["chain_id"])
        expected = genesis_ceremony.consent_roles(chain)
        requests = wallet.read_json(package / "opening-requests.json")
        self.assertEqual({(item["statement"]["role"], item["statement"]["id"]) for item in requests}, expected)
        witness_policy, witness_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, crypto)
        witness_pin = history.policy_digest(witness_policy)
        observation = intake / "observation"
        observation.mkdir(mode=0o700)
        for name in ("opening", "current"):
            wallet.write_json(observation / (name + "-witness-policy.json"), witness_policy)
        if release_first:
            pins = {"source": source, "tree": tree, "genesis_review": review_pin, "publication_policy": publication_pin,
                    "opening_witness": witness_pin, "current_witness": witness_pin}
            wallet.write_json(intake / "genesis-pins.json", pins)
        else:
            for stage_id, issued, expires in ((11, 105, 140), (12, 141, 180)):
                remote[stage_id] = root / f"stage-{stage_id}"
                publication_pin, _ = self.signed_ceremony_stage(remote[stage_id], source, tree, issued=issued, expires=expires)
                pins = {"source": source, "tree": tree, "genesis_review": review_pin, "publication_policy": publication_pin,
                        "staged_artifact_id": stage_id, "staged_artifact_sha256": "e" * 64,
                        "opening_witness": witness_pin, "current_witness": witness_pin}
                if stage_id == 11:
                    wallet.write_json(intake / "stage-pins.json", pins | {"genesis_review": history.policy_digest(witness_policy)})
                    with self.assertRaisesRegex(ValueError, "enrolled pins differ"):
                        bootstrap.state()
                wallet.write_json(intake / "stage-pins.json", pins, replace=True)
                self.assertEqual(bootstrap.state()["milestone"],
                                 "authorization_closed" if stage_id == 11 else "awaiting_review")

        budget_file = preexisting / "founding-package" / sov_constitution.BUDGET_FILE
        budget = {name: value for name, value in wallet.read_json(budget_file).items() if name not in ("schema", "chain_id")}
        evidence = {name: codec.digest("disposable-evidence", name) for name in (
            "security", "operators", "hardware", "recovery", "legal", "founder-authority", "reserve-mandates", "founder-continuity",
        )}
        if atomic:
            evidence["participant-procedure"] = codec.digest("disposable-evidence","participant-procedure")
            self.assertEqual(wallet.read_json(package / "genesis-readback.json")["founder_authority"]["designation"], continuity["designation"])
        review_inputs = {"issued_at": 141, "valid_until": 205, "review_evidence": evidence, "security_budget": budget,
                         "continuity": {"disposition": "holder-cleared", **continuity}}
        wallet.write_json(intake / "financial-review-inputs.json", review_inputs)
        self.assertEqual(bootstrap.state()["milestone"], "awaiting_review")
        if release_first:
            self.assertFalse((package / "review-attempts").exists())
            wheel = release_identity.wheel if repository_profile else "validator.whl"
            roles = {name: {"wheel": wheel, "interpreter_sha256": "c" * 64, "configuration_sha256": "d" * 64}
                     for name in chain.genesis["validators"]}
            for filename in financial_gate.FOUNDING_RUNTIME_FILES.values():
                wallet.write_json(intake / filename, {"schema": deployment_runtime.SCHEMA, "roles": roles})
            self.assertEqual(bootstrap.state()["milestone"], "awaiting_review")
        if repository_profile:
            self.assertFalse((package / "review-attempts").exists())
            (intake / "acceptance-record.json").write_bytes(acceptance)
            wallet.write_json(intake / "publication-policy.json", publication_policy)
            native = intake / repository_financial_admission.APPROVAL_FILE
            wallet.write_json(native, {"statement": signed["statement"], "signatures": {}})
            with self.assertRaisesRegex(ValueError, "enrolled native quorum"):
                bootstrap.state()
            self.assertFalse((package / "review-attempts").exists())
            wallet.write_json(native, signed, replace=True)
            self.assertEqual(bootstrap.state()["milestone"], "awaiting_review")
        attempt, = (package / "review-attempts").iterdir()
        request = wallet.read_json(attempt / "financial-review-request.json")
        statement = request["statement"]
        if release_first:
            self.assertLessEqual(financial_gate.FOUNDING_RUNTIME_FILES.keys(), statement["founding_package"].keys())
        if repository_profile:
            self.assertLessEqual(financial_gate.FOUNDING_REPOSITORY_FILES.keys(), statement["founding_package"].keys())
            with self.assertRaisesRegex(ValueError, "cannot predate the repository admission"):
                financial_gate._verify_repository_admission(
                    chain, attempt / "founding-package", source, signed["statement"]["issued_at"] - 1, now, (),
                    statement["founding_package"], **trusted_repository,
                )
        self.assertEqual(financial_gate.message(statement), b64decode(request["transcript_base64"]))
        founding_pin = codec.digest("financial-activation", statement)
        wallet.write_json(intake / "founding-review-pin.json", founding_pin)
        founding_roles = {("founder", founder["identity"]), ("owner", "founder")}
        fragments = [genesis_ceremony.approve(candidate, chain.chain_id, role, name, keys[name])
                     for role, name in sorted(expected - founding_roles)]
        wallet.write_json(intake / "opening-consents.json", fragments)
        wallet.write_json(intake / "founding-review.json", {"statement": statement, "approvals": {}})
        with self.assertRaisesRegex(ValueError, "quorum"):
            bootstrap.state()
        self.assertFalse((attempt / "founding-review.json").exists())
        self.assertFalse((package / "decisions" / "binding.json").exists())
        quorum = {name: wallet.sign_message(crypto, self.authority_keys[name], financial_gate.message(statement))
                  for name in list(self.authority_keys)[:3]}
        wallet.write_json(intake / "founding-review.json", {"statement": statement, "approvals": quorum}, replace=True)

        if repository_scope is not None:
            alternate, alternate_keys = history_renewal._fixture_policy(
                chain.chain_id, 1, ("ed25519", "ml-dsa-65"), crypto,
            )
            alternate_pin = history.policy_digest(alternate)
            for mode in ("opening", "current"):
                with self.subTest(witness=mode):
                    policy_file = observation / (mode + "-witness-policy.json")
                    wallet.write_json(policy_file, alternate, replace=True)
                    wallet.write_json(intake / "genesis-pins.json", {**pins, mode + "_witness": alternate_pin}, replace=True)
                    with self.assertRaisesRegex(ValueError, "both post-quantum witness families"):
                        start().state()
                    self.assertFalse((package / "decisions" / "binding.json").exists())
                    wallet.write_json(policy_file, witness_policy, replace=True)
                    wallet.write_json(intake / "genesis-pins.json", pins, replace=True)

        active = start()
        self.assertEqual(active.state()["step"], "founder_consent")
        constitutional = genesis_ceremony.approve(candidate, chain.chain_id, "founder", founder["identity"], self.founder_keys)
        personal = genesis_ceremony.approve(candidate, chain.chain_id, "owner", "founder", keys["founder"])
        with self.assertRaisesRegex(ValueError, "credential for the requested"):
            active.submit("founder_consent", personal)
        with self.assertRaisesRegex(ValueError, "separate authorization" if release_first else "all protected"):
            active.session.publication_intent(now)
        device_responses = intake / "protected-decisions"
        device_responses.mkdir(mode=0o700)
        founder_request, = (package / "handoff" / "decisions").glob("founder_consent-*.json")
        wallet.write_json(device_responses / founder_request.name, constitutional)
        self.assertEqual(active.state()["step"], "personal_consent")
        pin_file = "genesis-pins" if release_first else "stage-pins"
        for filename in ("enrollment", "financial-review-inputs", "opening-consents", pin_file, "founding-review",
                         "founding-review-pin"):
            (intake / (filename + ".json")).unlink()
        active = start()
        self.assertEqual(active.state()["step"], "personal_consent")
        self.assertEqual(active.submit("founder_consent", constitutional)["step"], "personal_consent")
        self.assertEqual(active.submit("personal_consent", personal)["step"], "sealed_review")
        state = active.submit("sealed_review", {"review": review_pin})
        if repository_scope is not None:
            request_path = root / "protected-signing-request.json"
            request_path.write_text(state["request"], encoding="ascii")
            protected_inputs = (
                wallet.read_json(package / "sealed" / "genesis.json"), wallet.read_json(package / "sealed" / "consents.json"),
                wallet.read_json(package / "proposal.json"), wallet.read_json(package / "genesis-review.json"),
                review_pin, package / "topology.json", test,
            )
            with patch.object(founding_control, "time", return_value=now):
                verified = founding_control.verify_signing_request(
                    *protected_inputs, admission=attempt, decision=state["step"], request=request_path,
                    **trusted_repository,
                )
                self.assertEqual(verified["genesis_readback"]["repository_release"], repository_scope)
                with self.assertRaisesRegex(ValueError, "differs from the exact immutable release"):
                    founding_control.verify_signing_request(
                        *protected_inputs, admission=attempt, decision=state["step"], request=request_path,
                        repository_release=repository_scope, repository_policy_pin=codec.digest("fixture", "other policy"),
                    )
        for step in founding_session.DECISIONS:
            self.assertEqual(state["step"], step)
            request = codec.loads(state["request"])
            signatures = wallet.sign_message(crypto, self.founder_keys, b64decode(request["transcript_base64"]))
            state = active.submit(step, {"decision": step, "review_id": founding_pin, "signatures": signatures})
        handoff = package / "handoff" / "publication-request.json"
        if release_first:
            self.assertEqual(state["milestone"], "awaiting_commissioning")
            self.assertFalse(handoff.exists())
            self.assertEqual(state["publication"], published)
            runtime = attempt / "founding-package" / deployment_runtime.OPENING_APPROVALS
            retained = runtime.read_bytes()
            runtime.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "founding package differs"):
                start().state()
            runtime.write_bytes(retained)
        else:
            self.assertEqual(state["milestone"], "awaiting_publication")
            original = handoff.read_bytes()
            self.assertEqual(active.session.publication_intent(now), codec.loads(original))
            self.assertFalse((attempt / "activation-approval.json").exists())
            self._check_legacy_release_dispatch(root, work, source, tree, publication_pin, fetch, handoff, original)
            now = 180
            self.assertEqual(start().state()["milestone"], "authorization_closed")
            self.assertEqual(handoff.read_bytes(), original)
            self.assertFalse((attempt / "activation-approval.json").exists())
            published = {"tag": production_release.TAG, "published_at": "1970-01-01T00:02:30Z"}
        resumed = start().state()
        self.assertEqual(resumed["milestone"], "awaiting_commissioning")
        self.assertTrue((attempt / "activation-approval.json").is_file())
        self.assertTrue((package / "handoff" / "commissioning-request.json").is_file())
        if repository_profile:
            manifest_file = software / repository_distribution.MANIFEST
            commitment = sha256(manifest_file.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "unexpected fields"):
                financial_continuity.verify_deployment_manifest(
                    manifest_file, source, commitment,
                )
            deployment = financial_continuity.verify_deployment_manifest(
                manifest_file, source, commitment, repository_admitted=True, repository_release=repository_scope,
            )
            self.assertEqual(deployment["files"][release_identity.wheel]["product"], "validator")
            distribution = founding_publication.verify(
                chain, source, software, attempt, now=now, publication_policy_pin=publication_pin,
                repository_release_id=repository_release[0], repository_release=repository_scope,
            )
            self.assertEqual(distribution["tag"], release_identity.tag)
        validator = wallet.read_json(package / "handoff" / "validator-initialization.json")
        self.assertEqual(set(validator["opening_runtimes"]), set(chain.genesis["validators"]))
        if repository_profile:
            self.assertEqual(validator["valid_until"], signed["statement"]["valid_until"])
            self.assertEqual(resumed["founding_valid_until"], signed["statement"]["valid_until"])
        approval_input = validator["inputs"]["activation_approval"]
        self.assertEqual(package / approval_input["path"], attempt / "activation-approval.json")
        self.assertEqual(approval_input["sha256"], sha256((package / approval_input["path"]).read_bytes()).hexdigest())
        if not release_first:
            self.assertEqual(handoff.read_bytes(), original)

        native = SealingFixture(StandardNativeLedger(candidate["genesis"], crypto), tuple(chain.genesis["validators"]), keys)
        body = native.ledger.transaction("transfer", "founder", {"to": "fees", "amount": 1, "fee": 1})
        native.include(ledger.envelope(body, wallet.sign_message(crypto, keys["founder"], ledger.tx_message(body))))
        first = native.seals[0]
        block = first["native_block"]
        wallet.write_json(observation / "seals" / "00000001.json", first)
        history_file = root / "disposable-first-block.jsonl"
        archive.write_archive(history_file, candidate["genesis"], [block])
        checkpoint = history.create_statement(history_file, witness_policy, witness_pin,
                                              expected_tip=ledger.block_id(block["body"]),
                                              issued_at=182, valid_until=230, backend=crypto)
        witnessed = history.assemble([history._sign(name, witness_keys[name], checkpoint, witness_policy, crypto)
                                      for name in list(witness_keys)[:witness_policy["witness_threshold"]]])
        wallet.write_json(observation / "opening-checkpoint.json", witnessed)
        now = 237
        self.assertEqual(start().state()["milestone"], "awaiting_commissioning")
        signing = wallet.read_json(package / "handoff" / "commissioning-signing-request.json")
        statement = signing["statement"]
        self.assertEqual(statement["first_block"], ledger.block_id(block["body"]))
        self.assertEqual(statement["observed_at"], 182)
        signatures = {name: wallet.sign_message(crypto, self.authority_keys[name], financial_continuity.message(statement))
                      for name in list(self.authority_keys)[:3]}
        responses = observation / "commissioning-signatures"
        responses.mkdir(mode=0o700)
        receipt_path = observation / "commissioning-receipt.json"
        first_authority, second_authority, third_authority = signatures
        wallet.write_json(responses / (first_authority + ".json"),
                          {"authority": second_authority, "signatures": signatures[second_authority]})
        with self.assertRaisesRegex(ValueError, "differs from its enrolled signer"):
            start().state()
        self.assertFalse(receipt_path.exists())
        for name in (first_authority, second_authority):
            wallet.write_json(responses / (name + ".json"), {"authority": name, "signatures": signatures[name]}, replace=True)
        self.assertEqual(start().state()["milestone"], "awaiting_commissioning")
        self.assertFalse(receipt_path.exists())
        wallet.write_json(responses / (third_authority + ".json"),
                          {"authority": third_authority, "signatures": signatures[third_authority]})
        self.assertEqual(start().state()["milestone"], "awaiting_commissioning")
        self.assertEqual(receipt_path.read_bytes(), codec.canonical({"statement": statement, "signatures": signatures}) + b"\n")
        current = history.create_statement(history_file, witness_policy, witness_pin,
                                           expected_tip=statement["first_block"],
                                           issued_at=236, valid_until=284, backend=crypto)
        wallet.write_json(observation / "current-checkpoint.json", history.assemble([
            history._sign(name, witness_keys[name], current, witness_policy, crypto)
            for name in list(witness_keys)[:witness_policy["witness_threshold"]]
        ]))
        commissioned = start().state()
        self.assertEqual(commissioned["milestone"], "commissioned")
        self.assertEqual(commissioned["observation"]["first_block"], statement["first_block"])
        if repository_profile:
            wrong_scope = repository_financial_admission.release_scope(
                LEGACY_IDENTITY if not release_identity.legacy else RepositoryReleaseIdentity("sovereign-v9.8.7"),
                source, tree, *repository_release,
            )
            observation_scope = {"at_unix": now, "opening_witness_pin": witness_pin, "witness_pin": witness_pin}
            wrong = financial_continuity.witnessed_inputs(
                chain, attempt, observation, **observation_scope,
                repository_release=wrong_scope, repository_policy_pin=publication_pin,
            )
            with self.assertRaisesRegex(ValueError, "independently retained immutable release"):
                financial_continuity.observe(chain, **wrong)
            if repository_scope is not None:
                unpinned = financial_continuity.witnessed_inputs(
                    chain, attempt, observation, **observation_scope, repository_release=repository_scope,
                )
                with self.assertRaisesRegex(ValueError, "independently retained native policy commitment"):
                    financial_continuity.observe(chain, **unpinned)
                enrolled = financial_continuity.witnessed_inputs(chain, attempt, observation, **observation_scope,
                                                                  **trusted_repository)

                def checkpoint_using_alternate(issued, expires):
                    claims = history.create_statement(history_file, alternate, alternate_pin,
                                                      expected_tip=statement["first_block"], issued_at=issued,
                                                      valid_until=expires, backend=crypto)
                    return history.assemble([history._sign(name, alternate_keys[name], claims, alternate, crypto)
                                             for name in list(alternate_keys)[:alternate["witness_threshold"]]])

                opening = checkpoint_using_alternate(statement["observed_at"], 230)
                alternate_opening = alternate, alternate_pin, opening
                history.authenticate(alternate, alternate_pin, opening, at_unix=statement["observed_at"], backend=crypto)
                with self.assertRaisesRegex(ValueError, "both post-quantum witness families"):
                    financial_continuity.observe(chain, **(enrolled | {"first_witness": alternate_opening}))
                with self.assertRaisesRegex(ValueError, "both post-quantum witness families"):
                    financial_continuity.observe(chain, **(enrolled | {
                        "witness_policy": alternate, "witness_pin": alternate_pin,
                        "checkpoint_bundle": checkpoint_using_alternate(236, 284),
                    }))
                scope = {field: enrolled[field] for field in ("release_sha", "topology_sha256", "founding_package")}
                scope.update(trusted_repository, at_unix=statement["observed_at"])
                inputs = StandardNativeLedger(candidate["genesis"], crypto), first, enrolled["policy"], enrolled["approval"]
                with self.assertRaisesRegex(ValueError, "independent dual-family opening witness"):
                    financial_continuity.prepare(*inputs, **scope)
                with self.assertRaisesRegex(ValueError, "both post-quantum witness families"):
                    financial_continuity.prepare(*inputs, first_witness=alternate_opening, **scope)
                self.assertEqual(financial_continuity.prepare(*inputs, first_witness=enrolled["first_witness"], **scope),
                                 statement)
        public_review = wallet.read_json(package / "handoff" / "public-opening-review.json")
        self.assertEqual(public_review["first_block"], statement["first_block"])
        self.assertEqual(public_review["release"], published)
        self.assertEqual(public_review["founding_approval"], statement["approval_id"])
        if release_first:
            self.assertFalse(handoff.exists())
            handoff_directory = package / "handoff"
            profile_file = handoff_directory / "sov-browser-profile.json"
            self.assertFalse(profile_file.exists())
            request = codec.loads(commissioned["browser_access"]["request"])
            self.assertEqual(request["statement"]["first_block"], public_review["first_block"])
            self.assertEqual(request["statement"]["manifest_sha256"], published["manifest_sha256"])
            message = browser_access.opening_message(request["statement"])
            self.assertEqual(b64decode(request["transcript_base64"]), message)
            application = founding_web.GenesisApplication(start())
            application.state({})

            def opening_receipt(signer):
                receipt = {"statement": request["statement"], "signatures": wallet.sign_message(crypto, signer, message)}
                return {"step": "browser_public_opening", "evidence": codec.canonical(receipt).decode("ascii")}

            with self.assertRaises(ValueError):
                application.receipt(opening_receipt(keys["founder"]))
            self.assertFalse(profile_file.exists())
            receipt = opening_receipt(self.founder_keys)
            admitted = application.receipt(receipt)["browser_access"]
            self.assertEqual(application.receipt(receipt)["browser_access"]["pin"], admitted["pin"])
            self.assertEqual(start().state()["browser_access"], admitted)
            profile = wallet.read_json(profile_file)
            self.assertEqual(codec.loads(admitted["profile"]), profile)
            with self.assertRaisesRegex(ValueError, "enrolled pin"):
                browser_access.Access(profile, "0" * 96 + ":" + "0" * 96, at_unix=now)
            admitted_network = browser_access.Access(profile, admitted["pin"], at_unix=now)
            self._check_browser_enrollment_and_settlement(root, admitted_network, native, witness_keys, profile,
                                                          keys["founder"], now)
        else:
            self.assertEqual(handoff.read_bytes(), original)

    def _check_browser_enrollment_and_settlement(self, root, admitted, native, witnesses, profile, personal, now):
        crypto = native.ledger.crypto
        keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in ("sponsor", "owner", "issuer")}
        policies = {name: ledger.make_policy(value.values()) for name, value in keys.items()}
        chain = native.ledger
        fund = chain.transaction("sponsor_account", "founder",
                                 {"account": "sponsor", "amount": 100, "fee": 1, "policy": policies["sponsor"]})
        native.include(ledger.envelope(fund, wallet.sign_message(crypto, personal, ledger.tx_message(fund)),
                                      wallet.sign_message(crypto, keys["sponsor"], ledger.proof_message(fund))))
        chain = native.ledger
        pool = submission.TransactionPool(root / "browser-pool", chain.chain_id)
        scope = {"schema": wallet_enrollment.SOV_POLICY, "chain_id": chain.chain_id, "browser_profile": admitted.pin,
                 "sponsor": "sponsor", "issuer": policies["issuer"], "amount": 15, "fee_limit": 1, "budget": 16,
                 "valid_until": 20}
        card = wallet_sdk.receive_card(chain.chain_id, "owner", policies["owner"])

        def sign_sponsor(current, request, approval):
            return [wallet_sdk._fragment(current, request, approval, key, "authorize")
                    for key in keys["sponsor"].values()]

        pin = wallet_enrollment.policy_pin(scope)
        broker = wallet_enrollment.SponsoredEnrollment(root / "browser-sponsor", scope, pin, pool,
                                                       sign_sponsor, admitted=admitted)
        statement = {"schema": wallet_enrollment.GRANT, "policy": pin, "card": card["fingerprint"], "valid_until": 20}
        grant = {"statement": statement, "signatures": wallet.sign_message(
            crypto, keys["issuer"], wallet_enrollment.grant_message(statement),
        )}
        planned = broker.prepare(chain, card, grant)
        request, review = planned["request"], planned["review"]
        proofs = [wallet_sdk._fragment(chain, request, review["request_id"], key, "proof")
                  for key in keys["owner"].values()]
        queued = broker.enroll(chain, card, grant, request, proofs)
        _, proposal = pool._plans(chain, [seal["native_block"] for seal in native.seals], reserve=False, count=1)[0]
        native.include(proposal["transactions"][0])
        chain = native.ledger
        pool._plans(chain, [seal["native_block"] for seal in native.seals], reserve=False, count=1)
        certified = broker.resume(chain, card, grant)
        self.assertEqual((certified["id"], certified["state"]), (queued["id"], "certified"))
        self.assertEqual(chain.state["accounts"]["owner"]["balance"], 15)
        payment = chain.transaction("transfer", "owner", {"to": "sponsor", "amount": 5, "fee": 1})
        signed = ledger.envelope(payment, wallet.sign_message(crypto, keys["owner"], ledger.tx_message(payment)))
        native.include(signed)
        self.assertEqual(native.ledger.state["accounts"]["owner"]["balance"], 9)
        self.assertEqual(sum(account["balance"] for account in native.ledger.state["accounts"].values()), 10**18)
        # An additional certifiable block makes the inclusion path prove a real parent link.
        next_payment = native.ledger.transaction("transfer", "sponsor", {"to": "owner", "amount": 1, "fee": 1})
        native.include(ledger.envelope(next_payment, wallet.sign_message(crypto, keys["sponsor"],
                                                                        ledger.tx_message(next_payment))))
        chain = native.ledger
        blocks = [seal["native_block"] for seal in native.seals]
        replay = root / "disposable-browser-replay.jsonl"
        archive.write_archive(replay, chain.genesis, blocks)
        witness = profile["network"]["witness_policy"]
        witness_pin = profile["network"]["witness_pin"]
        checkpoint = history.create_statement(
            replay, witness, witness_pin, expected_tip=chain.tip, issued_at=now, valid_until=now + 20, backend=crypto,
        )
        bundle = history.assemble([history._sign(name, key, checkpoint, witness, crypto)
                                   for name, key in list(witnesses.items())[:witness["witness_threshold"]]])
        accounts = submission.browser_checkpoint(chain, bundle, ["owner"], admitted=admitted, at_unix=now)
        self.assertEqual(accounts["checkpoint"]["statement"]["state_root"], chain.state_commitment())
        with self.assertRaisesRegex(ValueError, "unsupported browser TEST checkpoint"):
            submission.browser_checkpoint(chain, bundle, ["owner"], at_unix=now)
        with self.assertRaisesRegex(ValueError, "expired"):
            submission.browser_checkpoint(chain, bundle, ["owner"], admitted=admitted, at_unix=now + 20)
        body_at = lambda index: blocks[index - 1]["body"]
        identity = submission.transaction_id(signed)
        packet = submission.browser_settlement(chain, bundle, body_at, identity, chain.height - 1,
                                               admitted=admitted, at_unix=now)
        self.assertEqual([item["height"] for item in packet["blocks"]], [chain.height, chain.height - 1])
        with self.assertRaisesRegex(ValueError, "not included"):
            submission.browser_settlement(chain, bundle, body_at, "0" * 64, chain.height - 1,
                                           admitted=admitted, at_unix=now)

    def _check_legacy_release_dispatch(self, root, work, source, tree, publication_pin, fetch, handoff, original):
        ops = genesis_release_ops
        approved_env = {"id": 19, "name": ops.ENVIRONMENT}
        actors = {"actor": {"id": 13}, "triggering_actor": {"id": 13}}
        responses = {
            "environments/" + ops.ENVIRONMENT: approved_env | {"protection_rules": [
                {"type": "required_reviewers", "prevent_self_review": True,
                 "reviewers": [{"type": "User", "reviewer": {"id": 18}}]}
            ]},
            f"environments/{ops.ENVIRONMENT}/variables/SOVEREIGN_PUBLICATION_POLICY_PIN": {"value": publication_pin},
            f"environments/{ops.ENVIRONMENT}/variables/SOVEREIGN_PUBLIC_STAGING_ORIGIN": {"value": "https://delivery.example/"},
            "git/ref/heads/" + ops.REF: {"object": {"type": "commit", "sha": source}},
            "git/commits/" + source: {"tree": {"sha": tree}},
            f"compare/{source}...main": {"merge_base_commit": {"sha": source}},
            "releases/tags/" + production_release.TAG: None,
            "actions/runs/42": actors | {"id": 42},
            "actions/runs/42/approvals": [{"state": "approved", "user": {"id": 18}, "environments": [approved_env]}],
        }
        submitted = []

        def api(path, *, optional=False):
            return {"workflow_runs": []} if path.startswith("actions/workflows/") else responses[path]

        def dispatch(workflow, inputs):
            submitted.append((workflow, inputs))
            responses["actions/runs/52"] = actors | {
                "id": 52, "event": "workflow_dispatch", "head_branch": ops.REF, "head_sha": source,
                "display_title": ops._title(workflow, inputs), "path": ".github/workflows/" + workflow,
                "repository": {"full_name": production_release.delivery.REPO},
                "head_repository": {"full_name": production_release.delivery.REPO},
                "status": "in_progress", "conclusion": None,
            }
            return 52

        def receive(artifact_id, digest, approved_source, destination):
            self.assertEqual((artifact_id, digest, approved_source), (12, "e" * 64, source))
            return fetch({"staged_artifact_id": artifact_id}, destination)

        public = root / "https"
        public.mkdir()
        release_operation = ops.ReleaseOperation(work, source, tree, public, api=api, dispatch=dispatch,
                                                 receive=receive, clock=lambda: 142)
        wallet.write_json(handoff, codec.loads(original) | {"inputs": {"approved_source": "f" * 40}}, replace=True)
        with self.assertRaisesRegex(ValueError, "differs from the verified founding decisions"):
            release_operation.advance()
        self.assertFalse(submitted)
        wallet.write_json(handoff, codec.loads(original), replace=True)
        self.assertEqual(release_operation.advance(), "publication_pending")
        self.assertEqual(release_operation.advance(), "publication_pending")
        self.assertEqual(submitted, [(ops.PUBLISH, codec.loads(original)["inputs"] | {"ceremony_valid_until": "180"})])
        responses["actions/runs/52"].update(status="completed", conclusion="success")
        responses["actions/runs/52/approvals"] = responses["actions/runs/42/approvals"]
        responses["releases/tags/" + production_release.TAG] = {"draft": False}
        self.assertEqual(release_operation.advance(), "awaiting_immutable_release_verification")
        self.assertEqual(wallet.read_json(work / "release-operation" / "publication-52-approval.json")["reviewers"], [18])

    def test_genesis_on_demand_prepares_and_archives_the_exact_publication_request(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        source, tree = self.review["source"], "b" * 40
        stage = root / "disposable"
        pin, raw_manifest = self.signed_ceremony_stage(stage, source, tree)
        staging = root / "staging"
        staging.mkdir(mode=0o700)
        bootstrap = founding_bootstrap.FoundingBootstrap(root, source, tree, staging, clock=lambda: 110)
        bootstrap.begin()
        intake = root / "intake"
        delivery = intake / "software"
        copytree(stage, delivery, ignore=lambda *_: {"release-manifest.json", "publication-approval.json"})
        manifest = codec.loads(raw_manifest)
        wallet.write_json(intake / "release-inputs.json", {
            "products": {name: asset["product"] for name, asset in manifest["files"].items()},
            "policy_pin": pin, "origin": "https://staging.example", "issued_at": 105, "valid_until": 140,
        })
        signatures = wallet.read_json(stage / "publication-approval.json")["signatures"]
        with patch.object(production_release, "time", return_value=110):
            bootstrap._prepare_software()
            self.assertEqual((delivery / "release-manifest.json").read_bytes(), raw_manifest)
            outbox = root / "software-handoff"
            path, = outbox.glob("*-request.json")
            identity = path.name.removesuffix("-request.json")
            fragments = [{"authority": name, "signatures": signature} for name, signature in signatures.items()]
            response = intake / "publication-signatures.json"
            wallet.write_json(response, {"request": identity, "fragments": fragments[:-1]})
            with self.assertRaisesRegex(ValueError, "publication needs its enrolled release quorum"):
                bootstrap._prepare_software()
            self.assertFalse((outbox / identity).exists())
            wallet.write_json(response, {"request": identity, "fragments": fragments}, replace=True)
            bootstrap._prepare_software()
            request = wallet.read_json(outbox / identity / "stage-request.json")
            archive_path, = (outbox / identity).glob("*.zip")
            self.assertEqual(request["inputs"]["archive_url"], "https://staging.example/" + archive_path.name)
            self.assertEqual(request["inputs"]["archive_sha256"], production_release.delivery.checksum(archive_path))
            verify = root / "verified"
            production_release.unpack_delivery(archive_path, verify)
            self.assertEqual(production_release.verify(verify, source, tree, pin), (105, 140))
            bootstrap._prepare_software()
            self.assertEqual(request, wallet.read_json(outbox / identity / "stage-request.json"))

    def test_protected_browser_ceremony_resumes_and_requires_actual_witness_evidence(self):
        crypto = OpenSSLCrypto()
        root = Path(self.enterContext(TemporaryDirectory()))
        admission = root / "admission"
        admission.mkdir(mode=0o700)
        stage = root / "stage"
        source, tree = self.review["source"], "b" * 40
        publication_pin, manifest = self.signed_ceremony_stage(stage, source, tree)
        inputs, candidate, policy, keys, _, record = self.chartered_founding_fixture(admission, release_manifest=manifest)
        genesis, consents, proposal, review, review_pin, topology, test = inputs
        chain = StandardNativeLedger(genesis, crypto)
        packet = record("holder-cleared")
        approval_id = codec.digest("financial-activation", packet["statement"])
        witness_policy, witness_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, crypto)
        witness_pin = history.policy_digest(witness_policy)
        observation = root / "observation"
        observation.mkdir(mode=0o700)
        for phase in ("opening", "current"):
            wallet.write_json(observation / (phase + "-witness-policy.json"), witness_policy)
        pins = {"source": source, "tree": tree, "genesis_review": review_pin, "founding_review": approval_id,
                "publication_policy": publication_pin, "opening_witness": witness_pin, "current_witness": witness_pin,
                "staged_artifact_id": 11, "staged_artifact_sha256": "e" * 64}
        founding_roles = {"founder_consent": ("founder", policy["founder"]["identity"]),
                          "personal_consent": ("owner", "founder")}
        by_role = {(fragment["statement"]["role"], fragment["statement"]["id"]): fragment for fragment in consents["approvals"]}
        pending = {step: by_role.pop(role) for step, role in founding_roles.items()}
        nonceremonial = list(by_role.values())
        for name, value in (("candidate", candidate), ("proposal", proposal), ("genesis-review", review),
                            ("test-genesis", test), ("opening-consents", nonceremonial)):
            wallet.write_json(root / (name + ".json"), value)
        (root / "topology.json").write_bytes(topology.read_bytes())
        published = {"tag": production_release.TAG, "published_at": "1970-01-01T00:01:52Z"}
        now = 110
        official = None

        def open_session():
            return founding_session.FoundingSession(root, pins, stage, 41, clock=lambda: now,
                                                   published_verifier=lambda *args: official)

        session = open_session()
        approval_path = admission / "activation-approval.json"
        self.assertEqual(session.state()["milestone"], "ready")
        self.assertEqual(session.state()["step"], "founder_consent")
        with self.assertRaisesRegex(ValueError, "credential for the requested"):
            session.submit("founder_consent", pending["personal_consent"])
        with self.assertRaisesRegex(ValueError, "current protected step"):
            session.submit("sealed_review", {"review": review_pin})

        with founding_web.GenesisServer(session) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                http = HTTPConnection("127.0.0.1", server.server_port, timeout=20)

                def sent(method, route, packet=None, *, authorized=True, origin=None):
                    headers = {"Origin": origin or server.origin}
                    if authorized:
                        headers["Authorization"] = "Bearer " + server.token
                    if packet is not None:
                        headers["Content-Type"] = "application/json"
                    http.request(method, route, None if packet is None else codec.canonical(packet), headers)
                    response = http.getresponse()
                    return response.status, response.read()

                self.assertIn(b"GENESIS", sent("GET", "/", authorized=False)[1])
                self.assertEqual(sent("POST", "/api/state", {}, authorized=False)[0], 403)
                self.assertEqual(sent("POST", "/api/state", {}, origin="https://elsewhere.invalid")[0], 403)
                status, payload = sent("POST", "/api/receipt", {"step": "founder_consent",
                    "evidence": codec.canonical(pending["founder_consent"]).decode()})
                self.assertEqual(status, 200, payload)
                self.assertEqual(json.loads(payload)["step"], "personal_consent")
                self.assertEqual(json.loads(payload)["charter"], "Charte de continuité <test>")
                http.close()
            finally:
                server.shutdown()
                thread.join()

        session = open_session()
        self.assertEqual(session.submit("founder_consent", pending["founder_consent"])["step"], "personal_consent")
        self.assertEqual(session.submit("personal_consent", pending["personal_consent"])["step"], "sealed_review")
        self.assertTrue((root / "sealed" / "genesis.json").is_file())
        decision_state = session.submit("sealed_review", {"review": review_pin})
        decisions = {}
        for step in founding_session.DECISIONS:
            self.assertEqual(decision_state["step"], step)
            request = codec.loads(decision_state["request"])
            signed = wallet.sign_message(crypto, self.founder_keys, b64decode(request["transcript_base64"], validate=True))
            if decisions:
                with self.assertRaisesRegex(ValueError, "signature|threshold"):
                    session.submit(step, {"decision": step, "review_id": approval_id,
                                          "signatures": next(iter(decisions.values()))})
            decisions[step] = signed
            decision_state = session.submit(step, {"decision": step, "review_id": approval_id, "signatures": signed})
        self.assertEqual(decision_state["milestone"], "awaiting_publication")
        self.assertFalse(approval_path.exists())
        self.assertEqual(session.refresh_publication()["milestone"], "awaiting_publication")
        now = 141
        with self.assertRaisesRegex(ValueError, "publication window is closed"):
            open_session().state()
        self.assertFalse(approval_path.exists())
        official = published
        now = 112
        self.assertEqual(session.refresh_publication()["milestone"], "awaiting_commissioning")
        approval = wallet.read_json(approval_path)
        self.assertEqual(approval, packet | decisions)
        now = 141
        self.assertEqual(open_session().state()["milestone"], "awaiting_commissioning")

        native = SealingFixture(chain, tuple(genesis["validators"]), keys)
        for height in (1, 2):
            transfer = native.ledger.transaction("transfer", "founder", {"to": "fees", "amount": 1, "fee": 1})
            native.include(ledger.envelope(transfer, wallet.sign_message(crypto, keys["founder"], ledger.tx_message(transfer))))
            wallet.write_json(observation / "seals" / f"{height:08d}.json", native.seals[-1])
        scope = {"release_sha": source, "topology_sha256": review["topology_sha256"],
                 "founding_package": admission / "founding-package", "at_unix": 120}
        receipt = financial_continuity.prepare(chain, native.seals[0], policy, approval, **scope)
        message = financial_continuity.message(receipt)
        commissioning = {"statement": receipt, "signatures": {name: wallet.sign_message(crypto, self.authority_keys[name], message)
                                                              for name in tuple(self.authority_keys)[:3]}}
        for phase, height, issued in (("opening", 1, 118), ("current", 2, 195)):
            history_path = root / (phase + "-archive.jsonl")
            blocks = [seal["native_block"] for seal in native.seals[:height]]
            archive.write_archive(history_path, genesis, blocks)
            checkpoint = history.create_statement(history_path, witness_policy, witness_pin,
                                                  expected_tip=ledger.block_id(blocks[-1]["body"]),
                                                  issued_at=issued, valid_until=issued + 55, backend=crypto)
            witnesses = history.assemble([history._sign(name, witness_keys[name], checkpoint, witness_policy, crypto)
                                          for name in tuple(witness_keys)[:witness_policy["witness_threshold"]]])
            wallet.write_json(observation / (phase + "-checkpoint.json"), witnesses)
        now = 200
        receipt_path = observation / "commissioning-receipt.json"
        wallet.write_json(receipt_path, commissioning | {"signatures": {}})
        with self.assertRaisesRegex(ValueError, "enrolled authority quorum"):
            open_session().refresh_publication()
        wallet.write_json(receipt_path, commissioning, replace=True)
        wallet.write_json(approval_path, approval | {"founder_activation": {}}, replace=True)
        with self.assertRaisesRegex(ValueError, "retained ceremony decisions"):
            open_session().refresh_publication()
        wallet.write_json(approval_path, approval, replace=True)
        complete = founding_web.GenesisApplication(open_session()).state({})
        self.assertEqual(complete["milestone"], "commissioned")
        self.assertEqual(complete["observation"]["first_block"], receipt["first_block"])
        self.assertEqual(complete["observation"]["checkpoint_height"], 2)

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

            assets = root / "assets"
            assets.mkdir()
            wallet_download = assets / "sovereign-wallet.html"
            wallet_download.write_bytes(b"qualified disposable wallet")
            (assets / "validator-linux-amd64").write_bytes(b"qualified disposable validator")
            genesis_path = root / "canonical-genesis.json"
            wallet.write_json(genesis_path, self.genesis)
            publication_args = [
                "--genesis", str(genesis_path), "--chain-id", review["chain_id"], "--source", review["source"],
                "--assets", str(assets),
            ]
            with redirect_stdout(StringIO()) as manifest_output:
                founding_publication.main(["prepare", *publication_args])
            manifest_path = documents / financial_gate.FOUNDING_FILES["release_manifest"]
            manifest_path.write_text(manifest_output.getvalue(), encoding="utf-8")
            manifest = wallet.read_json(manifest_path)
            self.assertEqual(manifest["tag"], "v1.0.0")
            self.assertEqual(manifest["assets"][wallet_download.name]["sha256"],
                             sha256(wallet_download.read_bytes()).hexdigest())
            with self.assertRaisesRegex(ValueError, "financially distinct SOV"):
                founding_publication.manifest(StandardNativeLedger(test_genesis, crypto), review["source"], assets)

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

            args = ["--admission", str(root), "--topology", str(self.topology_path), "--expected-review", context[4]]
            for name, payload in (("genesis", self.genesis), ("consents", self.consents), ("proposal", self.proposal),
                                  ("review", review), ("test-genesis", test_genesis)):
                path = root / f"{name}.json"
                wallet.write_json(path, payload)
                args.extend((f"--{name}", str(path)))
            for decision, filename in founding_control.DECISION_FILES.items():
                stdout = StringIO()
                with patch.object(founding_control, "time", return_value=110), redirect_stdout(stdout):
                    founding_control.main(
                        [*args, "--verify-signing-request", str(output / filename), "--decision", decision],
                    )
                verified = json.loads(stdout.getvalue())
                self.assertEqual(verified["request"], wallet.read_json(output / filename))
                self.assertEqual(verified["constitution"], constitution.read_text(encoding="utf-8"))
                self.assertEqual(verified["verified_at"], 110)
                self.assertEqual(verified["genesis_readback"]["chain_id"], review["chain_id"])

            adoption = output / founding_control.DECISION_FILES["constitution_adoption"]
            activation_request = output / founding_control.DECISION_FILES["founder_activation"]

            def signing_preflight(path, now=110):
                with patch.object(founding_control, "time", return_value=now):
                    return founding_control.verify_signing_request(
                        *context, admission=root, decision="constitution_adoption", request=path,
                    )

            with self.assertRaisesRegex(ValueError, "differs from the authenticated founder decision"):
                signing_preflight(activation_request)
            changed = root / "changed-request.json"
            for substitution in (
                {**wallet.read_json(adoption), "transcript_base64": wallet.read_json(activation_request)["transcript_base64"]},
                {**wallet.read_json(adoption), "statement": {**statement, "valid_until": 999}},
                {**wallet.read_json(adoption), "schema": "sovereign.founder-decision-request.v0"},
            ):
                wallet.write_json(changed, substitution, replace=True)
                with self.assertRaisesRegex(ValueError, "differs from the authenticated founder decision"):
                    signing_preflight(changed)
            with self.assertRaisesRegex(ValueError, "unavailable or expired"):
                signing_preflight(adoption, now=160)
            constitution.write_text("Changed constitution", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "differs from the signed commitments"):
                signing_preflight(adoption)
            constitution.write_text("Texte constitutionnel de qualification & review", encoding="utf-8")

            activation = {
                **authority,
                "constitution_adoption": wallet.sign_message(
                    crypto, self.founder_keys, transcripts["constitution_adoption"]),
                "founder_activation": wallet.sign_message(
                    crypto, self.founder_keys, transcripts["founder_activation"]),
            }
            wallet.write_json(root / "activation-approval.json", activation)
            with self.assertRaisesRegex(ValueError, "no pending signing request"):
                signing_preflight(adoption)
            with patch.object(founding_publication, "time", return_value=110), redirect_stdout(StringIO()) as readback_output:
                founding_publication.main(["verify", *publication_args, "--admission", str(root)])
            publication = codec.loads(readback_output.getvalue())
            self.assertEqual(publication["schema"], founding_publication.READBACK)
            self.assertEqual(publication["source"], review["source"])
            self.assertEqual(publication["assets"], 2)
            self.assertEqual(publication["manifest"], statement["founding_package"]["release_manifest"])
            extra = assets / "unreviewed-download.txt"
            extra.write_bytes(b"another candidate")
            with self.assertRaisesRegex(ValueError, "differs from the signed founding release"):
                founding_publication.verify(StandardNativeLedger(self.genesis, crypto), review["source"], assets,
                                           root, now=110)
            extra.unlink()
            original_bytes = wallet_download.read_bytes()
            wallet_download.write_bytes(original_bytes + b" altered")
            with self.assertRaisesRegex(ValueError, "differs from the signed founding release"):
                founding_publication.verify(StandardNativeLedger(self.genesis, crypto), review["source"], assets,
                                           root, now=110)
            wallet_download.write_bytes(original_bytes)
            self.check_production_publication_binding(crypto, root, documents, manifest_path, activation, release)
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
            chain = StandardNativeLedger(self.genesis, crypto)
            sealed = SealingFixture(chain, tuple(self.genesis["validators"]), self.fixture_keys)
            observation = root / "observation"
            for amount in (1, 2):
                payment = sealed.ledger.transaction("transfer", "frontier-reserve",
                                                    {"to": "ecosystem", "amount": amount, "fee": 1})
                sealed.include(ledger.envelope(
                    payment, wallet.sign_message(crypto, self.fixture_keys["frontier-reserve"], ledger.tx_message(payment)),
                ))
                height = sealed.ledger.height
                wallet.write_json(observation / "seals" / f"{height:08d}.json", sealed.seals[-1])
            first = financial_continuity.prepare(
                chain, sealed.seals[0], self.activation_policy, activation, at_unix=120,
                founding_package=documents, **release,
            )
            certified = {
                "statement": first,
                "signatures": {
                    name: wallet.sign_message(crypto, self.authority_keys[name], financial_continuity.message(first))
                    for name in tuple(self.authority_keys)[:3]
                },
            }
            wallet.write_json(observation / "commissioning-receipt.json", certified)
            witness_policy, witness_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, crypto)
            pin = history.policy_digest(witness_policy)
            for phase in ("opening", "current"):
                wallet.write_json(observation / f"{phase}-witness-policy.json", witness_policy)

            def witnessed(issued, *, height=None):
                size = sealed.ledger.height if height is None else height
                blocks = [seal["native_block"] for seal in sealed.seals[:size]]
                archive_path = root / f"public-history-{size}-{issued}.jsonl"
                archive.write_archive(archive_path, self.genesis, blocks)
                checkpoint = history.create_statement(
                    archive_path, witness_policy, pin, expected_tip=ledger.block_id(blocks[-1]["body"]),
                    issued_at=issued, valid_until=issued + 55, backend=crypto,
                )
                return history.assemble([
                    history._sign(name, witness_keys[name], checkpoint, witness_policy, crypto)
                    for name in tuple(witness_keys)[:witness_policy["witness_threshold"]]
                ])

            opening = witnessed(115, height=1)
            wallet.write_json(observation / "opening-checkpoint.json", opening)
            wallet.write_json(observation / "current-checkpoint.json", witnessed(195))
            observation_args = {"admission": root, "observation": observation, "witness_pin": pin,
                                "opening_witness_pin": pin, "at_unix": 200}
            public = founding_control.review_package(*context, **observation_args)
            anchor = public["certified_observation"]["checkpoint"]
            self.assertEqual(anchor["height"], 2)
            self.assertEqual(anchor["block_id"], sealed.ledger.tip)
            self.assertEqual(public["certified_observation"]["first_block"], first["first_block"])
            self.assertEqual(public["certified_observation"]["opening_witness_time"], 115)
            self.assertEqual(public["certified_observation"]["active_validators"], 4)
            self.assertFalse(public["financial_authorization"]["available"])
            self.assertNotIn("founder_signing_requests", public)
            observed_output = root / "post-founding-observation"
            founding_control.write_review(observed_output, public, admission=root)
            self.assertEqual(wallet.read_json(observed_output / "observation-anchor.json"), anchor)
            for language in ("en", "fr"):
                html = (observed_output / f"review-{language}.html").read_text(encoding="utf-8")
                self.assertIn(founding_control.COPY[language]["observation_title"], html)
                self.assertNotIn(founding_control.COPY[language]["activate"], html)
                self.assertNotIn('id="activation-hold"', html)
                self.assertNotIn('aria-describedby="activation-hold"', html)
            self.assertEqual(public, founding_control.review_package(*context, **observation_args, previous_checkpoint=anchor))
            earlier = {**anchor, "height": 1, "block_id": first["first_block"], "issued_at": 125,
                       "state_root": sealed.seals[0]["native_block"]["body"]["state_root"]}
            self.assertEqual(public, founding_control.review_package(*context, **observation_args, previous_checkpoint=earlier))
            with self.assertRaisesRegex(ValueError, "conflicts with the previously retained checkpoint"):
                founding_control.review_package(
                    *context, **observation_args, previous_checkpoint={**earlier, "state_root": anchor["state_root"]},
                )
            with self.assertRaisesRegex(ValueError, "conflicts with locally retained history"):
                founding_control.review_package(
                    *context, **observation_args, previous_checkpoint={**anchor, "block_id": first["first_block"]},
                )
            with self.assertRaisesRegex(ValueError, "minimum|height"):
                founding_control.review_package(*context, **observation_args, minimum_height=3)
            with self.assertRaisesRegex(ValueError, "outside|expired|valid"):
                founding_control.review_package(*context, **{**observation_args, "at_unix": 250})
            wallet.write_json(observation / "opening-checkpoint.json", witnessed(121, height=1), replace=True)
            with self.assertRaisesRegex(ValueError, "issued in the future"):
                founding_control.review_package(*context, **observation_args)
            with self.assertRaisesRegex(ValueError, "both independent witness policy pins"):
                founding_control.review_package(*context, **{**observation_args, "opening_witness_pin": None})
            self.check_successor(
                chain, sealed, root, certified, activation, witnessed,
                first_witness=(witness_policy, pin, opening), witness_policy=witness_policy, witness_pin=pin,
                at_unix=200, founding_package=documents, **release,
            )
            constitution.write_text("Changed terms after verification", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed after verification"):
                founding_control.write_review(root / "substituted-review", approved, admission=root)

    def check_production_publication_binding(self, crypto, root, documents, manifest_path, activation, release):
        original_manifest = manifest_path.read_bytes()
        package = root / "published-delivery"
        package.mkdir()
        files = {}
        for product in production_release.REQUIRED_PRODUCTS:
            name = f"{product}.bin"
            content = f"Disposable {product} download".encode()
            (package / name).write_bytes(content)
            files[name] = {"product": product, "bytes": len(content), "sha256": sha256(content).hexdigest()}
        identity = {"source": release["release_sha"], "tree": "b" * 40, "tag": production_release.TAG,
                    "repository": production_release.delivery.REPO}
        wallet.write_json(package / "release-manifest.json", {**identity, "schema": production_release.MANIFEST,
                                                             "files": files})
        wallet.write_json(package / "acceptance-record.json", {**identity, "schema": production_release.ACCEPTANCE,
                                                               "evidence": {name: codec.digest("review-fixture", name)
                                                                            for name in production_release.REVIEW_EVIDENCE}})
        wallet.write_json(package / "qualified-main-runs.json", qualification_records())
        keys = {f"publication-{i}": wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for i in range(3)}
        policy = {"schema": production_release.POLICY, "threshold": 3,
                  "signers": {name: {suite: key.public_key for suite, key in bundle.items()}
                              for name, bundle in keys.items()}}
        wallet.write_json(package / "publication-policy.json", policy)
        statement = {**identity, "schema": production_release.APPROVAL, "purpose": "software-publication",
                     "manifest_sha256": sha256((package / "release-manifest.json").read_bytes()).hexdigest(),
                     "acceptance_sha256": sha256((package / "acceptance-record.json").read_bytes()).hexdigest(),
                     "main_qualification_sha256": sha256((package / "qualified-main-runs.json").read_bytes()).hexdigest(),
                     "issued_at": 90, "valid_until": 99}
        wallet.write_json(package / "publication-approval.json", {
            "statement": statement,
            "signatures": {name: wallet.sign_message(crypto, bundle, production_release.signing_message(statement))
                           for name, bundle in keys.items()},
        })
        manifest_path.write_bytes((package / "release-manifest.json").read_bytes())
        founding = {**activation["statement"], "founding_package": financial_gate.package_commitments(documents)}
        revised = {
            "statement": founding,
            "approvals": {name: wallet.sign_message(crypto, self.authority_keys[name], financial_gate.message(founding))
                          for name in tuple(self.authority_keys)[:3]},
            "constitution_adoption": wallet.sign_message(crypto, self.founder_keys, financial_gate.constitution_message(founding)),
            "founder_activation": wallet.sign_message(crypto, self.founder_keys, financial_gate.founder_activation_message(founding)),
        }
        wallet.write_json(root / "activation-approval.json", revised, replace=True)
        chain = StandardNativeLedger(self.genesis, crypto)
        pin = production_release.policy_pin(policy)
        args = (chain, release["release_sha"], package, root)
        with self.assertRaisesRegex(ValueError, "independently retained publication policy pin"):
            founding_publication.verify(*args, now=110)
        readback_result = founding_publication.verify(*args, now=110, publication_policy_pin=pin)
        self.assertEqual(readback_result["chain_id"], chain.chain_id)
        self.assertEqual(readback_result["tag"], production_release.TAG)
        self.assertEqual(readback_result["manifest"], founding["founding_package"]["release_manifest"])
        with (package / "release-manifest.json").open("ab") as file:
            file.write(b" ")
        with self.assertRaisesRegex(ValueError, "published manifest differs"):
            founding_publication.verify(*args, now=110, publication_policy_pin=pin)
        manifest_path.write_bytes(original_manifest)
        wallet.write_json(root / "activation-approval.json", activation, replace=True)

    def check_successor(self, initial, native, directory, receipt, approval, witnessed, **scope):
        current = native.ledger
        crypto = current.crypto
        governors = tuple(sorted(current.state["governors"]))[:3]
        successor_keys = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
        change = current.transaction("rotate_governor", "governance", {
            "governor": governors[0], "policy": ledger.make_policy(successor_keys.values(), version=2),
        })

        def signatures(names, message):
            return {name: wallet.sign_message(crypto, keys, message) for name, keys in names.items()}

        old = {name: self.fixture_keys[name] for name in governors}
        native.include(ledger.envelope(change, approvals=signatures(old, ledger.tx_message(change)),
                                       proof=wallet.sign_message(crypto, successor_keys, ledger.proof_message(change))))
        next_head = native.ledger
        checkpoint = witnessed(195)
        topology_path = directory / "successor-topology.json"
        topology = deepcopy(self.topology)
        topology["peers"]["validator-0"]["port"] += 500
        topology_path.write_bytes(codec.canonical(topology))
        manifest = directory / "successor-release-manifest"
        manifest.write_bytes(b"disposable reviewed release bytes")
        predecessor = codec.digest("fixture", "retained predecessor")
        statement = {
            "schema": operational_succession.SCHEMA, "chain_id": next_head.chain_id,
            "founding_approval": receipt["statement"]["approval_id"], "predecessor": predecessor,
            "checkpoint": {key: checkpoint["statement"][key] for key in ("height", "block_id", "state_root")},
            "governors": operational_succession.policy_commitment(next_head.state), "release": "b" * 40,
            "topology_sha256": sha256(topology_path.read_bytes()).hexdigest(),
            "release_manifest_sha256": sha256(manifest.read_bytes()).hexdigest(),
        }
        message = operational_succession.message(statement)
        votes = signatures({**old, governors[0]: successor_keys}, message)
        pin = codec.digest(operational_succession.SCHEMA, statement)
        inputs = {"predecessor_pin": predecessor, "successor_pin": pin, "topology": topology_path,
                  "release_manifest": manifest, "checkpoint_bundle": checkpoint, **scope}

        def verify(approvals, **changes):
            return operational_succession.verify(
                initial, lambda height: native.seals[height - 1], receipt, self.activation_policy, approval,
                successor={"statement": statement, "approvals": approvals}, **(inputs | changes),
            )

        verified = verify(votes)
        self.assertEqual(verified["checkpoint"]["height"], current.height + 1)
        self.check_successor_command(
            initial.genesis, native, directory, receipt, {"statement": statement, "approvals": votes},
            history.retained_anchor(witnessed(194, height=current.height)["statement"]), inputs, verified,
        )
        with self.assertRaisesRegex(ValueError, "signature|authorize|threshold"):
            verify(signatures(old, message))
        with self.assertRaisesRegex(ValueError, "transition commitments"):
            verify(votes, predecessor_pin=codec.digest("fixture", "different predecessor"))
        manifest.write_bytes(b"changed release bytes")
        with self.assertRaisesRegex(ValueError, "approved bytes"):
            verify(votes)

    def check_successor_command(self, genesis, native, directory, receipt, successor, previous, inputs, expected):
        observation = directory / "successor-observation"
        opening_policy, opening_pin, opening = inputs["first_witness"]
        for name, value in (
            ("commissioning-receipt", receipt), ("opening-witness-policy", opening_policy),
            ("opening-checkpoint", opening), ("current-witness-policy", inputs["witness_policy"]),
            ("current-checkpoint", inputs["checkpoint_bundle"]),
        ):
            wallet.write_json(observation / f"{name}.json", value)
        for height, seal in enumerate(native.seals, 1):
            wallet.write_json(observation / "seals" / f"{height:08d}.json", seal)
        genesis_path, statement_path, previous_path = (
            directory / name for name in ("command-genesis.json", "successor.json", "retained-checkpoint.json")
        )
        wallet.write_json(genesis_path, genesis)
        wallet.write_json(statement_path, successor)
        wallet.write_json(previous_path, previous)
        argv = [
            "--genesis", str(genesis_path), "--chain-id", expected["chain_id"], "--admission", str(directory),
            "--observation", str(observation), "--opening-witness-pin", opening_pin,
            "--current-witness-pin", inputs["witness_pin"], "--previous-checkpoint", str(previous_path),
            "--predecessor-pin", inputs["predecessor_pin"], "--successor-pin", inputs["successor_pin"],
            "--successor", str(statement_path), "--topology", str(inputs["topology"]),
            "--release-manifest", str(inputs["release_manifest"]),
        ]
        with patch.object(operational_succession, "time", return_value=inputs["at_unix"]):
            with redirect_stdout(StringIO()) as output:
                operational_succession.main(argv)
            self.assertEqual(codec.loads(output.getvalue()), expected)
            wallet.write_json(previous_path, {**previous, "state_root": successor["statement"]["checkpoint"]["state_root"]},
                              replace=True)
            with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
                with self.assertRaises(SystemExit) as refusal:
                    operational_succession.main(argv)
            self.assertEqual(refusal.exception.code, 2)
            self.assertEqual(output.getvalue(), "")
            self.assertIn("previously retained checkpoint", errors.getvalue())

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
