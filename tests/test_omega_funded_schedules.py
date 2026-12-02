from importlib.util import find_spec
import sys
import unittest

from cryptogenesis.codec import digest
from sovereign_compute import native_sdk, omega_arrangements, omega_assets
from tests import test_omega_commerce


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Linux worker is required")
class OmegaFundedSchedulesTest(unittest.TestCase):
    setUpClass = classmethod(test_omega_commerce.OmegaCommerceTest.setUpClass.__func__)
    setUp = test_omega_commerce.OmegaCommerceTest.setUp
    certify = test_omega_commerce.OmegaCommerceTest.certify
    sign = test_omega_commerce.OmegaCommerceTest.sign
    send = test_omega_commerce.OmegaCommerceTest.send
    register = test_omega_commerce.OmegaCommerceTest.register
    balance = test_omega_commerce.OmegaCommerceTest.balance

    def test_funded_meter_checks_scope_duplicate_and_reviewed_settlement(self):
        spec = digest("metered-source", "initial computer qualification")
        claim = {"job": "meter-qualify", "spec": spec, "evidence": digest("receipt", "checked original work")}
        commission = {"job": claim["job"], "spec": spec, "worker": "worker", "reviewer": "reviewer",
                      "arbiter": "arbiter", "amount": 13, "expires": 50}

        def post(actor, action, data):
            self.certify(native_sdk.proposal(self.chain, actor, action, data))

        def resolve(evidence, *, sponsor, operator):
            approved = {**evidence, "verdict": digest("meter-review", evidence)}
            post(operator, "job_submit", evidence)
            post("reviewer", "job_review", {**approved, "approve": True})
            post(sponsor, "job_accept", approved)
            post(operator, "job_settle", {"job": evidence["job"]})

        post("member", "job_commission", commission)
        resolve(claim, sponsor="member", operator="worker")
        self.document["qualification"] = claim
        self.register()
        asset = {"contract": 1, "description": self.document}
        view = omega_assets.inspect(self.chain, 1, self.document, account="member")
        height = self.chain.height
        schedule = {"schema": omega_arrangements.SCHEDULE, "id": "audit-windows", "kind": "metered-operation",
                    "asset": view["id"], "description": view["commitment"], "sponsor": "worker",
                    "worker": "member", "reviewer": "reviewer", "arbiter": "arbiter", "price": 7, "cap": 21,
                    "periods": [{"start": height + 2, "end": height + 4, "expires": height + 13, "units": 1, "acceptance": spec},
                                {"start": height + 5, "end": height + 8, "expires": height + 17, "units": 2, "acceptance": spec}]}
        with self.assertRaisesRegex(ValueError, "ceiling"):
            omega_arrangements.fund_schedule(self.chain, {**schedule, "cap": 20}, asset)
        with self.assertRaisesRegex(ValueError, "reviewed work units"):
            omega_arrangements.fund_schedule(self.chain, {**schedule, "kind": "subscription"}, asset)
        funding = omega_arrangements.fund_schedule(self.chain, schedule, asset)
        self.assertEqual(funding["funded_test_units"], 21)
        self.certify(funding["proposal"])
        self.send("member", "operate", capability=1)
        identity = next(k for k, v in self.chain.state["compute"]["receipts"].items() if v["height"] == self.chain.height)
        with self.assertRaisesRegex(ValueError, "distinct"):
            omega_arrangements.native_usage(self.chain, schedule, asset, 1, [identity, identity])
        evidence = omega_arrangements.native_usage(self.chain, schedule, asset, 0, [identity])
        resolve(evidence, sponsor="worker", operator="member")
        record = self.chain.state["compute"]["jobs"][evidence["job"]]
        self.assertEqual((record["status"], record["amount"], record["escrow"]), ("settled", 7, 0))
        with self.assertRaisesRegex(ValueError, "reviewable"):
            omega_arrangements.native_usage(self.chain, schedule, asset, 0, [identity])
