"""Fresh keyless replay and process evidence checks for the nine-role integration."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from qualification import committee_evidence
import host_ladder
import exact_duty as duty
from exact_duty import need, read
from ladder_index import digest, index
from live_nine import SOURCE,TREE


def check(root,native,audit):
    plan=read(root/"plan.json")
    need(plan["provider"]==host_ladder.PROVIDER==digest(Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])),"provider drift")
    need(plan["runner"]==digest(HERE/"live_nine.py") and plan["application"]==SOURCE and plan["tree"]==TREE
         and plan["hosted_credit"] is False and plan["dispatch"] is False,"wrong launcher")
    report=committee_evidence.read(native/"report.json",identity=(SOURCE,TREE))
    chain=report["checkpoint"]["chain_id"]
    roles=[f"seat-{i}" for i in range(9)]
    draw=read(native/"rotation-preflight.json")
    need(draw["chain_id"]==chain and draw["eligible"]==roles and draw["disjoint_required"] is True
         and draw["disjoint"] is True and draw["missing"]==[] and draw["last_epoch"]==8,"forecast")
    need(draw["rotations"]==audit["verified_elections"] and audit["handoff"]==dict(disjoint=True,height=15)
         and audit["queued_17_test"]==[16],"handoff")
    need(audit["checkpoint"]==report["checkpoint"] and report["checkpoint"]["height"]==33
         and report["peer_instances"]==9 and report["administrators"]==report["hosts"]==1
         and report["shared_certified_proof_reservation_bytes"]==plan["settings"]["public_proof_reservation"],
         "terminal or envelope")
    need(audit["observed_heights"]==list(range(19,31)) and audit["counts"]["scheduled_duties"]==
         audit["counts"]["performed_duties"]==58 and audit["counts"]["without_matching_application_duty"]==0
         and audit["duty_identities"]["performed"]==audit["duty_identities"]["scheduled"]==roles,"duty window")
    recon=read(native/"reconciliation.json")
    samples=[duty.parse(line) for line in (native/"local-runtime-samples.jsonl").read_bytes().splitlines()]
    need(len(samples)==33,"runtime samples")
    before=recon["opening"]
    stable=None
    outbox_only={r:[] for r in roles}
    included=0
    signers=set()
    for h,(b,row,t) in enumerate(zip(report["blocks"],samples,recon["transitions"],strict=True),1):
        after=t["after"]
        duty.coherent_roles(b,before,after,t,h,chain)
        need(row["height"]==h and row["tip"]==b["checkpoint"]["tip"] and row["operation"]==b["operation"]
             and row["submission_to_retention_ms"]==b["submission_to_retention_ms"] and
             0<=row["submission_to_retention_ms"]<=100000,"head or service time")
        if 19<=h<=30:
            stable=duty.workers(row,b,roles,stable)
            certified,extra=duty.vote_set(read(native/"duties"/f"{h:08d}.json"),b,before)
            for role in extra:
                outbox_only[role].append(h)
            included+=len(certified)
            signers.update(certified)
        before=after
    need(included==audit["counts"]["certificate_included_duties"] and
         sorted(signers)==audit["duty_identities"]["certificate_included"],"certificate coverage")
    cold=read(native/"cold-proof-recovery.json")
    need(cold["checkpoint"]==report["blocks"][17]["checkpoint"] and 0<cold["recovery_ms"]<=30000
         and cold["refetched_seals"]==2 and cold["corrupt_proof_refused"] is True
         and cold["returning_role"]!=cold["unavailable_provider"]
         and cold["returning_role"] not in samples[17]["runtimes"],"cold recovery")
    parked=read(native/"parked-restart.json")
    need(parked["role"]==report["permanently_exited"] and parked["height"]==parked["indexed_verified"]==30
         and parked["tip"]==report["blocks"][29]["checkpoint"]["tip"] and parked["active"] is False
         and parked["signing_keys_loaded"] is False and parked["wallet_calls"]==0
         and parked["unchanged_journals"]>0 and parked["stale_cache_refused"] is True
         and parked["start_to_visible_ms"]<=100000,"parked recovery")
    retired,rotated=report["permanently_exited"],report["rotated_active_role"]
    need(audit["exit_events"]==[[31,retired]] and audit["key_events"]==[[32,rotated]]
         and audit["successor_signed"]=={rotated:True} and report["retirement_retained_paid_reward"]>0
         and all(report[k] is True for k in ("prior_keys_refused_post_rotation","retired_restart_refused",
                                           "retired_tls_leaf_fenced","keyless_replay")),"exit or rotation")
    recovery=read(native/"keyless-reconstruction.json")
    need(recovery["native_signer"] is False and recovery["checkpoint"]==report["checkpoint"],"keyless recovery")
    retention=read(native/"public-retention.json")
    need(retention["chain_id"]==chain and retention["tip"]==report["checkpoint"]["tip"]
         and retention["campaign_body_completed"] is True
         and retention["capacity_bytes"]==report["shared_certified_proof_reservation_bytes"]
         and retention["capacity_bytes"]==retention["remaining_bytes"]+retention["reserved_bytes"]
         and retention["reserved_bytes"]>0,"retention")
    need(recon["test_supply"]==report["test_supply"]==1000 and recon["independent_operator_verified"] is False,
         "TEST supply or scope")
    reward=report["retirement_retained_paid_reward"]
    need(all(row["after"]["balances"]["payee-"+retired]==reward for row in recon["transitions"][29:]),
         "retained payee balance")
    proof=read(native/"observed-refusals.json")
    need(all(proof[k]["accepted"] is False for k in ["retired TLS leaf","formerly certified credentials after cutover",
         "replacement credentials as prior possession",*[f"committee motion replay at selection {i}" for i in range(1,9)]])
         and proof["retired TLS leaf"]["certified_height"]==31 and all(proof[k]["exit_code"]!=0 for k in
         ("restart after durable retirement","offline retirement imported","full cold replay after OFFLINE exit",
          "unrelated offline retirement proof")),"missing fence")
    coverage=read(native/"duty-coverage.json")
    need(coverage==report["duty_coverage"] and coverage["start_after_height"]==18 and coverage["end_height"]==30
         and coverage["common_synchronized"]==roles and coverage["performed"]==roles
         and coverage["scheduled"]==roles and coverage["certificate_included"]==sorted(signers)
         and coverage["without_verified_duty"]==[] and coverage["start_utc_ms"]<=samples[18]["observed_at_ms"]
         and coverage["end_utc_ms"]>=samples[29]["observed_at_ms"],"coverage or clock")
    return dict(outbox_only_heights=outbox_only,proof_bytes=retention["reserved_bytes"],
                duty_window_ms=coverage["end_utc_ms"]-coverage["start_utc_ms"],scope="local live TEST, nine processes on one machine",build=SOURCE,tree=TREE,
                terminal=report["checkpoint"],runtime_samples=33,duty_window=[19,30],stable_duty_workers=len(stable),
                performers=len(roles),performed=58,certificate_inclusions=included,certificate_performers=len(signers),
                disjoint_height=15,queued_payment_heights=audit["queued_17_test"],
                queued_payment_ms=samples[15]["submission_to_retention_ms"],cold_recovery_ms=cold["recovery_ms"],
                parked_restart_ms=parked["start_to_visible_ms"],unchanged_journals=parked["unchanged_journals"],
                retired=retired,reward=report["retirement_retained_paid_reward"],rotated=rotated,
                successor_signed=True,retirement_fenced=True,prior_keys_refused=True,test_supply=recon["test_supply"],
                public_replay={p:digest(native/p) for p in ("certificate-transcript-recheck.jsonl",
                               "certificate-duties.json","reconciliation.json","report.json")},
                hosted_credit=False,independent_site_credit=False)


def verify(root,pin):
    need(sys.flags.isolated and __debug__ and len(pin)==64,"isolated replay with a pinned public archive required")
    index(root,pin)
    with TemporaryDirectory() as directory:
        native=Path(directory)/"native"
        shutil.copytree(root/"native",native)
        subprocess.run(["bash",str(HERE/"replay.sh"),sys.executable,str(native)],check=True)
        data=subprocess.check_output([sys.executable,"-IB",str(HERE/"audit_duties.py"),str(native)])
        need(data==(root/"audit.json").read_bytes(),"duty replay differs")
        result=check(root,native,duty.parse(data))
        result.update(inventory=pin,audit_sha256=sha256(data).hexdigest())
    index(root,pin)
    return result


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve(),sys.argv[2]),indent=2,sort_keys=True))
