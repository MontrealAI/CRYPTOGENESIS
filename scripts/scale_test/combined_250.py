"""Price a new combined TEST producer separately from all archived registrations.

The retained 250 prefix is an observation on the original four-core host. The
extrapolation below is a planning baseline, neither a qualification nor evidence
of acceleration. No ref, job, wallet, network or worker can be created here.
"""
from contextlib import contextmanager
from hashlib import sha256
from math import ceil
from pathlib import Path
import json
import os
import sys

HERE=Path(__file__).resolve().parent
if __package__:
    from . import exact_ladder as exact
else:
    import exact_ladder as exact
require=exact.require
PIN="d23683c8a36f284fa9f2488df88e18d163a05e070577c2b7dbdcc4058bd19184"
TRIAL="indexed-return-wake-phases-pages-v3"


def price(previous):
    """Charge observed costs, the remaining heights at the original duty rate
    and the added observation bytes. No savings credited from smaller tests.
    The last three blocks use the duty mean as an explicit proxy. They also
    require measured fencing, export and replay before any positive decision.
    """
    source=(HERE/"receipts/a3-storage/partial-window.json").read_bytes()
    require(sha256(source).hexdigest()==PIN,"wrong 250 clock evidence")
    a=json.loads(source)
    st=exact.geometry(250)
    require(previous["geometry"]==st and previous["target"]==250
            and "combined_trial" not in previous and a["run"]==49030351092
            and a["qualification_credit"] is False,"wrong attempt or repeated adjustment")
    observed=a["duties_retention_ms"]["n"]
    missing=a["duty_heights_remaining"]
    terminal=st["terminal"]-st["last"]
    require(observed+missing==st["last"]-st["first"]+1 and observed==206 and missing==110
            and terminal==3,"unbound height forecast")
    actual=a["profile"]
    duty_cpu=a["phase_observations"]["h501_706"]["retained_process_cpu_s"]
    duty_wall=a["duty_window_observed_s"]
    # Seconds from the published plan use a different origin than the child
    # CPU profile. The final observed samples do not credit an unobserved block.
    wall=ceil(a["seconds_from_plan_sample_through_h706"]+duty_wall*(missing+terminal)/observed)
    cpu=ceil(actual["child_cpu_seconds"]+duty_cpu*(missing+terminal)/observed)
    # Diagnostic cost forecast only, never a proof, trace or export limit.
    rows=st["last"]-st["handoff"]+2
    # Additional raw phase tuple for each follower, plus one 32-byte slot
    # per worker in shared volatile memory. No projection credit for speed.
    extra=rows*(1024+(512+128)*st["operators"])
    slots_kib=ceil(32*st["operators"]/1024)
    # Two MiB payload per node. Allow another three payloads for
    # mapping objects, allocator and transient use. Estimate only.
    memo_kib=4*2048*st["operators"]
    work=max(previous["working_bytes"],actual["peak_sampled_workspace_growth_bytes"])+extra
    reserve=previous["staging_replay_bytes"]+extra*exact.POLICY["capacity"]["staging_copies"]
    return dict(previous,combined_trial=dict(adapter=TRIAL,parent_run=a["run"],basis_sha256=PIN,
                observed=observed,remaining=missing,terminal_proxy=terminal,trace_bytes=extra,
                page_memo_estimate_kib=memo_kib),
                projected_cpu_seconds=max(cpu,previous["projected_cpu_seconds"]),
                comparable_host_seconds=max(wall,previous["comparable_host_seconds"]),
                peak_pss_kib=max(previous["peak_pss_kib"],actual["peak_sampled_process_pss_kib"])+slots_kib+memo_kib,
                working_bytes=work,staging_replay_bytes=reserve,workspace_before_os_bytes=work+reserve)


def check(plan,request):
    import successor_capacity as sizing
    require(request["target"]==250 and plan["request"]==request and plan["stage"]==exact.geometry(250),
            "wrong combined stage")
    expected=price(dict(sizing.recovery_projection(),prior=request["previous"]))
    require(plan["projection"]==expected,"unpriced or stale combined projection")
    require(plan["host"]["run"]==int(os.environ["GITHUB_RUN_ID"])
            and plan["host"]["attempt"]==1 and not plan["hold"],"unadmitted combined run")


@contextmanager
def entry(native,campaign):
    """Use the single existing producer. Never change a historical reader."""
    import exact_controller
    import exact_io
    from ladder_index import digest
    if os.environ["EXACT_N"]!="250":
        with exact_io.producer(native,campaign):
            yield
        return
    request=exact_controller.request()
    path=native.parent.parent/"stage-plan.json"
    require(digest(path)==os.environ["PLAN_SHA256"],"combined plan mismatch")
    plan=json.loads(path.read_bytes())
    check(plan,request)
    import combined_service
    # Enter before the installed producer imports first_join.pool_type.
    trace=native.parent/"combined-service.jsonl"
    with combined_service.trial(campaign,plan["stage"],trace), exact_io.producer(native,campaign):
        yield
