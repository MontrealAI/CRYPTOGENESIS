"""Check preparation record structure and literal consistency, not operational authority."""
from copy import deepcopy
import json
from pathlib import Path
import re
import unittest

from cryptogenesis import sov_constitution

ROOT = Path(__file__).resolve().parents[1]
STATUS_GROUPS = {
    "software-only": {"software-distribution", "wallet-and-public-data"},
    "founding-review-required": {
        "native-transfers-and-fees", "opening-allocations", "validators-and-compensation",
        "opening-allocation-custody", "public-opening-transport-and-readback",
    },
    "separate-admission": {
        "optional-routing-and-customer-services", "exchange-and-bridges",
        "compute-commerce-and-escrow", "programmable-and-financial-products",
        "third-party-custody-and-later-reserve-programs", "community-recognition",
    },
}


def verify_preparation(record):
    """This assertion checks a public preparation record, not actual legal admission."""
    if (set(record) != {"schema", "assessment", "authorization", "technical_baseline",
                       "monetary_design", "features"}
            or record["schema"] != "sovereign.launch-scope-review.v1"
            or record["assessment"] != "unreviewed" or record["authorization"] is not False
            or not re.fullmatch(r"[a-f0-9]{40}", record["technical_baseline"])):
        raise ValueError("not an unreviewed preparation record")
    expected = {
        "symbol": "SOV", "decimals": sov_constitution.DECIMALS,
        "opening_atoms": str(sov_constitution.OPENING_ATOMS),
        "post_genesis_issuance_atoms": "0",
        "allocation_basis_points": dict(sov_constitution.ALLOCATION_BPS),
    }
    if record["monetary_design"] != expected:
        raise ValueError("monetary design differs from constitutional parameters")
    groups = {status: set() for status in STATUS_GROUPS}
    seen = set()
    for row in record["features"]:
        if (set(row) != {"id", "status", "control", "scope", "review"}
                or not all(isinstance(value, str) and value.strip() for value in row.values())
                or row["status"] not in groups or row["id"] in seen):
            raise ValueError("invalid, ambiguous, or duplicate feature")
        seen.add(row["id"])
        groups[row["status"]].add(row["id"])
    if groups != STATUS_GROUPS:
        raise ValueError("a feature was omitted or its review scope changed")


class LaunchScopeReviewTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "docs/launch-scope-review.json").read_text(encoding="utf-8"))

    def test_canonical_draft_uses_exact_constitutional_parameters(self):
        verify_preparation(self.record)
        self.assertEqual(sum(self.record["monetary_design"]["allocation_basis_points"].values()), 10_000)

    def test_review_record_cannot_self_authorize(self):
        for field, replacement in (("authorization", True), ("authorization", 0),
                                   ("assessment", "approved")):
            with self.subTest(field=field, value=replacement):
                record = deepcopy(self.record)
                record[field] = replacement
                with self.assertRaises(ValueError):
                    verify_preparation(record)

    def test_rejects_supply_precision_and_allocation_drift(self):
        for field, value in (("opening_atoms", "1"), ("decimals", 8),
                             ("post_genesis_issuance_atoms", "1"), ("allocation_basis_points", {})):
            with self.subTest(field=field):
                record = deepcopy(self.record)
                record["monetary_design"][field] = value
                with self.assertRaises(ValueError):
                    verify_preparation(record)

    def test_rejects_missing_duplicated_or_promoted_features(self):
        for mode in ("missing", "duplicate", "promote"):
            with self.subTest(mode=mode):
                record = deepcopy(self.record)
                features = record["features"]
                if mode == "missing":
                    features.pop()
                elif mode == "duplicate":
                    features.append(features[-1])
                else:
                    features[-1]["status"] = "software-only"
                with self.assertRaises(ValueError):
                    verify_preparation(record)
