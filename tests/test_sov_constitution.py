"""Native founding authority tests with disposable keys and reviewed-budget fixtures."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import (
    codec, financial_gate, founder_authority, founder_continuity, ledger, monetary_activity,
    pre_genesis_continuity, reserve_mandates, sov_constitution, wallet,
)
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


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

    def test_first_start_requires_authenticated_active_continuity_and_a_separate_signature(self):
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


if __name__ == "__main__":
    unittest.main()
