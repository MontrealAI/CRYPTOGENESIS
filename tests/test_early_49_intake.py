"""Pre-link intake tests only. No worker, clock sample or network action."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import sys

BASE = Path(__file__).resolve().parents[1]/"scripts/scale_test/receipts/intake-49"
with patch.object(sys,"path",[str(BASE),*sys.path]):
    import review_hosts as check


def record(i):
    m = dict(whole_cpu_millicores=4000, duty_cpu_millicores=4100, peak_pss_kib=3000000,
             workspace_growth_bytes=5900000000, relay_peak_bps=3000, restore_ms=800,
             campaign_ms=7000, reserve_recovery_ms=61000, backup_bytes=450000000,
             sample_sha256=check.r.FP(["profile",i]))
    support = {k:dict(cpu_millicores=100,pss_kib=1000,workspace_bytes=size) for k,size in
               (("archive",950000000),("witness",1000000000),("relay",1000000))}
    h = dict(host_id=f"private-slot-{i}",pool_ids=[i],pool_count=2,operators_per_pool=49,
             run_id="test-only",existing_authorized=True,incremental_spend_cents=0,reserved=True,
             exclusive_journals=True,exclusive_signers=True,measured_at_ms=800,measurement_valid_until_ms=4000,
             reserved_from_ms=900,reserved_until_ms=72000,net_relay_bps=3000,measured_per_pool=m,
             available_cpu_millicores=6600,available_pss_kib=4197304,available_workspace_bytes=9009329600,
             support_reserve=support)
    h.update({k:check.r.FP([k,i]) for k in check.CUSTODY+check.AUTHORITY})
    return h


class EarlyReview(TestCase):
    def setUp(self):
        self.hosts = [record(0),record(1)]
        self.window = dict(network="TEST",profile=dict(members=49,pools=2),run_id="test-only",
                           valid_from_ms=1000,expires_ms=69000,verification_until_ms=72000)

    def review(self, now=950, pins=None):
        pins = pins if pins is not None else list(map(check.r.FP,self.hosts))
        result = check.review(self.hosts,self.window,pins,now)
        self.assertEqual((result["decision"],result["launch_authorized"],result["live_credit"]),("HOLD",False,0))
        for private in ["private-slot",self.window["run_id"],*filter(bool,pins)]:
            self.assertNotIn(private,json.dumps(result))
        return result

    def test_review_before_witness_and_links(self):
        self.assertTrue(self.review()["preliminary_checks_clear"])
        self.assertNotIn("intersite",self.window)

    def test_missing_partial_or_unpinned(self):
        pins = list(map(check.r.FP,self.hosts))
        self.assertFalse(self.review(pins=[None,pins[1]])["preliminary_checks_clear"])
        self.hosts.pop(0)
        result = self.review(pins=[None,pins[1]])
        self.assertTrue(result["owner_records"][0]["issues"])
        self.assertFalse(result["owner_records"][1]["issues"])
        self.assertFalse(result["preliminary_checks_clear"])
        self.hosts.clear()
        self.assertFalse(self.review(pins=[None,None])["preliminary_checks_clear"])

    def test_changed_record_and_swapped_pins(self):
        pins = list(map(check.r.FP,self.hosts))
        self.assertFalse(self.review(pins=pins[::-1])["preliminary_checks_clear"])
        self.hosts[0]["reserved_until_ms"] += 1
        self.assertFalse(self.review(pins=pins)["preliminary_checks_clear"])

    def test_setup_and_replay_not_just_run(self):
        self.hosts[0].update(reserved_from_ms=1001,reserved_until_ms=69000)
        self.assertEqual(self.review()["owner_records"][0]["minimum_shortfall"],
                         dict(late_start_ms=1,early_end_ms=3000))

    def test_exact_spare_deficits(self):
        h = self.hosts[1]
        h.update(available_cpu_millicores=6500,available_workspace_bytes=9009329599,
                 available_pss_kib=4197303,net_relay_bps=2700)
        self.assertEqual(self.review()["owner_records"][1]["minimum_shortfall"],
                         dict(cpu_millicores=100,pss_kib=1,workspace_bytes=1,relay_bps=300))

    def test_reserves_for_both_retained_archives(self):
        h = self.hosts[0]
        h["support_reserve"]["archive"]["workspace_bytes"] = 821831591
        h["support_reserve"]["witness"]["workspace_bytes"] = 801271363
        self.assertEqual(self.review()["owner_records"][0]["minimum_shortfall"],
                         dict(archive_reserve_bytes=1,witness_reserve_bytes=1))

    def test_cost_time_and_custody(self):
        for k,v in (("incremental_spend_cents",1),("exclusive_journals",False),("exclusive_signers",False),
                    ("run_id","different"),("operators_per_pool",100),("reserved",False),
                    ("measurement_valid_until_ms",1000),("measured_at_ms",960)):
            with self.subTest(field=k),patch.dict(self.hosts[1],{k:v}):
                self.assertFalse(self.review()["preliminary_checks_clear"])
        self.assertFalse(self.review(now=4000)["preliminary_checks_clear"])

    def test_allocations_must_be_independent(self):
        for key in ("host_id",*check.AUTHORITY,*check.CUSTODY):
            with self.subTest(field=key),patch.dict(self.hosts[0],{key:self.hosts[1][key]}):
                self.assertTrue(self.review()["pair_issues"])
        self.hosts[1]["operator_group_sha256"] = self.hosts[0]["administrator_sha256"]
        self.assertFalse(self.review()["preliminary_checks_clear"])
