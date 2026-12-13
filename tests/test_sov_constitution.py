"""Native founding authority tests with disposable keys and reviewed-budget fixtures."""

from base64 import b64decode
from contextlib import closing, contextmanager
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis import (
    codec, financial_gate, founder_authority, founder_continuity, history, history_renewal, ledger, monetary_activity,
    pre_genesis_continuity, reserve_mandates, sov_constitution, wallet,
)
from qualification import financial_continuity, operational_succession, production_release
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


class ConstitutionalFoundingTests(unittest.TestCase):
    release = "a" * 40
    topology = "b" * 64
    clock = 100

    @classmethod
    def setUpClass(cls):
        cls.crypto = StandardCrypto()
        cls.validators = tuple(f"validator-{i}" for i in range(4))
        governors = tuple(f"governor-{i}" for i in range(4))
        payees = tuple(f"payee-{i}" for i in range(4))
        cls.authorities = tuple(f"authority-{i}" for i in range(4))
        cls.allocations = {name: name for name, _ in sov_constitution.ALLOCATION_BPS}
        names = {*cls.validators, *governors, *payees, *cls.authorities, *cls.allocations, "fees", "founding-device"}
        cls.keys = {name: wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS) for name in names}
        policies = {name: ledger.make_policy(bundle.values()) for name, bundle in cls.keys.items()}
        cls.genesis = ledger.make_genesis(
            {**{name: {"balance": 10**14 * bps, "policy": policies[name]}
                for name, bps in sov_constitution.ALLOCATION_BPS},
             **{name: {"balance": 0, "policy": policies[name]} for name in (*payees, "fees")}},
            {name: policies[name] for name in cls.validators},
            "Disposable constitutional founding fixture", pq_only=True, validator_replacement=True,
            native_rounds=True, sustained_rounds=True, governors={name: policies[name] for name in governors},
            native_asset={"symbol": "SOV", "decimals": 9},
            native_fees={"collector": "fees", "transfer": 9, "registration": 14},
            validator_economics={"share_bps": 3_333, "payees": dict(zip(cls.validators, payees, strict=True))},
        )
        cls.authority_policy = {name: policies[name] for name in cls.authorities}
        cls.founder_policy = {"identity": "founding-device", "policy": policies["founding-device"]}

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.package = self.root / "founding-package"
        self.package.mkdir()
        for name in financial_gate.FOUNDING_FILES.values():
            (self.package / name).write_text(f"Disposable reviewed {name}", encoding="utf-8")
        self.constitution = self.package / financial_gate.FOUNDING_FILES["constitution"]
        self.budget_file = self.package / sov_constitution.BUDGET_FILE
        self.policy = {
            "schema": financial_gate.CONSTITUTIONAL_POLICY, "authorities": self.authority_policy,
            "founder": self.founder_policy, "monetary_terms": {
                "schema": sov_constitution.TERMS,
                "document": financial_gate.document_commitment(self.constitution.read_bytes()),
                "allocation_accounts": self.allocations,
            },
        }
        self.chain = self.build(self.genesis)

    def build(self, genesis):
        return StandardNativeLedger({**genesis, "financial_authority": financial_gate.policy_pin(self.policy)}, self.crypto)

    def budget(self, chain):
        operators = {name: {"routine_cost_atoms": "6", "recovery_cost_atoms": "2", "reserve_cap_atoms": "0"}
                     for name in self.validators}
        return {"schema": sov_constitution.BUDGET, "chain_id": chain.chain_id,
                "evidence": {name: codec.digest("budget-fixture", name) for name in sov_constitution.EVIDENCE},
                "transition": [{"interval": "transition", "gross_fee_floor_atoms": "0", "operators":
                                {name: {**row, "reserve_cap_atoms": "8"} for name, row in operators.items()}}],
                "steady_state": {"interval": "steady", "gross_fee_floor_atoms": "100", "operators": operators}}

    def sign(self, chain, budget):
        self.budget_file.write_bytes(codec.canonical(budget))
        evidence = {name: codec.digest("external-review-fixture", name) for name in
                    ("security", "operators", "hardware", "recovery", "legal")}
        dynasty = self.policy["schema"] == financial_gate.DYNASTY_POLICY
        if dynasty or self.policy["schema"] == financial_gate.FOUNDER_AUTHORITY_POLICY:
            evidence["founder-authority"] = codec.digest("external-review-fixture", "founder-authority")
        if reserve_mandates.FIELD in chain.genesis.get("founder_authority", {}):
            evidence["reserve-mandates"] = codec.digest("external-review-fixture", "reserve-mandates")
        if dynasty:
            evidence["founder-continuity"] = codec.digest("external-review-fixture", "founder-continuity")
            if chain.genesis["founder_authority"]["schema"] == founder_continuity.ATOMIC:
                evidence["participant-procedure"] = codec.digest("external-review-fixture", "participant-procedure")
        evidence["economics"] = financial_gate.document_commitment(self.budget_file.read_bytes())
        statement = {
            "schema": financial_gate.FOUNDING_APPROVAL, "chain_id": chain.chain_id, "release": self.release,
            "topology_sha256": self.topology, "issued_at": self.clock, "valid_until": self.clock + 60,
            "founding_package": financial_gate.package_commitments(self.package, continuity=dynasty),
            "review_evidence": evidence,
        }
        signed = {
            "statement": statement,
            "approvals": {name: wallet.sign_message(self.crypto, self.keys[name], financial_gate.message(statement))
                          for name in self.authorities[:3]},
            "constitution_adoption": wallet.sign_message(self.crypto, self.keys["founding-device"],
                                                        financial_gate.constitution_message(statement)),
            "founder_activation": wallet.sign_message(self.crypto, self.keys["founding-device"],
                                                      financial_gate.founder_activation_message(statement)),
        }
        if dynasty:
            signed["continuity_adoption"] = wallet.sign_message(
                self.crypto, self.keys["founding-device"], pre_genesis_continuity.adoption_message(statement),
            )
        return signed

    def check(self, chain, proof):
        return financial_gate.verify(chain, self.policy, proof, release_sha=self.release,
                                     topology_sha256=self.topology, at_unix=self.clock, founding_package=self.package)

    def test_native_launch_and_keyless_review_check_exact_inputs(self):
        approval = self.sign(self.chain, self.budget(self.chain))
        review = {name: approval[name] for name in ("statement", "approvals")}
        wallet.write_json(self.root / "activation-policy.json", self.policy)
        wallet.write_json(self.root / "activation-approval.json", approval)
        wallet.write_json(self.root / "founding-review.json", review)
        wallet.write_json(self.root / "release.json", {"release_sha": self.release, "topology_sha256": self.topology})
        decision = self.check(self.chain, approval)
        scope = {"release_sha": self.release, "topology_sha256": self.topology,
                 "at_unix": self.clock, "founding_package": self.package}
        with self.assertRaisesRegex(ValueError, "genesis-pinned constitutional Founder Authority"):
            financial_gate.verify_new_launch(self.chain, self.policy, approval, **scope)
        old_policy = {**self.policy, "schema": financial_gate.FOUNDING_POLICY}
        del old_policy["monetary_terms"]
        with self.assertRaisesRegex(ValueError, "genesis-pinned constitutional Founder Authority"):
            financial_gate.verify_new_launch(self.chain, old_policy, approval, **scope)
        self.assertEqual(monetary_activity.financial_admission(self.chain, self.root, (), self.clock), decision)
        readback = monetary_activity.financial_admission(self.chain, self.root, (), self.clock, founding_review=True)
        self.assertEqual(readback.review_id, decision.approval_id)
        self.assertNotEqual(decision.founding_decisions.adoption_id, decision.founding_decisions.activation_id)
        self.budget_file.write_bytes(self.budget_file.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "quorum-approved economic evidence"):
            self.check(self.chain, approval)


    def configuration(self, schema):
        opening_mandates = {
            role: {"purpose": codec.digest("reviewed-opening-mandate", role), "recipients": [],
                   "total_atoms": 0, "per_payment_atoms": 0, "from_height": 1, "through_height": 100}
            for role in reserve_mandates.ROLES
        }
        return {"schema": schema, **self.founder_policy,
                "allocation_accounts": self.allocations, "reserve_mandates": opening_mandates}

    def native_founder_genesis(self):
        self.policy["schema"] = financial_gate.FOUNDER_AUTHORITY_POLICY
        return {**self.genesis, "founder_authority": self.configuration(reserve_mandates.SCHEMA)}

    def test_legacy_founder_authority_remains_verifiable_after_launch_policy_advances(self):
        self.policy["schema"] = financial_gate.FOUNDER_AUTHORITY_POLICY
        configuration = self.configuration(reserve_mandates.SCHEMA)
        chain = self.build({**self.genesis, "founder_authority": configuration})
        approval = self.sign(chain, self.budget(chain))
        scope = {"release_sha": self.release, "topology_sha256": self.topology,
                 "at_unix": self.clock, "founding_package": self.package}
        self.check(chain, approval)
        with self.assertRaisesRegex(ValueError, "authenticated Founder continuity"):
            financial_gate.verify_new_launch(chain, self.policy, approval, **scope)
        unsigned_review = {key: approval[key] for key in ("statement", "approvals")}
        self.assertIn("founder-authority", financial_gate.inspect_founding(
            chain, self.policy, unsigned_review, **scope).evidence)
        altered = deepcopy(approval)
        del altered["statement"]["review_evidence"]["founder-authority"]
        with self.assertRaisesRegex(ValueError, "review evidence commitments"):
            self.check(chain, altered)
        altered = deepcopy(approval)
        del altered["statement"]["review_evidence"]["reserve-mandates"]
        with self.assertRaisesRegex(ValueError, "review evidence commitments"):
            self.check(chain, altered)
        legacy_config = {**configuration, "schema": founder_authority.SCHEMA}
        del legacy_config[reserve_mandates.FIELD]
        legacy = self.build({**self.genesis, "founder_authority": legacy_config})
        legacy_approval = self.sign(legacy, self.budget(legacy))
        self.check(legacy, legacy_approval)
        with self.assertRaisesRegex(ValueError, "authenticated Founder continuity"):
            financial_gate.verify_new_launch(legacy, self.policy, legacy_approval, **scope)
        self.budget_file.write_bytes(codec.canonical(self.budget(chain)))
        wrong_policy = {**self.policy, "founder": {"identity": "lookalike", "policy": self.founder_policy["policy"]}}
        wrong_genesis = {**chain.genesis, "financial_authority": financial_gate.policy_pin(wrong_policy)}
        wrong_chain = StandardNativeLedger(wrong_genesis, self.crypto)
        with self.assertRaisesRegex(ValueError, "must match the native Founder Authority"):
            financial_gate.verify(wrong_chain, wrong_policy, approval, **scope)

    def chartered_founder_genesis(self):
        self.policy["schema"] = financial_gate.DYNASTY_POLICY
        charter = b"Disposable Dynasty charter for the tested opening profile.\n"
        charter_path = self.package / pre_genesis_continuity.FILES[pre_genesis_continuity.CHARTER]
        charter_path.write_bytes(charter)
        configuration = self.configuration(founder_continuity.SCHEMA)
        configuration[pre_genesis_continuity.CHARTER] = financial_gate.document_commitment(charter)
        chain = self.build({**self.genesis, "founder_authority": configuration})
        instrument = {
            "schema": pre_genesis_continuity.SCHEMA, "holder": self.founder_policy["identity"],
            "disposition": "holder-cleared",
            **{name: codec.digest("protected-continuity-fixture", name) for name in (
                "legal_authority", "designation", "independent_retention", "disposition_evidence",
            )},
        }
        path = self.package / pre_genesis_continuity.FILES[pre_genesis_continuity.RECORD]
        wallet.write_json(path, instrument)
        return chain, charter_path, path, instrument

    def test_chartered_validator_payee_changes_preserve_opening_allocation_separation(self):
        chain, _, _, _ = self.chartered_founder_genesis()
        seat = self.validators[0]
        current = chain.state["validator_payees"][seat]
        self.assertIn("possession_policy", chain.governance_requirements(chain.transaction(
            "set_validator_payee", "governance", {"validator": seat, "payee": current},
        )))
        for account in self.allocations.values():
            with self.subTest(allocation=account):
                update = chain.transaction("set_validator_payee", "governance", {
                    "validator": seat, "payee": account,
                })
                with self.assertRaisesRegex(ValueError, "constitutional allocation accounts cannot receive"):
                    chain.governance_requirements(update)

    def test_first_start_requires_authenticated_active_continuity_and_a_separate_signature(self):
        chain, charter_path, path, instrument = self.chartered_founder_genesis()
        scope = {"release_sha": self.release, "topology_sha256": self.topology,
                 "at_unix": self.clock, "founding_package": self.package}
        approval = self.sign(chain, self.budget(chain))
        with self.assertRaisesRegex(ValueError, "independently retained current founding review"):
            financial_gate.verify_new_launch(chain, self.policy, approval, **scope)
        scope["continuity_pin"] = codec.digest("financial-activation", approval["statement"])
        result = financial_gate.verify_new_launch(chain, self.policy, approval, **scope)
        self.assertIsNotNone(result.founding_decisions.continuity_adoption_id)
        self.assertEqual(len({result.founding_decisions.continuity_adoption_id,
                              result.founding_decisions.adoption_id, result.founding_decisions.activation_id}), 3)
        swapped = {**approval, "continuity_adoption": approval["constitution_adoption"]}
        with self.assertRaisesRegex(ValueError, "invalid cryptographic signature"):
            financial_gate.verify_new_launch(chain, self.policy, swapped, **scope)
        with self.assertRaisesRegex(ValueError, "unavailable or expired"):
            financial_gate.verify_new_launch(chain, self.policy, approval, **{**scope, "at_unix": 160})
        with self.assertRaisesRegex(ValueError, "differs from the independently retained current founding review"):
            financial_gate.verify_new_launch(chain, self.policy, approval,
                                             **{**scope, "continuity_pin": codec.digest("prior-review", instrument)})
        for disposition in ("preparation-only", "reauthorization-required", "held"):
            with self.subTest(disposition=disposition):
                path.write_bytes(codec.canonical({**instrument, "disposition": disposition}))
                with self.assertRaisesRegex(ValueError, "differs from the signed commitments"):
                    financial_gate.verify_new_launch(chain, self.policy, approval, **scope)
                held = self.sign(chain, self.budget(chain))
                review = {key: held[key] for key in ("statement", "approvals")}
                readback = financial_gate.inspect_founding(
                    chain, self.policy, review, **{key: value for key, value in scope.items() if key != "continuity_pin"},
                )
                self.assertEqual(readback.continuity.disposition, disposition)
                with self.assertRaisesRegex(ValueError, "disposition holds activation"):
                    financial_gate.verify_new_launch(chain, self.policy, held, **scope)
        path.write_bytes(codec.canonical(instrument))
        charter_path.write_bytes(b"Different charter")
        with self.assertRaisesRegex(ValueError, "charter differs from the native constitutional commitment"):
            financial_gate.verify_new_launch(chain, self.policy, self.sign(chain, self.budget(chain)), **scope)

    @unittest.skipUnless(os.name == "posix", "The operator path requires POSIX custody and service APIs")
    def test_witnessed_upgrade_fences_old_peer_and_resumes_the_same_signer_store(self):
        self.exercise_witnessed_upgrade(self.build(self.native_founder_genesis()))

    @unittest.skipUnless(os.name == "posix", "The operator path requires POSIX custody and service APIs")
    def test_chartered_founder_launch_retains_its_authorization_across_witnessed_upgrade(self):
        chain, _, _, _ = self.chartered_founder_genesis()
        self.exercise_witnessed_upgrade(chain)

    def exercise_witnessed_upgrade(self, chain):
        from zipfile import ZipFile

        import qualification
        from qualification import deployment_runtime
        from qualification.live_peer import _OperatorPeer
        from qualification.native_signer import SCHEMA as DEVICE_REGISTRY

        fixture = SealingFixture(chain, self.validators, self.keys)
        identity, founder = self.validators[0], self.founder_policy["identity"]
        governors = tuple(sorted(chain.genesis["governors"]))[:3]
        scope = {"release_sha": self.release, "topology_sha256": self.topology, "founding_package": self.package}
        chartered = self.policy["schema"] == financial_gate.DYNASTY_POLICY
        installed = self.root / "installed-validator"
        for package in deployment_runtime.PACKAGES:
            entry = installed / package / "fixture.py"
            entry.parent.mkdir(parents=True)
            entry.write_bytes(f"# {package}\n".encode())
        exe = self.root / "service-interpreter"
        exe.write_bytes(b"Reviewed disposable service interpreter")

        def measure_exe():
            return sha256(exe.read_bytes()).hexdigest()

        def distribution(directory, source, *, founding=False):
            directory.mkdir()
            products = {f"{name}.bin": name for name in production_release.REQUIRED_PRODUCTS}
            for filename in products:
                (directory / filename).write_text(f"Disposable release bytes for {filename}", encoding="utf-8")
            wheel = directory / "cryptogenesis_omega-0.1.0-py3-none-any.whl"
            with ZipFile(wheel, "w") as archive:
                for entry in sorted(installed.glob("*/fixture.py")):
                    archive.write(entry, entry.relative_to(installed))
            products[wheel.name] = "validator"
            launch = SimpleNamespace(deployment_wheel=wheel, listen="127.0.0.1")
            opening_launch = SimpleNamespace(deployment_wheel=wheel, listen="127.0.0.1", commissioning_receipt=None)
            readbacks = [(deployment_runtime.APPROVALS, launch, False)]
            if founding:
                readbacks.append((deployment_runtime.OPENING_APPROVALS, opening_launch, True))
            with patch.object(deployment_runtime, "interpreter_digest", side_effect=measure_exe):
                for name, options, opening in readbacks:
                    readback = deployment_runtime.describe(options, opening=opening)
                    (directory / name).write_bytes(codec.canonical({
                        "schema": deployment_runtime.SCHEMA,
                        "roles": {seat: readback for seat in self.validators},
                    }))
                    products[name] = "validator"
            manifest = directory / "release-manifest.json"
            manifest.write_bytes(codec.canonical(production_release.manifest(directory, products, source, "d" * 40)))
            return manifest, launch, opening_launch

        @contextmanager
        def installed_runtime(extra_qualification_path=None):
            verify_installation = deployment_runtime.verify_installation
            # The checkout and the installed distribution both contribute to
            # this namespace during test discovery. Model the isolated service.
            qualification_paths = [str(Path(deployment_runtime.__file__).resolve().parent)]
            if extra_qualification_path is not None:
                qualification_paths.append(str(extra_qualification_path))
            with (patch.object(qualification, "__path__", qualification_paths),
                  patch.object(deployment_runtime, "interpreter_digest", side_effect=measure_exe),
                  patch.object(deployment_runtime, "verify_installation",
                               side_effect=lambda asset, root: verify_installation(asset, installed))):
                yield

        founding_runtime = {}
        if chartered:
            origin, continuing_launch, opening_launch = distribution(
                self.root / "founding-distribution", self.release, founding=True,
            )
            (self.package / financial_gate.FOUNDING_FILES["release_manifest"]).write_bytes(origin.read_bytes())
            founding_runtime = {"deployment_manifest": origin, "deployment_launch": continuing_launch}
        approval = self.sign(chain, self.budget(chain))
        if chartered:
            initial_authorization = financial_gate.verify_new_launch(
                chain, self.policy, approval, at_unix=self.clock, **scope,
                continuity_pin=codec.digest("financial-activation", approval["statement"]),
            )
            with installed_runtime():
                with self.assertRaisesRegex(ValueError, "requires the exact founding distribution"):
                    financial_continuity.verify_founding_runtime(
                        initial_authorization, approval, identity, None, opening_launch, opening=True,
                    )
                with self.assertRaisesRegex(ValueError, "service configuration differs"):
                    financial_continuity.verify_founding_runtime(
                        initial_authorization, approval, identity, origin, continuing_launch, opening=True,
                    )
                financial_continuity.verify_founding_runtime(
                    initial_authorization, approval, identity, origin, opening_launch, opening=True,
                )
        else:
            initial_authorization = self.check(chain, approval)

        def sign(name, message):
            return wallet.sign_message(self.crypto, self.keys[name], message)

        def transfer():
            body = fixture.ledger.transaction("transfer", "founder", {"to": "treasury", "amount": 10})
            return ledger.envelope(body, sign("founder", ledger.tx_message(body)))

        fixture.include(transfer())
        opening = fixture.ledger
        statement = financial_continuity.prepare(chain, fixture.seals[0], self.policy, approval, at_unix=120, **scope)
        receipt = {"statement": statement, "signatures": {
            name: sign(name, financial_continuity.message(statement)) for name in self.authorities[:3]}}
        opening_policy, opening_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.crypto)
        current_policy, current_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.crypto)

        def witness(subject, policy, keys, when):
            signed = {"schema": history.STATEMENT, "chain_id": subject.chain_id, "policy_digest": history.policy_digest(policy),
                      "policy_version": policy["version"], "height": subject.height, "block_id": subject.tip,
                      "state_root": subject.state_commitment(), "issued_at": when, "valid_until": when + 90}
            return {"schema": history.BUNDLE, "statement": signed, "approvals": {
                name: wallet.sign_message(self.crypto, keys[name], history.checkpoint_message(signed))
                for name in tuple(keys)[:policy["witness_threshold"]]}}

        opening_witness = (opening_policy, history.policy_digest(opening_policy),
                           witness(opening, opening_policy, opening_keys, 119))
        topology = self.root / "successor-topology.json"
        topology.write_bytes(codec.canonical({
            "format": "cryptogenesis.peer-topology.v1", "chain_id": chain.chain_id,
            "peers": {name: {"address": "127.0.0.1", "port": 28000 + index, "name": "localhost",
                             "pin": sha256(name.encode()).hexdigest()}
                      for index, name in enumerate(self.validators)},
            "observer_pins": [sha256(b"independent-disposable-observer").hexdigest()],
        }))
        release = "c" * 40
        manifest, launch, _ = distribution(self.root / "successor-distribution", release)
        action = {"kind": founder_authority.SUCCESSOR, "predecessor": chain.chain_id, "release": release,
                  "topology_sha256": sha256(topology.read_bytes()).hexdigest(),
                  "release_manifest_sha256": sha256(manifest.read_bytes()).hexdigest()}
        authorization = opening.transaction(founder_authority.KIND, founder, {
            "decision": "authorize", "action": action, "evidence": codec.digest("disposable-upgrade", "review"),
            "through_height": 3,
        })
        fixture.include(ledger.envelope(authorization, sign(founder, founder_authority.message(authorization))))
        parent = fixture.ledger
        parent_witness = witness(parent, current_policy, current_keys, 195)

        def read_seal(height):
            return fixture.seals[height - 1]

        witnessed = {**scope, "at_unix": 200, "first_witness": opening_witness,
                     "witness_policy": current_policy, "witness_pin": history.policy_digest(current_policy)}

        def continue_with(checkpoint_bundle, *, extra_qualification_path=None, **runtime):
            with installed_runtime(extra_qualification_path):
                return financial_continuity.verify(chain, identity, read_seal, receipt, self.policy, approval,
                                                   checkpoint_bundle=checkpoint_bundle, **witnessed, **runtime)

        if chartered:
            with self.assertRaisesRegex(ValueError, "requires the exact founding distribution"):
                continue_with(parent_witness)
            with self.assertRaisesRegex(ValueError, "service configuration differs"):
                continue_with(parent_witness, **(founding_runtime | {"deployment_launch": opening_launch}))
        before = continue_with(parent_witness, **founding_runtime)
        self.assertEqual(before.authorization, initial_authorization)
        runtime = {"runtime_release": release, "runtime_topology": action["topology_sha256"],
                   "deployment_manifest": manifest, "deployment_launch": launch}
        with self.assertRaisesRegex(ValueError, "requires a witnessed certified operational deployment"):
            continue_with(parent_witness, **runtime)
        successor = {
            "schema": operational_succession.SCHEMA, "chain_id": chain.chain_id, "founding_approval": before.authorization.approval_id,
            **{key: action[key] for key in founder_authority.SUCCESSOR_FIELDS},
            "checkpoint": {key: parent_witness["statement"][key] for key in ("height", "block_id", "state_root")},
            "governors": operational_succession.policy_commitment(parent.state),
        }
        review = operational_succession.verify(
            chain, read_seal, receipt, self.policy, approval, checkpoint_bundle=parent_witness, **witnessed,
            predecessor_pin=chain.chain_id, successor_pin=codec.digest(operational_succession.SCHEMA, successor),
            successor={"statement": successor, "approvals": {
                name: sign(name, operational_succession.message(successor)) for name in governors}},
            topology=topology, release_manifest=manifest,
        )
        body = review["native_activation"]["body"]
        transcript = b64decode(review["native_activation"]["message_b64"], validate=True)
        self.assertEqual(transcript, founder_authority.message(body))
        fixture.include(ledger.envelope(body, sign(founder, transcript),
                                       approvals={name: sign(name, transcript) for name in governors}))
        cutover = fixture.ledger
        cutover_witness = witness(cutover, current_policy, current_keys, 196)
        self.assertEqual(parent.state["accounts"], cutover.state["accounts"])
        activated = founder_authority.operational_deployment(cutover.state)
        self.assertEqual(activated["height"], cutover.height)
        self.assertEqual(activated["predecessor"], chain.chain_id)
        with self.assertRaisesRegex(ValueError, "opening witness and exact release manifest"):
            continue_with(cutover_witness)
        with self.assertRaisesRegex(ValueError, "source or topology differs"):
            continue_with(cutover_witness, **(runtime | {"runtime_release": self.release}))
        with self.assertRaisesRegex(ValueError, "source or topology differs"):
            continue_with(cutover_witness, **(runtime | {"runtime_topology": self.topology}))
        wrong_manifest = self.root / "wrong-manifest.json"
        wrong_manifest.write_bytes(manifest.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "manifest differs"):
            continue_with(cutover_witness, **(runtime | {"deployment_manifest": wrong_manifest}))
        with self.assertRaisesRegex(ValueError, "requires the verified operator runtime"):
            continue_with(cutover_witness, **(runtime | {"deployment_launch": None}))
        executable = exe.read_bytes()
        exe.write_bytes(b"Unreviewed disposable service interpreter")
        with self.assertRaisesRegex(ValueError, "running validator executable differs"):
            continue_with(cutover_witness, **runtime)
        exe.write_bytes(executable)
        with self.assertRaisesRegex(ValueError, "service configuration differs"):
            changed = SimpleNamespace(deployment_wheel=launch.deployment_wheel, listen="127.0.0.2")
            continue_with(cutover_witness, **(runtime | {"deployment_launch": changed}))
        with self.assertRaisesRegex(ValueError, "a loaded validator module is outside the approved installation"):
            continue_with(cutover_witness, extra_qualification_path=installed / "qualification", **runtime)
        module = installed / "qualification" / "fixture.py"
        original = module.read_bytes()
        module.write_bytes(original.replace(b"qualification", b"untrustedcode"))
        with self.assertRaisesRegex(ValueError, "installed validator file differs"):
            continue_with(cutover_witness, **runtime)
        module.write_bytes(original)
        after = continue_with(cutover_witness, **runtime)
        self.assertEqual(after.deployment_id, activated["id"])
        self.assertEqual(after.authorization, before.authorization)

        # The fixture exercises the durable operator store and retained quorum
        # seals with device routes that are never contacted for public replay.
        role = self.root / identity
        routes = {family: {"public_key": key.public_key, "socket": str(self.root / f"device-{index}.sock"),
                           "uid": os.getuid()} for index, (family, key) in enumerate(self.keys[identity].items())}
        wallet.write_json(role / "signers-1.json", {"schema": DEVICE_REGISTRY, "keys": routes})
        for height in range(1, parent.height + 1):
            wallet.write_json(role / "seals" / f"{height:08d}.json", {"seal": read_seal(height), "source": "peer-sync"})
        fixture.include(transfer())

        def fetch(_, path):
            return next((seal for seal in fixture.seals if path == f"/certified/{seal['native_block']['body']['height']}"), None)

        def open_peer(continuation):
            return _OperatorPeer(identity, self.root, chain.genesis, self.crypto, SimpleNamespace(sealed={}),
                                 dict.fromkeys(self.validators), approval_keys=None, restart=None, fetch=fetch,
                                 activation=continuation.authorization, continuity=continuation, external_signing=True)

        with closing(open_peer(before)) as incumbent:
            self.assertTrue(incumbent.active)
            incumbent.poll()
            self.assertEqual(incumbent.ledger.tip, cutover.tip)
            self.assertFalse(incumbent.active)
            self.assertIsNotNone(incumbent.certified_frame(f"/certified/{cutover.height}"))
            incumbent.poll()
            self.assertEqual(incumbent.store.ledger.height, cutover.height)
        with self.assertRaisesRegex(ValueError, "witnessed deployment differs from the retained signer store"):
            open_peer(before)
        with closing(open_peer(after)) as successor_peer:
            self.assertTrue(successor_peer.active)
            self.assertEqual(successor_peer.ledger.tip, cutover.tip)
            successor_peer.poll()
            self.assertEqual(successor_peer.store.ledger.tip, fixture.ledger.tip)

    def test_a_fresh_quorum_cannot_change_the_pinned_constitution_or_supply(self):
        self.constitution.write_text("Different constitutional terms", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "genesis-pinned monetary terms"):
            self.check(self.chain, self.sign(self.chain, self.budget(self.chain)))
        self.constitution.write_text("Disposable reviewed monetary-constitution.md", encoding="utf-8")
        genesis = deepcopy(self.genesis)
        genesis["accounts"]["treasury"]["balance"] += 1
        genesis["accounts"]["founder"]["balance"] -= 1
        changed = self.build(genesis)
        with self.assertRaisesRegex(ValueError, "exact constitutional allocations"):
            self.check(changed, self.sign(changed, self.budget(changed)))

    def test_native_fee_floor_and_reserve_cannot_cover_an_unfunded_budget(self):
        cases = (
            ("uncovered validator operating cost", lambda doc: doc["steady_state"].update(gross_fee_floor_atoms="96")),
            ("funded by fees", lambda doc: doc["steady_state"]["operators"][self.validators[0]].update(reserve_cap_atoms="1")),
            ("finite opening network security reserve",
             lambda doc: doc["transition"][0]["operators"][self.validators[0]].update(reserve_cap_atoms=str(2 * 10**17))),
        )
        for failure, change in cases:
            with self.subTest(failure=failure), self.assertRaisesRegex(ValueError, failure):
                bad = self.budget(self.chain)
                change(bad)
                self.check(self.chain, self.sign(self.chain, bad))


