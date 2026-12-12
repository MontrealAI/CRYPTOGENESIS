"""Read completed offline studies at their original limits, no C1 promotion."""
import csv
import io
import json
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile

HERE=Path(__file__).parent/"evidence"


def read():
    sweep=HERE/"busy192-sweep.zip"
    if sha256(sweep.read_bytes()).hexdigest()!="74c12c9b3db02c43b54bb858408e58f5135c45d325b7ab5123f7b10d6e910865":
        raise ValueError("payment archive changed")
    with ZipFile(sweep) as z:
        windows,frontier,campaigns=[list(csv.DictReader(io.StringIO(z.read(file+".csv").decode())))
                                    for file in ("windows","frontier","campaigns")]
    output={}
    with ZipFile(HERE/"mixed-jobs.zip") as z:
        raw=z.read("inventory.json")
        if sha256(raw).hexdigest()!="07724f316cc53cb49c18f5a5f8ce709477bd081201c417f2b8b2cd91f2f2a13c":
            raise ValueError("job inventory changed")
        inventory=json.loads(raw)["files"]
        for name in z.namelist():
            if name!="inventory.json" and sha256(z.read(name)).hexdigest()!=inventory[name]:
                raise ValueError("job measurement changed")
        for n in (2,3,4):
            label=f"{n}x{192//n}"
            campaign,=[r for r in campaigns if r["layout"]==label]
            details={}
            for mix in ("local75","mixed","cross75"):
                rows=[r for r in windows if r["layout"]==label and r["mix"]==mix]
                common=[r for r in rows if float(r["offered_s"])==1]
                if len(common)!=3 or any(r["passed"]!="True" or int(r["offered"])!=16 for r in common):
                    raise ValueError("historical target failed")
                def per(field):
                    return sum(float(x[field]) for x in common)/sum(int(x["closed"]) for x in common)
                maximum=0
                for offered in sorted(set(float(r["offered_s"]) for r in rows)):
                    step=[r for r in rows if float(r["offered_s"])==offered]
                    if len(step)!=3 or any(x["passed"]!="True" for x in step):
                        break
                    maximum=offered
                    actual=median(float(x["closed_s"]) for x in step)
                f,=[r for r in frontier if r["layout"]==label and r["mix"]==mix]
                if float(f["max_passing_offer_s"])!=maximum or float(f["median_closed_s"])!=actual:
                    raise ValueError("historical frontier differs")
                details[mix]=dict(max_contiguous_offer_s=maximum,closed_s=actual,next_fail=f["next_fail_s"],
                    timely_at_1=sum(int(r["closed"]) for r in common),service_cpu_s_per_verified_at_1=per("cpu_s"),proof_bytes_at_1=per("measured_proof_bytes"),
                    disk_bytes_at_1=per("disk_growth_bytes"),cpu_range_at_1=[float(x["cpu_s"])/int(x["closed"]) for x in common],
                    recovery_at_1=None,full_cost_at_1=None)
            def case(name):
                return json.loads(z.read(f"case-{n}/{name}.json"))
            receipt=case("receipt")
            mixed=[case(f"window-{i}") for i in range(6)]
            jobs=[e for row in mixed for e in row["events"] if e["kind"]=="job"]
            if len(jobs)!=12 or any(len(e["finality"])!=5 for e in jobs) or receipt["terminal"]["application_escrow"]:
                raise ValueError("unverified jobs")
            timely=sum(x["on_time"]["job"] for x in mixed)
            output[label]=dict(payments=details,campaign=campaign,
                campaign_cpu_per_timely=float(campaign["cpu_s"])/int(campaign["paid"]),
                local_jobs_in_mixed_screen=dict(timely=timely,drained=12,windows_passed=sum(not x["flags"] for x in mixed),
                  job_event_cpu_s_per_drained=sum(e["cpu_ns"] for e in jobs)/1e9/12,
                  paid_while_passing_lower_rate=sum(x["on_time"]["job"] for x in mixed[:3]),
                  lower_rate_jobs_s=sum(x["on_time"]["job"] for x in mixed[:3])/36,
                  service_cpu_s=sum(x["cpu_ns"] for x in mixed)/1e9,
                  campaign_cpu_s=receipt["cpu_ns"]/1e9,replay_s=receipt["recovery_ns"]/1e9,
                  qualified_sustained_s=None,full_cost_per_job=None))
    return output


if __name__=="__main__":
    print(json.dumps(read(),sort_keys=True,indent=2))
