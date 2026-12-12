"""Offline boundary tests and corruption controls only. No launch or scale credit."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import exact_ladder as exact
import exact_io as local
import host_ladder
import successor_capacity as sc
from cryptogenesis import codec, native_committee_handoff as election
from qualification import committee_evidence as report, committee_rotation_campaign as campaign
from tests.test_committee_evidence import vector
from tests.test_host_ladder import envelope, structure, receipt_bridge


def proposal(n=256):
    prev = 250 if n == 256 else n//2
    prior = dict(exact.FIRST,n=prev,inventory_pin="a"*64,verified_pin="b"*64)
    req = dict(target=n,policy=deepcopy(exact.POLICY),previous=prior)
    projection = sc.project(prev,dict(shared_pool_bytes=600000000,peak_workspace_growth_bytes=12<<30,
                                      peak_pss_kib=8000000,cpu_seconds=9000),3000,800000000,650000000)
    projection.update(prior=prior.copy())
    h = dict(envelope()["host"],sampled_at=100,stop_at=21100,run=2,free_inodes=100000000)
    return exact.budget(req,projection,h,"a"*40,"b"*40)


def synthetic(plan):
    r = structure(plan)
    n = plan["stage"]["operators"]
    roles = [f"seat-{i}" for i in range(n)]
    draws = r["duty_audit"]["verified_elections"]
    rest = [role for role in roles if role not in draws[1]["incoming"]]
    for i,draw in enumerate(draws[2:]):
        incoming = sorted(rest[(i*5+j)%len(rest)] for j in range(5))
        draw.update(outgoing=draws[i+1]["incoming"],incoming=incoming)
    retired = min(set(roles)-set(draws[-1]["incoming"]))
    rotated = draws[-1]["incoming"][0]
    last = plan["stage"]["last"]
    r["parked_restart"]["role"] = retired
    r["duty_audit"].update(exit_events=[[last+1,retired]],key_events=[[last+2,rotated]],
                           successor_signed={rotated:True})
    r["metrics"].update(p95_offer_to_verified_ms=10,p99_offer_to_verified_ms=20)
    r["campaign_export"]["schedule"]=host_ladder.cap.fingerprint(draws)
    return r


class Exact(TestCase):
    def test_exact_geometry_and_receipts(self):
        for n,e,h,last,duties in ((256,160,513,828,1578),(512,160,1025,1340,1578),
                                  (1024,207,2049,2458,2048),(2048,412,4097,4916,4098)):
            with self.subTest(n=n):
                plan = proposal(n)
                stage = plan["stage"]
                self.assertEqual([stage[k] for k in ("epochs","first","last","duties","terminal")],
                                 [e,h,last,duties,last+3])
                self.assertGreaterEqual(duties//2,n)
                self.assertEqual(stage["election_sizes"], [campaign.draw_size(i,5) for i in range(1,e+1)])
                r = synthetic(plan)
                binding = r["campaign_export"].copy()
                verify = lambda row: host_ladder.check_receipt(row,plan,binding)
                verify(r)
                self.assertEqual(receipt_bridge.refuse_mutations(r,verify),70)
                for field in ("performed","scheduled","common_synchronized"):
                    short = deepcopy(r)
                    short["duty_window"][field].pop()
                    with self.assertRaises(ValueError):
                        verify(short)
                for field in ("kernel_oom_kills","peak_pss_kib","shared_pool_bytes","p99_offer_to_verified_ms"):
                    bad = deepcopy(r)
                    bad["metrics"][field] = 10**14
                    with self.assertRaises(ValueError):
                        verify(bad)
                with self.assertRaises(ValueError):
                    verify(dict(r,keyless_prefix_replay_height=last+2))
        self.assertEqual(exact.geometry(exact.successor(2048))["terminal"],9835)

    def test_fresh_host_and_measured_projection(self):
        p = proposal()
        make = lambda **host:exact.budget(p["request"],p["projection"],dict(p["host"],**host),"a"*40,"b"*40)
        for changed in (dict(free_bytes=3<<30),dict(available_kib=5000000),dict(free_inodes=1),
                        dict(spare_tasks=5),dict(fd_soft=8),dict(stop_at=120),dict(busy_fraction=.9)):
            with self.subTest(changed=changed):
                bad = make(**changed)
                self.assertTrue(bad["hold"])
                with self.assertRaises(ValueError):
                    host_ladder.validate(bad,256,"a"*40,"b"*40)
        p2 = make(free_bytes=150<<30,available_kib=20000000,effective_cores=4)
        self.assertEqual(p2["hold"],[])
        self.assertNotEqual(p["runtime"],p2["runtime"])
        self.assertEqual(p2["limits"]["max_average_cpu_cores"],4)
        self.assertEqual(sum(p2["storage"].values()),p2["host"]["free_bytes"])
        self.assertGreater(p2["runtime"]["public_proof_reservation_bytes"],320<<20)
        self.assertLess(p2["runtime"]["public_proof_reservation_bytes"],p2["storage"]["working"])
        self.assertLess(p2["limits"]["peak_pss_kib"],p["limits"]["peak_pss_kib"])

    def test_request_pins_and_budget(self):
        p = proposal()
        for key in exact.FIRST:
            prev = dict(p["request"]["previous"])
            prev[key] = 1 if key in ("n","run") else "c"*len(prev[key])
            with self.subTest(k=key), self.assertRaises(ValueError):
                exact.registration(dict(p["request"],previous=prev))
        for target in (250,500,512,1000,1024):
            with self.assertRaises(ValueError):
                exact.registration(dict(p["request"],target=target))
        for section,k in (("limits","peak_pss_kib"),("runtime","public_proof_reservation_bytes"),
                         ("stage","terminal"),("stage","epochs"),("projection","proof_bytes"),
                         ("projection","projected_cpu_seconds")):
            q=deepcopy(p)
            q[section][k] -= 1
            with self.assertRaises(ValueError):
                host_ladder.validate(q,256,"a"*40,"b"*40)
        p["request"]["policy"]["topology"]["pools"]=2
        with self.assertRaises(ValueError):
            exact.registration(p["request"])

    def test_policy_and_genesis(self):
        stage = exact.geometry(256)
        g = dict(native_asset=dict(symbol="TEST"),validator_roster_policy=dict(
            policy=dict(eligibility_rules=election.SINGLE_POOL_COVERAGE,minimum_active=4,maximum_active=5)))
        exact.bind_genesis(g,stage)
        g["validator_roster_policy"]["policy"]["eligibility_rules"]="unverified"
        with self.assertRaises(ValueError):
            exact.bind_genesis(g,stage)
        policy = deepcopy(exact.POLICY)
        policy["rotations"]["duty"]=4
        self.assertEqual(exact.geometry(2048,policy)["duties"],4096)
        policy["rotations"]["duty"]=2048
        with self.assertRaises(ValueError):
            exact.geometry(2048,policy)

    def test_report_beyond_old_bounds(self):
        stage = exact.geometry(2048)
        doc = vector(stage["terminal"])
        with self.assertRaises(ValueError):
            report.encode(doc)
        with TemporaryDirectory() as tmp, local.report_scope(stage):
            path = Path(tmp)/"report.json"
            data = report.publish(path,doc)
            self.assertGreater(len(data),4<<20)
            self.assertEqual(report.read(path,stdout_sha256=sha256(data).hexdigest()),doc)
            with self.assertRaises(ValueError):
                report.read(path,stdout_sha256="0"*64)
            doc["blocks"][-1]["height"] -= 1
            with self.assertRaises(ValueError):
                report.encode(doc)
            doc["blocks"][-1]["height"] += 1
            doc["blocks"][1]["operation"]="x"*65536
            with self.assertRaises(ValueError):
                report.encode(doc)
        self.assertEqual((report.MAX_BLOCKS,report.MAX_REPORT_BYTES,codec.MAX_ITEMS),(4096,4<<20,20000))

    def test_observer_timing_including_queued_item(self):
        with TemporaryDirectory() as d:
            peers = SimpleNamespace(chain=SimpleNamespace(height=0),archive=Path(d))
            def collect(p,item,label,*,already_submitted=None):
                if already_submitted is None:
                    campaign.monotonic()
                p.chain = campaign.verify_certified(p.chain,item)
            def verify(parent,seal):
                return SimpleNamespace(height=parent.height+1,tip=seal)
            with (patch.object(campaign.Peers,"collect",collect), patch.object(campaign,"verify_certified",verify),
                  local.observe_finality(campaign)):
                campaign.Peers.collect(peers,"A","motion")
                campaign.Peers.collect(peers,"B","queued",already_submitted=campaign.monotonic()-.1)
            path = peers.archive/"verified-finality.jsonl"
            doc = dict(blocks=[dict(height=i,submission_to_retention_ms=1000,checkpoint=dict(tip=k))
                               for i,k in enumerate("AB",1)])
            self.assertGreaterEqual(local.finality(path,doc)[1],99)
            doc["blocks"][0]["checkpoint"]["tip"]="altered"
            with self.assertRaises(ValueError):
                local.finality(path,doc)

    def test_unarmed_cutover(self):
        from exact_controller import cutover
        from tests.test_legacy_cutover import history
        with TemporaryDirectory() as d:
            s = history()
            s["run"].update(status="in_progress",conclusion=None)
            with self.assertRaises(ValueError):
                cutover(s,Path(d))

    def test_bound_producer_without_starting_workers(self):
        import json
        from tests.test_exact_duty import draw
        from tests.test_route_gate import observation
        import route_budget

        with TemporaryDirectory() as d:
            original = proposal()
            req, proj = original["request"], original["projection"]
            host = dict(original["host"],sampled_at=301)
            route = route_budget.estimate(observation(),req["previous"])
            host.update(route_budget.producer(host,proj,route,1))
            plan = exact.budget(req,proj,host,original["source"],original["tree"])
            native = Path(d)/"stage-256/native"
            native.mkdir(parents=True)
            path = Path(d)/"stage-plan.json"
            data = json.dumps(plan,sort_keys=True).encode()
            path.write_bytes(data)
            opts = ["test",str(native),"--operators","256","--paged-contacts","256","--duty-epochs","160",
                    "--require-disjoint","--coverage-first","--incremental-payees","--share-runtime-code",
                    "--bounded-follower-sync","--share-public-proofs","--founding-size","4",
                    "--committee-size","5","--duty-committee-size","5","--shared-public-proof-reservation",
                    str(plan["runtime"]["public_proof_reservation_bytes"])]
            forecast = draw(plan)
            peers = SimpleNamespace(archive=native,roles=forecast["eligible"],peers={},
                                    chain=SimpleNamespace(height=0,chain_id=forecast["chain_id"]))
            tips = [None]*(plan["stage"]["last"]+1)
            for row in forecast["rotations"]:
                tips[row["height"]] = row["tip"]

            def preflight(peers):
                (peers.archive/"rotation-preflight.json").write_text(json.dumps(forecast))
                return SimpleNamespace(tips=tips),None

            with (patch.object(sys,"argv",opts), patch.object(campaign,"preflight",preflight),
                  patch.object(local,"time_ns",return_value=301_000_000_000),
                  patch.dict(os.environ,EXACT_N="256",PLAN_SHA256=sha256(data).hexdigest(),
                             GITHUB_RUN_ID=str(host["run"]), SCALE_STOP_AT=str(host["stop_at"]),
                             GITHUB_OUTPUT=str(native/"output")),
                  patch.object(campaign,"source_identity",return_value=(plan["source"],plan["tree"]))):
                with local.producer(native,campaign), (native/"log").open("wb") as stream:
                    self.assertEqual(report.MAX_BLOCKS,831)
                    os.environ["EXACT_LOG_FD"] = str(os.dup(stream.fileno()))
                    campaign.preflight(peers)
                    self.assertIn("duties=1578", (native/"log").read_text())
                opts[7]="159"
                with self.assertRaises(ValueError), local.producer(native,campaign):
                    self.fail("shortened producer")
                opts[7]="160"
                path.write_bytes(data+b" ")
                with self.assertRaises(ValueError), local.producer(native,campaign):
                    self.fail("altered plan")
