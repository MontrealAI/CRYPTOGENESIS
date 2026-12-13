"""Read the retained prefix and reproduce the original host deficit. Cannot dispatch."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from sysconfig import get_path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import exact_ladder as exact
from exact_ladder import require
from combined_250 import price
import successor_capacity as sc
import host_ladder


def audit(public):
    b=(public/"inventory.json").read_bytes()
    require(sha256(b).hexdigest()=="022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723","wrong archive")
    ix=json.loads(b)
    def read(name):
        raw=(public/name).read_bytes()
        require([len(raw),sha256(raw).hexdigest()]==ix[name],"wrong public file")
        return json.loads(raw)
    p=read("host.json")
    files=read("installed-files.json")
    require(len(files)==922 and sha256(json.dumps(files,separators=(",",":")).encode()).hexdigest()==host_ladder.INVENTORY,"application identity")
    for name,expected in files:
        require(sha256((Path(get_path("purelib"))/name).read_bytes()).hexdigest()==expected,"different install")
    host=p["host"]
    require(host["run"]==49030351092 and host["attempt"]==1,"wrong host")
    exact.validate(p,250,p["source"],p["tree"])
    prior=p["projection"]
    updated=price(prior)
    available=host["stop_at"]-host["sampled_at"]
    fit=exact.assess(updated,host,available)
    require(fit["deficits"]["additional_campaign_seconds"]>0,"unexpected fit")
    try:
        exact.live_request(p["request"])
    except ValueError as e:
        require(str(e)=="no outstanding fresh 250 registration","unexpected registration state")
    else:
        raise ValueError("live registration changed")
    profile=read("stage-250/profile-summary.json")
    require(profile["safety_stop"] and profile["return_code"]!=0,"not a retained cutoff")
    return dict(status="HOLD",dispatch=False,qualification_credit=False,run=host["run"],
        verified_application_files=len(files),through=706,terminal=p["stage"]["terminal"],
        old_cpu_s=prior["projected_cpu_seconds"],old_wall_s=prior["comparable_host_seconds"],
        observed_cpu_s=profile["child_cpu_seconds"],observed_profile_s=profile["elapsed_s"],
        projected_cpu_s=updated["projected_cpu_seconds"],projected_comparable_s=updated["comparable_host_seconds"],
        estimate=updated["combined_trial"],historical_available_s=available,
        projected_work_and_staging_bytes=updated["workspace_before_os_bytes"],
        original_host_deficits=fit["deficits"],holding=fit["hold"],
        caveat="Historical 4-core pace, 110 unobserved duty heights and 3 terminal proxies. Separate job reserve retained. No combined speedup credited.")


if __name__=="__main__":
    require(sys.flags.isolated and __debug__,"use -IB")
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
