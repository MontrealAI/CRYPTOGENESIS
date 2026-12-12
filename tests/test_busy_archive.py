"""A second calculation from public event records. Requires only the standard library."""
from collections import Counter
from csv import DictReader
from hashlib import sha256
from pathlib import Path
from statistics import median
from unittest import TestCase
from zipfile import ZipFile
import json


ARCHIVE = Path(__file__).resolve().parents[1] / "scripts/scale_test/receipts/busy192-sweep.zip"
PIN = "74c12c9b3db02c43b54bb858408e58f5135c45d325b7ab5123f7b10d6e910865"
NS = 10**9
END = 16 * NS


class MeasurementAudit(TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ARCHIVE) as z:
            cls.records = {key: z.read(key) for key in z.namelist()}
            cls.num_entries = len(z.namelist())
        cls.data = {key: json.loads(raw) for key, raw in cls.records.items() if key.endswith(".json")}
        cls.tables = {key[:-4]: list(DictReader(raw.decode().splitlines()))
                      for key, raw in cls.records.items() if key.endswith(".csv")}

    def equal_number(self, actual, expected):
        # Tables export six decimal places. Allow a second rounding for aggregate columns.
        self.assertAlmostEqual(float(actual), expected, delta=0.0000011)

    def test_digest_and_index(self):
        self.assertEqual(sha256(ARCHIVE.read_bytes()).hexdigest(), PIN)
        self.assertEqual(self.num_entries, len(self.records))
        actual = {key: sha256(raw).hexdigest() for key, raw in self.records.items() if key != "SHA256SUMS"}
        manifest = self.records["SHA256SUMS"].decode().splitlines()
        self.assertEqual(len(manifest), len(actual))
        self.assertEqual(actual, {line[66:]: line[:64] for line in manifest})

    def test_event_accounting(self):
        rows = {(x["layout"], x["mix"], x["seed"], float(x["offered_s"])): x
                for x in self.tables["windows"]}
        self.assertEqual(len(rows), len(self.tables["windows"]))
        arrivals, chains, cores = {}, set(), set()
        for layout in ("2x96", "3x64", "4x48"):
            n, m = map(int, layout.split("x"))
            p, o, r = [self.data[f"{layout}/{k}.json"] for k in ("plan", "opening", "receipt")]
            self.assertEqual(p["shape"], dict(committee=5, first_draw=5, founders=4,
                                              epochs=160, pools=n, members=m))
            self.assertFalse(p["smoke"] or r["live_credit"] or r["operators"] or r["qualification"])
            self.assertTrue(cores.isdisjoint(p["cores"]))
            cores.update(p["cores"])
            self.assertEqual((o["isolated"]["in_transit"], o["isolated"]["entitlements"]["pending"]),
                             (20*n, 2*n))
            self.assertEqual([o["opened"]["entitlements"][k] for k in ("settled", "refunded")], [n, n])
            self.assertEqual(len(o["duties"]), n)
            self.assertEqual(len({x["vote_digest"] for x in o["duties"]}), n)
            for x in o["duties"]:
                self.assertEqual((x["performed"], x["duties"], x["end"] - x["start"] + 1),
                                 (m, 1578, 316))
            ids = {x["chain_id"] for x in r["recovered"]["checkpoints"]}
            self.assertEqual(len(ids), n)
            self.assertTrue(chains.isdisjoint(ids))
            chains.update(ids)
            self.assertEqual(r["recovered"]["totals"], r["terminal"])
            self.assertEqual([r["terminal"][k] for k in ("supply", "spendable", "in_transit", "application_escrow")],
                             [120000, 120000, 0, 0])
            settled = n
            completed = late = cpu = 0
            for ix in range(1, r["windows"] + 1):
                w = self.data[f"{layout}/w{ix:03}.json"]
                q, mix, events = w["volume"], w["mix"], w["events"]
                share = {"local75": 1, "mixed": 2, "cross75": 3}[mix]
                pattern = tuple((a["kind"], a["due"]) for a in events)
                self.assertEqual(len(events), q)
                self.assertEqual(arrivals.setdefault((mix, w["seed"], q), pattern), pattern)
                self.assertEqual([a["due"] for a in events], [j*END//q for j in range(q)])
                row = rows.pop((layout, mix, w["seed"], q/16))
                delivered = Counter(x["kind"] for x in events if x["end"] <= END)
                paid = delivered.total()
                completed += paid
                late += q-paid
                cpu += w["cpu_ns"]
                self.assertEqual(sum(x["kind"] == "cross" for x in events), share*q//4)
                settled += share*(1 + q//4)  # includes four warmups
                self.assertEqual(settled, w["totals"]["entitlements"]["settled"])
                self.equal_number(row["closed_s"], paid/16)
                self.equal_number(row["late"], q-paid)
                for key, amount in (("service", paid), ("local", delivered["local"]), ("cross", delivered["cross"])):
                    self.equal_number(row[key+"_per_cpu_h"], amount*3600*NS/w["cpu_ns"])
                self.equal_number(row["proof_bytes_per_drained"], sum(x["relay_bytes"] for x in events)/q)
                self.equal_number(row["disk_growth_bytes"], w["proof_growth"])
                times = sorted(dt for a in events for dt in a["finality"])
                cross = sorted(a["end"] - a["due"] for a in events if a["kind"] == "cross")
                for kind, durations in (("cross", cross), ("finality", times)):
                    for pc in (95, 99):
                        self.equal_number(row[f"{kind}_p{pc}_ms"], durations[(len(durations)*pc-1)//100] / 10**6)
                pending = {sec: sum(a["due"] < sec*NS < a["end"] for a in events) for sec in (4, 8, 12, 16)}
                for sec, amount in pending.items():
                    self.equal_number(row[f"backlog_{sec}"], amount)
                ok = (w["cpu_ns"] <= END and pending[16] <= 1 and not 0 < pending[8] < pending[16]
                      and times[(len(times)*99-1)//100] <= 750000000 and cross[(len(cross)*99-1)//100] <= 2*NS)
                self.assertEqual(w["ok"], ok)
                self.assertEqual(str(ok), row["passed"])
            self.assertEqual(settled, r["terminal"]["entitlements"]["settled"])
            total, = [t for t in self.tables["campaigns"] if t["layout"] == layout]
            self.equal_number(total["paid"], completed)
            self.equal_number(total["late"], late)
            self.equal_number(total["timed_cpu_s"], cpu/NS)
            self.equal_number(total["campaign_per_cpu_h"], completed*3600*NS/r["cpu_ns"])
            self.equal_number(total["recovery_s"], r["recovery_ns"]/NS)
        self.assertFalse(rows)

    def test_repeats_and_limits(self):
        self.assertEqual(len(self.tables["frontier"]), 9)
        for item in self.tables["steps"]:
            rows = [w for w in self.tables["windows"]
                    if all(w[k] == item[k] for k in ("layout", "mix", "offered_s"))]
            self.assertEqual(sorted(w["seed"] for w in rows), ["busy192-v1-"+k for k in "DEF"])
            self.equal_number(item["passed"], sum(w["passed"] == "True" for w in rows))
            for field, value in item.items():
                key, _, agg = field.rpartition("_")
                fn = {"median": median, "min": min, "max": max}.get(agg)
                if fn:
                    self.equal_number(value, fn([float(x[key]) for x in rows]))
        for item in self.tables["frontier"]:
            steps = [a for a in self.tables["steps"]
                     if a["layout"] == item["layout"] and a["mix"] == item["mix"]]
            limit = min((float(a["offered_s"]) for a in steps if int(a["passed"]) < 3), default=float("inf"))
            eligible = [float(a["offered_s"]) for a in steps if float(a["offered_s"]) < limit]
            high = max(eligible, default=0)
            self.equal_number(item["max_passing_offer_s"] or 0, high)
            self.equal_number(item["next_fail_s"] or "inf", limit)
            if high:
                selected, = [a for a in steps if float(a["offered_s"]) == high]
                self.equal_number(item["median_closed_s"], float(selected["closed_s_median"]))
                self.equal_number(item["median_service_per_cpu_h"], float(selected["service_per_cpu_h_median"]))
