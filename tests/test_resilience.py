"""Check correlated failure, cash conservation and evidence scope."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError
from qualification import resilience
from qualification.resilience_review import render_resilience


DOCS = Path(__file__).resolve().parents[1] / "docs"
REGISTER = DOCS / "sovereign-resilience-register.json"
DEPENDENCIES = DOCS / "sovereign-continuity-dependencies.json"


class ResilienceTests(TestCase):
    def setUp(self):
        self.pin = digest(resilience.SCHEMA, loads(REGISTER.read_bytes()))
        self.register, self.order = resilience.load_register(REGISTER, DEPENDENCIES, self.pin)
        self.report = resilience.assess(self.register, self.order, self.pin)

    def test_correlated_failure_propagates_to_obligations(self):
        results = self.report["scenarios"]
        self.assertEqual(results["machine-loss"]["capacity"]["validators"], 3)
        self.assertEqual(results["machine-loss"]["services"]["finality"]["mode"], "degraded")
        shared = results["regional-interruption"]
        self.assertEqual(shared["capacity"]["validators"], 2)
        self.assertEqual(shared["services"]["finality"]["mode"], "safely-suspended")
        self.assertEqual(shared["services"]["obligations"]["upstream_affected"],
                         {"finality": "safely-suspended"})
        simultaneous = results["provider-and-recovery-loss"]
        self.assertEqual(simultaneous["capacity"]["checkpoints"], 0)
        self.assertEqual(simultaneous["services"]["task-control"]["mode"], "safely-suspended")
        self.assertIn("archive-and-observer-loss", simultaneous["at_risk"])

    def test_protected_authority_and_optional_inference_are_independent_of_finality(self):
        results = self.report["scenarios"]
        founder = results["founder-access-loss"]["services"]
        self.assertEqual(founder["authority"]["mode"], "safely-suspended")
        self.assertEqual(founder["institutional-custody"]["mode"], "safely-suspended")
        self.assertEqual(founder["finality"]["mode"], "normal")
        self.assertEqual(founder["obligations"]["mode"], "normal")
        inference = results["ai-provider-withdrawal"]["services"]
        self.assertEqual(inference["ai-assistance"]["mode"], "safely-suspended")
        self.assertEqual(inference["task-control"]["mode"], "normal")
        self.assertEqual(inference["finality"]["mode"], "normal")
        trust = results["crypto-trust-hold"]
        self.assertEqual(trust["capacity"]["validators"], 4)
        self.assertEqual(trust["services"]["finality"]["mode"], "safely-suspended")
        self.assertTrue(trust["services"]["finality"]["trust_withheld"])

    def test_cash_stress_excludes_protected_principal_and_future_receipts(self):
        results = self.report["scenarios"]
        self.assertEqual(results["baseline"]["funding"]["full_months_covered"], 6)
        self.assertEqual(results["no-fees-or-conversion"]["funding"]["full_months_covered"], 2)
        case = results["reserve-depletion-and-combined-disruption"]
        self.assertTrue(case["services"]["funded-operation"]["cash_below_minimum"])
        self.assertEqual(case["services"]["funded-operation"]["mode"], "safely-suspended")
        result = case["funding"]
        self.assertEqual(result["remaining_cad_cents"], 0)
        self.assertEqual(result["immediate_shortfall_cad_cents"], 200_000)
        self.assertEqual(result["full_months_covered"], 0)
        cash = dict(cash=100, protected_cash=100, due_at_start=0, monthly_income=10, monthly_cost=10)
        self.assertIsNone(resilience.cash_stress(cash)["full_months_covered"])
        self.assertEqual(resilience.cash_stress({**cash, "due_at_start": 1})["full_months_covered"], 0)

    def test_register_dependencies_pins_and_invalid_inputs(self):
        with self.assertRaisesRegex(LedgerError, "retained TEST pin"):
            resilience.load_register(REGISTER, DEPENDENCIES, "incorrect")
        with TemporaryDirectory() as temporary:
            shadow = Path(temporary) / "register.json"
            dependencies = loads(DEPENDENCIES.read_bytes())
            shadow.write_bytes(canonical({**dependencies, "scope": "different scope"}))
            with self.assertRaisesRegex(LedgerError, "continuity dependencies"):
                resilience.load_register(REGISTER, shadow, self.pin)
            edits = [
                ("cycle", lambda data: data["services"]["finality"]["upstream"].append("obligations")),
                ("shortfall", lambda data: data["scenarios"]["baseline"]["cad_cents"].update(protected_cash=10**8)),
                ("unknown reference", lambda data: data["scenarios"]["baseline"].update(failed_domains=["unknown"])),
                ("RTO", lambda data: data["services"]["finality"].update(rto_seconds=10**7)),
            ]
            for name, edit in edits:
                with self.subTest(name=name):
                    changed = deepcopy(self.register)
                    edit(changed)
                    shadow.write_bytes(canonical(changed))
                    with self.assertRaises(LedgerError):
                        resilience.load_register(shadow, DEPENDENCIES, digest(resilience.SCHEMA, changed))

    def test_readback_keeps_observations_unavailable_and_escapes_labels(self):
        self.assertIsNone(self.report["operating_mode"])
        self.assertTrue(all(value is None for value in self.report["observations"].values()))
        self.assertNotIn("capacity-expansion", self.report["genesis_findings"])
        self.assertIn("Live evidence unavailable", render_resilience(self.register, self.report, "en"))
        french = render_resilience(self.register, self.report, "fr")
        self.assertIn("Preuve en direct indisponible", french)
        self.assertIn("Autorité du Fondateur", french)
        report = {**self.report, "register_pin": "<script>"}
        self.assertIn("&lt;script&gt;", render_resilience(self.register, report, "en"))
