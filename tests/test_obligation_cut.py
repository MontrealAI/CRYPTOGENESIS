"""No operator, booking, network or qualification. Receipt and refusal tests."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]/"scripts/scale_test/receipts/obligations-49"
with patch.object(sys,"path",[str(BASE),*sys.path]):
    import obligations as proof
    import witness_cut as witness

fp = proof.FP


def report(i):
    return json.loads((BASE/f"delayed-{i}.json").read_bytes())


class Funding(TestCase):
    def test_both_directions_match(self):
        left,right=report(0),report(1)
        for key in ("cut","cut_sha256","terminal","traces","archive_sha256"):
            self.assertEqual(left[key],right[key])
        for i,r in enumerate((left,right)):
            self.assertEqual(r["signed_seals"],840)
            self.assertTrue(r["fixture"])
            self.assertEqual((r["operators_started"],r["live_credit"],r["stage_pass"]),(0,0,False))
            self.assertEqual(r["cut_sha256"],fp(r["cut"]))
            self.assertEqual([c["height"] for c in r["cut"]["checkpoints"]],[415,415])
            self.assertEqual(r["terminal"],[p["checkpoint"] for p in proof.RULES["retained"]])
            self.assertEqual(r["archive_sha256"],[p["pin"]["archive_sha256"] for p in proof.RULES["retained"]])
            self.assertEqual(len(r["traces"]),4)
            refused=r["withheld_proof_refusals"]
            self.assertEqual([(x["slot"],x["height"],x["unchanged_height"]) for x in refused],
                             [(1-i,419,418),(1-i,420,419)])
            self.assertTrue(all(x["state_unchanged"] for x in refused))
            self.assertEqual({x["block_sha256"] for x in refused},
                             {t["closure"]["block_sha256"] for t in r["traces"].values() if t["closure"]["slot"]!=i})
            self.assertEqual(len({x["block_sha256"] for x in r["repeated_block_refusals"]}),8)
            self.assertTrue(all(x["state_unchanged"] for x in r["repeated_block_refusals"]))

    def test_settlement_and_refund_are_separate(self):
        data=report(0)
        for item in data["cut"]["obligations"]:
            trace=data["traces"][item["entitlement_sha256"]]
            self.assertEqual(trace["decision"]["slot"],item["destination"])
            self.assertEqual(trace["closure"]["slot"],item["origin"])
            self.assertEqual(trace["closure"]["source_height"],trace["decision"]["height"])
            self.assertEqual(trace["decision"]["source_height"],91)
            self.assertEqual((trace["decision"]["action"],trace["closure"]["action"]),
                             {17:("domain_claim","domain_settle"),3:("domain_cancel","domain_refund")}[item["amount"]])

    def test_conservation_at_all_cuts(self):
        for i in (0,1):
            cuts=report(i)["cuts"]
            for phase,held in (("pending",40),("healthy_exit",40),(f"waiting_for_slot_{i}",23),
                               ("decisions",6),("terminal",0)):
                t=cuts[phase]["totals"]
                self.assertEqual((t["supply"],t["application_escrow"],t["in_transit"],t["spendable"]),
                                 (2000,0,held,2000-held))
            self.assertEqual(cuts["healthy_exit"]["totals"]["entitlements"]["pending"],4)
            self.assertEqual(cuts["terminal"]["totals"]["entitlements"],
                             dict(settled=2,refunded=2,claimed=0,cancelled=0,pending=0))


class Admission(TestCase):
    def setUp(self):
        self.plan=dict(valid_from_ms=1,expires_ms=90000,verification_until_ms=110000,clock_uncertainty_ms=3)
        hosts=[dict(site=fp(["site",i]),reservation=fp(["allocation",i]),storage=fp(["disk",i])) for i in (0,1)]
        self.pin=fp("admission")
        shared={k+"_sha256":fp(k) for k in ("route","survivor","failed_provider","outside_clock")}
        pin=proof.RULES["retained"][0]["pin"]
        s=dict(shared,admission_sha256=self.pin, receiver_reservation_sha256=hosts[1]["reservation"],
               receiver_storage_sha256=hosts[1]["storage"],failed_site_sha256=hosts[0]["site"],
               clock_site_sha256=hosts[1]["site"],provider_site_sha256=fp("separate"),
               backup_storage_sha256=fp("remote"),direct_intersite_read=True,no_failed_site_dependency=True,
               fresh_caches=True,source_read_verified=True,clock_continuity_verified=True,
               archive_sha256=pin["archive_sha256"],verified_bytes=pin["archive_bytes"],available_through_ms=110000,
               measured_ms=5,source_read_us=500000,direct_transfer_us=1000000,rtt_us=[140,160,120])
        for k in ("network_observation","backup_read","clock_observation","custody_receipt"):
            s[k+"_sha256"]=fp(k)
        receipt=dict(shared,reader_complete=True,stage_pass=False,live_credit=0,start_ms=50,
                     finish_ms=30050,elapsed_ns=30_000_000_000,archive_sha256=pin["archive_sha256"],
                     received_bytes=pin["archive_bytes"])
        self.approval=dict(admission=dict(shared,hosts=hosts,admission_sha256=self.pin),
                           surviving_route=s,preflight=receipt,decision="PASS",approved_ms=30055)

    def check(self):
        return witness.route_receipt(self.approval,self.plan,self.pin)

    def test_direct_read(self):
        row=self.check()
        self.assertEqual((row["p50_rtt_us"],row["p95_rtt_us"]),(140,160))
        self.assertEqual(row["source_read_Bps"],743663184)
        self.assertEqual(row["direct_payload_bps"],2974652736)

    def test_reject_failed_site_dependency_and_wrong_route(self):
        sample=self.approval["surviving_route"]
        for k,v in (("provider_site_sha256",sample["failed_site_sha256"]),
                    ("clock_site_sha256",sample["failed_site_sha256"]),
                    ("backup_storage_sha256",sample["receiver_storage_sha256"]),
                    ("survivor_sha256",sample["failed_provider_sha256"]),
                    ("no_failed_site_dependency",False),("direct_intersite_read",False),
                    ("verified_bytes",1),("source_read_us",0),("rtt_us",[]),("rtt_us",[True]),
                    ("available_through_ms",109999),("measured_ms",51),("fresh_caches",False),
                    ("archive_sha256",fp("different")),("clock_continuity_verified",False)):
            with self.subTest(k=k),patch.dict(sample,{k:v}),self.assertRaises(ValueError):
                self.check()
        with patch.dict(self.approval["preflight"],elapsed_ns=30_000_000_001),self.assertRaises(ValueError):
            self.check()

    def test_signed_vector_and_booking_order(self):
        cut=report(0)["cut"]
        commit=dict(manifest_sha256=fp("manifest"),route_preflight_sha256=fp("approval"),
                    route_receipt_sha256=fp("sample"),cut=cut)
        order=dict(authorization_sha256=fp("order"),test_only=True,failed_slot=0,
                   route_preflight_sha256=fp("approval"),booked_ms=30062)
        arm=dict(outage_order=order,trial="site-loss",funded_cut_sha256=fp(commit),
                 admitted_schedule_sha256=fp("manifest"),route_preflight_sha256=fp("approval"),
                 route_receipt_sha256=fp("sample"),checkpoint=cut["checkpoints"][0],armed_ms=40000)
        witness.check_arm(commit,arm,self.plan,30055)
        for obj,k,v in ((order,"booked_ms",30061),(order,"test_only",False),(order,"failed_slot",1),
                        (arm,"route_receipt_sha256",fp("substitution")),(arm,"checkpoint",cut["checkpoints"][1])):
            with self.subTest(k=k),patch.dict(obj,{k:v}),self.assertRaises(ValueError):
                witness.check_arm(commit,arm,self.plan,30055)
        for field in ("checkpoints","obligations"):
            changed=deepcopy(commit)
            changed["cut"][field].reverse()
            with self.assertRaises(ValueError):
                witness.check_arm(changed,arm,self.plan,30055)
