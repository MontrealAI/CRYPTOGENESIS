"""Read-only TEST admission regressions. No signer, workflow or launch."""
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tests.test_route_gate import observation
from tests.test_exact_ladder import proposal
from exact_clock import phase
import exact_history
import grouped_history
import reader_recovery as recovery
import replay_meter as meter
import route_budget as budget


def basis():
    return dict(sampled_tree_pss_kib=64000, self_hwm_kib=23000,
                largest_child_rss_kib=44000, expanded_bytes=1000000000,
                sampled_workspace_growth_bytes=990000000, cpu_us=120000000,
                reference_cores=4, kernel_oom_kills=0, samples=20)


@skipUnless(sys.platform == "linux", "hosted Linux reader")
class ReplayCost(TestCase):
    def test_isolated_readers_match_pinned_content_only(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"history"
            terminal = dict(height=819, chain_id='chain', block_id='block', state_root='root')
            checkpoint = dict(height=819, chain_id='chain', tip='block', state_root='root')
            with path.open('xb') as f:
                w = exact_history.HistoryWriter(f, dict(terminal=terminal))
                for i in range(1, 820):
                    w.append(dict(height=i, balance_changes={'bob': i}))
                w.finish()
            pin = meter.digest(path)
            result = meter.compare(path, pin, checkpoint)
            meter.validate_comparison(result, path)
            self.assertEqual(pin, meter.digest(path))
            for key, value in (("rows",818), ("content","wrong"), ("cpu_ns",0),
                               ("peak_rss_kib",None), ("mode","materialized")):
                bad = deepcopy(result)
                bad["readers"][1][key] = value
                with self.assertRaises(ValueError):
                    meter.validate_comparison(bad, path)
            path.write_bytes(path.read_bytes()[:-2])
            with self.assertRaises(ValueError):
                meter.validate_comparison(result, path)

    def test_bridge_with_waited_child_and_two_distinct_admissions(self):
        log = StringIO()
        with redirect_stderr(log), patch.dict(os.environ,EXACT_N='256'), phase("installed_bridge"):
            subprocess.run([sys.executable, "-IB", "-c", "sum(range(10000))"], check=True)
        measured = json.loads(log.getvalue().removeprefix('TEST readback '))
        phase_data = dict(phases=[measured])
        checks = [(i,'reader_check='+json.dumps(dict(restored=restored,hold=False,deficits={'bytes':0},
                   host=dict(run=3,attempt=1,effective_cores=4,free_bytes=10000-i*7000,available_kib=10000-i*7000),
                   reserve=dict(os_floor=900,os_reserve_kib=1300),space=1000,pss_kib=1000)))
                  for i,restored in enumerate((False,True))]
        data = grouped_history.replay_resources(checks, phase_data, 3)
        for key in ("self_hwm_kib","largest_child_rss_kib","sampled_tree_pss_kib","cpu_us"):
            self.assertGreater(data[key],0)
        self.assertEqual(data["replay_reserve"],data["admission_reserve"])
        for key,value in (("reserve",dict(os_floor=270,os_reserve_kib=390)),
                          ("space",2101),("pss_kib",1701)):
            altered = json.loads(checks[1][1].split("=",1)[1])
            altered[key] = value
            with self.assertRaisesRegex(ValueError,"reserve"):
                grouped_history.replay_resources([checks[0],(1,"reader_check="+json.dumps(altered))],phase_data,3)
        for bad in (checks[:1],checks[::-1],checks+checks,[(i,s.replace('"run": 3','"run": 4')) for i,s in checks]):
            with self.assertRaises(ValueError):
                grouped_history.replay_resources(bad,phase_data,3)
        for bad in (dict(measured, completed=False),dict(measured,resources=None),
                    dict(measured,phase="copy_and_replay")):
            with self.assertRaises(ValueError):
                grouped_history.replay_resources(checks,dict(phases=[bad]),3)

    def test_conditional_reader_marks_exactly_one_successful_admission(self):
        import exact_controller
        route = recovery.route
        env = dict(GITHUB_REF_NAME=recovery.REF,GITHUB_JOB="replay",GITHUB_RUN_ATTEMPT="1",
                   GITHUB_RUN_ID="14",PLAN=recovery.HOST,DRAW=recovery.DRAW,RUNNER_TEMP="temp")
        with (patch.dict(os.environ,env), patch.object(exact_controller,"request",return_value={}),
              patch.object(route,"registered"), patch.object(recovery.prior,"read",return_value={"request":{}}),
              patch.object(recovery.exact,"validate"), patch.object(route,"clock",return_value=7),
              patch.object(route,"value"), patch.object(route,"check_reader") as admission,
              patch.object(route,"stamp") as stamp):
            admission.side_effect = ValueError("insufficient storage")
            with self.assertRaises(ValueError):
                recovery.check("reader")
            stamp.assert_not_called()
            admission.side_effect = None
            recovery.check("reader")
            recovery.check("check")
            stamp.assert_called_once_with("reader-end")
            self.assertEqual(admission.call_args.kwargs["producer_run"],recovery.RUN)


class ReaderAdmission(TestCase):
    def test_measured_package_and_terminal_export_coexist_without_reader_copies(self):
        for n in (256,512,1024,2048):
            plan = proposal(n)
            p = plan["projection"]
            costs = p["producer_overlap"]
            self.assertEqual(set(costs),{"terminal_export","parts","groups"})
            self.assertEqual(sum(costs.values()), p["staging_replay_bytes"])
            for delta in (-1,0,1):
                route = dict(package_space=costs["parts"]+costs["groups"]+delta,
                             verifier_download_space=10**15)
                h = dict(plan["host"],route=route)
                fit = budget.exact.assess(p,h,20000)
                self.assertEqual(fit["reserve"],sum(costs.values())+max(0,delta))

    def test_independent_budget_actual_growth_and_cpu(self):
        r = basis()
        self.assertEqual(budget.reader_projection(r,2),
                         dict(scratch_bytes=2000000000, memory_kib=134000,cpu_s=240,reference_cores=4))
        r.update(sampled_workspace_growth_bytes=1100000000,sampled_tree_pss_kib=70000)
        self.assertEqual(budget.reader_projection(r,2)["scratch_bytes"],2200000000)
        self.assertEqual(budget.reader_projection(r,2)["memory_kib"],140000)
        for key,bad in (("samples",1), ("kernel_oom_kills",1), ("cpu_us",0),
                        ("reference_cores",0), ("sampled_workspace_growth_bytes",-1)):
            with self.assertRaises(ValueError):
                budget.reader_projection(dict(r,**{key:bad}),2)

    def test_measured_verifier_replaces_producer_defaults_and_holds_at_shortfall(self):
        record = observation()
        record["reader"] = dict(basis(),cpu_us=810000000)
        route = budget.estimate(record,record["previous"])
        r = route["reader"]
        self.assertGreaterEqual(route["verifier"]["verify_s"]*4,r["cpu_s"])
        nominal = route["verifier_download_space"]
        host = dict(proposal()["host"],effective_cores=2,sampled_at=1000)
        def check(h,restored=False,actual=nominal):
            return budget.verifier(h,route,1,1,10**15,restored,actual=actual,reference_cores=1000)
        cold = check(host)
        self.assertFalse(cold["hold"])
        self.assertEqual(cold["space"],nominal+r["scratch_bytes"])
        self.assertEqual(cold["pss_kib"],r["memory_kib"])
        self.assertEqual(check(host,True)["space"],r["scratch_bytes"])
        self.assertEqual(check(host,True,2*nominal)["space"],2*r["scratch_bytes"])
        free = (cold["space"]*100+90)//91
        ram = (cold["pss_kib"]*100+86)//87
        edge = dict(host,free_bytes=free,available_kib=ram,sampled_at=1+budget.JOB_SECONDS-cold["needed_s"])
        self.assertFalse(check(edge)["hold"])
        for key,change,unit in (("free_bytes",-1,"bytes"),("available_kib",-1,"ram_kib"),
                                ("sampled_at",1,"time_s")):
            out = check(dict(edge,**{key:edge[key]+change}))
            self.assertTrue(out["hold"])
            self.assertEqual(out["deficits"][unit],1)
