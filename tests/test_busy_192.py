"""Adverse controls for the offline TEST screen. No operator or host admission."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import busy_plan as plan
import busy_report as report

S=plan.S


def synthetic(n=2,mix="mixed",volume=16,seed=plan.SEEDS[0]):
    stream=plan.offers(n,mix,volume,seed)
    events=[]
    for i,(kind,source) in enumerate(stream):
        t=i*16*S//volume
        events.append(dict(kind=kind,source=source,due=t,begin=t,end=t+S//5,finality=[S//20]*(3 if kind=="cross" else 1),
                           cpu_ns=S//6,relay_bytes=10))
    return dict(peak_rss_kib=1,proof_growth=16,cpu_ns=volume*(S//6)+S//4,wall_ns=16*S+S//2,mix=mix,seed=seed,
                volume=volume,events=events,ok=True,late=0,mid=0,reasons=[])


class BusyChecks(TestCase):
    def test_fixed_population_and_levels(self):
        self.assertEqual([n*m for n,m in plan.CASES],[192]*3)
        jobs=list(plan.tasks())
        self.assertEqual((len(jobs),len(set(jobs)),sum(j[1] for j in jobs)),(45,45,1164))
        self.assertEqual(set(16*x for x in [1,1.25,1.5,1.75,2]),set(plan.STEPS[1]))

    def test_identical_mix_and_even_class_placement(self):
        for mix,volume,seed in plan.tasks():
            base=None
            for n,m in plan.CASES:
                seq=plan.offers(n,mix,volume,seed)
                kinds=[x[0] for x in seq]
                if base is not None:
                    self.assertEqual(base,kinds)
                base=kinds
                self.assertEqual(kinds.count("cross")*4,(plan.MIX.index(mix)+1)*volume)
                for k in ("local","cross"):
                    counts=[seq.count((k,i)) for i in range(n)]
                    self.assertLessEqual(max(counts)-min(counts),1)

    def test_no_earlier_seed_or_altered_size(self):
        with self.assertRaises(ValueError):
            plan.offers(2,"mixed",16,"joint184-v1-A")
        with self.assertRaises(ValueError):
            plan.offers(2,"mixed",17,plan.SEEDS[0])

    def test_count_late_without_credit_and_charge_drain(self):
        w=synthetic()
        w["events"][-1]["end"]=16*S+1
        w.update(plan.score(w))
        r=report.metric(w,2,96)
        self.assertTrue(r["passed"])
        self.assertEqual((r["closed"],r["late"],r["closed_s"]),(15,1,15/16))
        self.assertAlmostEqual(r["service_per_cpu_h"],15*3600*S/w["cpu_ns"])
        self.assertAlmostEqual(r["local_per_cpu_h"]+r["cross_per_cpu_h"],r["service_per_cpu_h"])
        self.assertEqual(r["live_credit"],0)
        self.assertIsNone(r["wan_bytes"])

    def test_cutoff_inclusive(self):
        w=synthetic()
        w["events"][-1]["end"]=16*S
        self.assertEqual(report.metric(w,2,96)["closed"],16)

    def test_no_early_or_duplicate_event(self):
        for key,bad in dict(begin=0,end=1,due=0,source=5,cpu_ns=0,relay_bytes=0,finality=[]).items():
            w=synthetic()
            w["events"][5][key]=bad
            with self.subTest(key=key),self.assertRaises(ValueError):
                report.metric(w,2,96)

    def test_intermediate_legs_cannot_count(self):
        w=synthetic()
        next(e for e in w["events"] if e["kind"]=="cross")["finality"].pop()
        with self.assertRaises(ValueError):
            report.metric(w,2,96)

    def test_cpu_pressure_rejects_even_with_zero_late(self):
        w=synthetic()
        w["cpu_ns"]=16*S+1
        self.assertEqual(plan.score(w)["reasons"],["CPU"])
        with self.assertRaises(ValueError):
            report.metric(w,2,96)
        w.update(plan.score(w))
        self.assertFalse(report.metric(w,2,96)["passed"])

    def test_tail_limits_and_backlog(self):
        w=synthetic()
        final=next(e for e in w["events"] if e["kind"]=="cross")
        final["finality"][0]=750000001
        final["end"]=final["due"]+2*S+1
        self.assertTrue({"finality","cross"}<=set(plan.score(w)["reasons"]))
        w=synthetic()
        for j in (7,14,15):
            w["events"][j]["end"]+=2*S
        self.assertTrue({"growth","backlog"}<=set(plan.score(w)["reasons"]))

    def test_rejected_step_breaks_frontier(self):
        g=[dict(layout="2x96",mix="mixed",offered_s=i,passed=passes,closed_s_median=i,
                service_per_cpu_h_median=100,limits="CPU") for i,passes in [(1,3),(1.25,2),(1.5,3)]]
        item=next(x for x in report.frontier(g) if x["layout"]=="2x96" and x["mix"]=="mixed")
        self.assertEqual((item["max_passing_offer_s"],item["next_fail_s"]),(1,1.25))

    def test_exhaustion_and_lower_extensions(self):
        w=[synthetic(2,*job) for job in plan.tasks()]
        for e in w:
            if e["volume"]==16:
                e["cpu_ns"]=17*S
        extension=plan.extra(w)
        for mix,volume in extension:
            for seed in plan.SEEDS:
                row=synthetic(2,mix,volume,seed)
                if volume>=40:
                    row["cpu_ns"]=17*S
                w.append(row)
        report.check_sequence(w)
        with self.assertRaises(ValueError):
            report.check_sequence(w[:-1])
        w[0]=deepcopy(w[1])
        with self.assertRaises(ValueError):
            report.check_sequence(w)

    def test_reconciliation_requires_exact_refund(self):
        total=dict(domains=2,spendable=120000,in_transit=0,supply=120000,application_escrow=0,
                   entitlements=dict(pending=0,claimed=0,cancelled=0,settled=2,refunded=2))
        report.check_supply(total,2,2)
        for key in total["entitlements"]:
            row=deepcopy(total)
            row["entitlements"][key]+=1
            with self.assertRaises(ValueError):
                report.check_supply(row,2,2)

    def test_coverage_and_no_cross_chain_swap(self):
        chain="ab"*48+":"+"cd"*48
        pkt=dict(chain_id=chain,height=600,state_root=chain,tip=chain)
        for records, heights,ids in (([pkt,pkt],[600,600],None),([pkt],[599],None),([pkt],[600],["x"])):
            with self.assertRaises(ValueError):
                report.check_heights(records,heights,ids)


class AdverseArchiveChecks(TestCase):
    """Rebind the packet after mutations so the semantic checks have to reject it."""

    @classmethod
    def setUpClass(cls):
        from zipfile import ZipFile
        cls.path = Path(__file__).resolve().parents[1] / "scripts/scale_test/receipts/busy192-sweep.zip"
        with ZipFile(cls.path) as z:
            cls.packet = {k.split("/")[1]: z.read(k) for k in z.namelist() if k.startswith("2x96/")}

    def change(self, name, path, value):
        packet = self.packet.copy()
        record = target = report.read(packet[name])
        for k in path[:-1]:
            target = target[k]
        target[path[-1]] = value
        packet[name] = report.b.encode(record)
        receipt = report.read(packet["receipt.json"])
        receipt["evidence_sha256"] = report.b.pin({
            k: report.sha256(v).hexdigest() for k, v in packet.items() if k != "receipt.json"
        })
        packet["receipt.json"] = report.b.encode(receipt)
        with self.assertRaises(ValueError):
            report.audit(2, 96, packet)

    def test_unbound_or_wrong_external_hash(self):
        with self.assertRaises(ValueError):
            report.check(self.path, "0"*64)
        packet = self.packet.copy()
        packet["w001.json"] = self.packet["w002.json"]
        with self.assertRaisesRegex(ValueError, "unbound receipt"):
            report.audit(2, 96, packet)

    def test_unmatched_plan(self):
        for key, value in (("wheel", "0"*64), ("seeds", ["D"]), ("supply", 1), ("smoke", True),
                           ("scope", "live"), ("measured_core", 44), ("steps", [[16]])):
            with self.subTest(key=key):
                self.change("plan.json", [key], value)

    def test_missing_or_duplicated_duties(self):
        for key in ("performed", "duties", "start", "end", "included"):
            with self.subTest(key=key):
                self.change("opening.json", ["duties", 0, key], 0)
        seen = report.read(self.packet["opening.json"])["duties"][1]["vote_digest"]
        self.change("opening.json", ["duties", 0, "vote_digest"], seen)
        self.change("opening.json", ["duplicates", 0], [])

    def test_missing_refund_or_early_claim(self):
        self.change("opening.json", ["isolated", "in_transit"], 0)
        self.change("opening.json", ["opened", "entitlements", "refunded"], 0)
        self.change("w001.json", ["totals", "entitlements", "settled"], 0)

    def test_unsupported_credit_and_incomplete_recovery(self):
        for path, value in ((["qualification"], True), (["operators"], 192), (["live_credit"], 192),
                            (["recovered", "totals", "spendable"], 0), (["recovered", "checkpoints", 0, "height"], 1),
                            (["exits", 0, "tip"], "0"*96 + ":" + "0"*96), (["exits", 1, "role"], "p0-s1"),
                            (["cpu_ns"], 1), (["disk_bytes"], 1), (["blocks"], 1)):
            with self.subTest(path=path):
                self.change("receipt.json", path, value)

    def test_late_work_or_checkpoint_removed(self):
        self.change("w001.json", ["late"], -1)
        self.change("w001.json", ["events", -1, "end"], 0)
        self.change("w002.json", ["checkpoints", 0, "chain_id"], "0"*96 + ":" + "0"*96)
        self.change("w002.json", ["checkpoints", 1, "height"], 1)