class RosterBudgetTests(unittest.TestCase):
    def setUp(self):
        self.chain_id = codec.digest("roster-budget", "candidate")
        self.payees = {"seat-a": "payee-a", "seat-b": "payee-b"}
        self.genesis = {
            "validators": {"former-seat": {}},
            "validator_economics": {"share_bps": 2_500},
            "native_fees": {"transfer": 10},
            "founder_authority": {"allocation_accounts": {"network-security": "security"}},
        }
        self.state = {"accounts": {"security": {"balance": 100}, **{payee: {} for payee in self.payees.values()}}}
        mandate = reserve_mandates._record("network-security", "security", {
            "purpose": codec.digest("roster-budget", "support"), "recipients": list(self.payees.values()),
            "total_atoms": 60, "per_payment_atoms": 20, "from_height": 11, "through_height": 20,
        }, self.state, version=2, first_height=1)
        mandate["spent_atoms"] = 10
        self.state["founder_authority"] = {"reserve_mandates": {"security": mandate}, "suspended": False, "vetoes": {}}
        self.mandate = mandate
        self.budget = {
            "schema": sov_constitution.ROSTER_BUDGET, "chain_id": self.chain_id,
            "evidence": {name: codec.digest("roster-budget", name) for name in sov_constitution.EVIDENCE},
            "reserve_mandate": None, "transition": [], "steady_state": {
                "interval": "steady", "gross_fee_floor_atoms": "64",
                "operators": {seat: {"routine_cost_atoms": "6", "recovery_cost_atoms": "2", "reserve_cap_atoms": "0"}
                              for seat in self.payees},
            },
        }

    def verify(self, document):
        sov_constitution.verify_roster_budget(self.genesis, self.chain_id, self.state, self.payees, document, height=10)

    def with_support(self):
        budget = deepcopy(self.budget)
        budget["reserve_mandate"] = self.mandate["id"]
        budget["transition"] = [{
            "interval": "support", "gross_fee_floor_atoms": "0", "payment_height": 12,
            "operators": {seat: {"routine_cost_atoms": "8", "recovery_cost_atoms": "2", "reserve_cap_atoms": "10"}
                          for seat in self.payees},
        }]
        return budget

    def test_fee_only_coverage_uses_the_exact_new_roster(self):
        self.verify(self.budget)
        wrong_chain = {**self.budget, "chain_id": "different"}
        with self.assertRaisesRegex(ValueError, "pinned SOV chain"):
            self.verify(wrong_chain)
        self.budget["steady_state"]["gross_fee_floor_atoms"] = "63"
        with self.assertRaisesRegex(ValueError, "uncovered validator operating cost"):
            self.verify(self.budget)
        self.budget["steady_state"]["operators"]["former-seat"] = self.budget["steady_state"]["operators"].pop("seat-a")
        with self.assertRaisesRegex(ValueError, "validator budget roster"):
            self.verify(self.budget)

    def test_support_covers_principal_and_native_fees_without_spending(self):
        budget = self.with_support()
        original = deepcopy(self.state)
        self.verify(budget)
        self.assertEqual(self.state, original)
        budget["transition"][0]["operators"]["seat-a"]["reserve_cap_atoms"] = "11"
        with self.assertRaisesRegex(ValueError, "payment and fee exceed"):
            self.verify(budget)
        budget = self.with_support()
        budget["transition"].append({**budget["transition"][0], "interval": "later", "payment_height": 13})
        with self.assertRaisesRegex(ValueError, "payment and fee exceed"):
            self.verify(budget)
        self.state["accounts"]["security"]["balance"] = 39
        with self.assertRaisesRegex(ValueError, "current Network Security balance"):
            self.verify(self.with_support())

    def test_support_needs_the_current_mandate_window_and_eligible_payee(self):
        budget = self.with_support()
        budget["reserve_mandate"] = None
        with self.assertRaisesRegex(ValueError, "current Network Security mandate"):
            self.verify(budget)
        budget = self.with_support()
        budget["transition"][0]["payment_height"] = 10
        with self.assertRaisesRegex(ValueError, "support payment height"):
            self.verify(budget)
        budget["transition"][0]["payment_height"] = 21
        with self.assertRaisesRegex(ValueError, "outside its certified window"):
            self.verify(budget)
        self.payees["seat-b"] = "other-payee"
        with self.assertRaisesRegex(ValueError, "outside the signed reserve mandate"):
            self.verify(self.with_support())

    def test_support_respects_suspension_and_certified_payment_veto(self):
        authority = self.state["founder_authority"]
        authority["suspended"] = True
        with self.assertRaisesRegex(ValueError, "active Founder veto or suspension"):
            self.verify(self.with_support())
        authority["suspended"] = False
        veto = codec.digest("founder-institutional-effect-v1", {"category": "payment", "payee": "payee-b"})
        authority["vetoes"][veto] = codec.digest("roster-budget", "payment veto")
        with self.assertRaisesRegex(ValueError, "active Founder veto or suspension"):
            self.verify(self.with_support())


if __name__ == "__main__":
    unittest.main()
