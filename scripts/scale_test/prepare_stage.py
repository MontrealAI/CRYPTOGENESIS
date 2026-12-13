"""Assemble the existing controller's registration files offline. No network or dispatch."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parent))
import grouped_history as history
import reader_recovery
import route_stage as stage
import exact_ladder as exact
from exact_ladder import require


def prepare(snapshot,folder,prev,out):
    n=prev["n"]
    target=exact.successor(n)
    require(not out.exists() and not out.is_symlink(),"fresh output required")
    if n==250:
        require(all(prev[k]==v for k,v in reader_recovery.BASE.items()),"only the registered 250 recovery")
    record=history.check(snapshot,folder,prev,snapshot["run"]["head_branch"],measure=True)
    if n==250:
        require(record["participation"]["draw_sha256"]==reader_recovery.DRAW,"original draw mismatch")
    req=dict(target=target,policy=exact.POLICY,previous=prev)
    estimate=history.budget.estimate(record,prev)
    slots=estimate["geometry"]["slots"]
    rendered=stage.workflow(stage.WORKFLOW.read_text(),slots)
    with TemporaryDirectory(dir=out.parent) as tmp:
        root=Path(tmp)/"overlay"
        files=root/"scripts/scale_test"
        files.mkdir(parents=True)
        def save(path,data):
            path.write_text(json.dumps(data,sort_keys=True,allow_nan=False,indent=2)+"\n")
        if n==250:
            save(files/"verified-250.json",prev)
        save(files/"exact-request.json",req)
        save(files/"exact-route.json",record)
        workflow=root/".github/workflows"/stage.WORKFLOW.name
        workflow.parent.mkdir(parents=True)
        workflow.write_text(rendered)
        # No mock receipt. Re-read the produced bytes through the live registration path.
        old=exact.HERE,stage.RECORD,stage.WORKFLOW
        try:
            exact.HERE=files
            stage.RECORD,stage.WORKFLOW=files/"exact-route.json",workflow
            submitted=json.loads((files/"exact-request.json").read_bytes())
            require(stage.registered(submitted)==record,"registration reconstruction failed")
            geometry=exact.live_request(submitted)
        finally:
            exact.HERE,stage.RECORD,stage.WORKFLOW=old
        root.rename(out)
    return dict(target=target,terminal=geometry["terminal"],duties=geometry["duties"],
                launch_authorized=False,route=estimate,
                files={p.relative_to(out).as_posix():stage.ladder_index.digest(p)
                       for p in sorted(out.rglob("*")) if p.is_file()})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("snapshot","evidence","previous","out"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    require(sys.flags.isolated and __debug__,"isolated reader only")
    print(json.dumps(prepare(stage.prior.read(args.snapshot),args.evidence,
                             stage.prior.read(args.previous),args.out),sort_keys=True))
