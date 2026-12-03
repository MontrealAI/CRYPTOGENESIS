"""Replay four method variants and ordered external phase custody using only dummy markers."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import matched
import smoke
import arms


def extra(*args, success=True):
    proc = subprocess.run([sys.executable,"-B",str(Path(arms.__file__)),*map(str,args)],capture_output=True,text=True)
    if (proc.returncode==0) != success:
        raise ValueError(proc.stdout + proc.stderr)
    return proc.stdout.strip()


def run(public, output):
    with tempfile.TemporaryDirectory() as temp:
        area=Path(temp)
        target=area/"pair"
        initial=["prepare-pair","--public",public,"--target",target]
        for name in ("sale","funded","retained"):
            f=area/name
            f.write_text("NEUTRAL SMOKE MARKER " + name)
            initial.extend(["--"+name+("-asset" if name=="retained" else "-receipt"),f,
                            "--"+name+"-sha256",matched.hashfile(f)])
        smoke.call(*initial)
        primary={f"{x}/policy":matched.hashfile(target/x/"policy.json") for x in ("C","D")}
        extra("prepare",target)
        extra("prepare",target,success=False)
        assert primary=={f"{x}/policy":matched.hashfile(target/x/"policy.json") for x in ("C","D")}
        labs={x:(target/x if x in ("C","D") else target/"comparisons"/x) for x in "BCDE"}
        inventories={}
        for x, lab in labs.items():
            policy=json.loads((lab/"policy.json").read_bytes())
            inventories[x]={n:v["sha256"] for n,v in policy["public"].items()}
            if x in ("E","D"):
                assert matched.hashfile(lab/"inputs/retained/parent.asset")==matched.hashfile(area/"retained")
            else:
                assert list((lab/"inputs/retained").iterdir())==[]
        assert set(inventories["B"])==set(matched.COMMON)
        assert inventories["D"]==inventories["C"]
        assert set(inventories["E"])-set(inventories["D"])=={"PROCEDURE-E.md"}
        lab=labs["E"]
        smoke.call("begin",lab)
        extra("phase",lab,"draft",success=False)
        def write(name,data):
            smoke.call("run",lab,"--","sh","-c","cat > "+name,stdin=data)
        for stage,(program,result) in arms.PHASES.items():
            if stage=="draft":
                write("solution.py","# draft neutral marker only\n")
            if stage=="adverse":
                write("solution.py","# altered prior to adverse marker\n")
                extra("phase",lab,stage,success=False)
                write("solution.py","# draft neutral marker only\n")
            if stage=="revision":
                write("solution.py","# revision neutral marker only\n")
            write(program,"import json\nfrom pathlib import Path\nPath("+repr(result)+").write_text(json.dumps({'neutral_marker':"+repr(stage)+"}))\n")
            extra("phase",lab,stage)
            extra("phase",lab,stage,success=False)
        write("decisions.md","Dummy fixture with no scientific construction or protected data.\n")
        extra("seal-e",lab)
        extra("verify-e",lab)
        register=json.loads((lab/"procedure-sealed.json").read_bytes())
        assert register["draft_changed"] and len(register["phase_receipts_sha256"])==4
        (lab/"phases/draft/solution.py").write_text("# altered archive\n")
        extra("verify-e",lab,success=False)
        report={"schema":"civilization.separate-construction-procedure-smoke.v1",
                "scope":"Ordered test of dummy strings, public inputs, equal resources and phase custody. No research candidate or protected population.",
                "common_public_inputs":matched.COMMON,"base_driver_sha256":matched.hashfile(Path(matched.__file__)),
                "secondary_driver_sha256":matched.hashfile(Path(arms.__file__)),
                "procedure_e_sha256":matched.hashfile(Path(arms.__file__).with_name("PROCEDURE-E.md")),
                "B_public_file_count":len(inventories["B"]), "C_D_original_policies_unchanged":True,
                "D_E_identical_retained_bytes":True,"E_extra_control_documents":["PROCEDURE-E.md"],
                "completed_phases":list(arms.PHASES),"adverse":["additional boxes replaced","draft before witness","draft altered before adverse",
                "repeated phase","altered snapshot after final seal"]}
        matched.write_json(output,report)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--public",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    run(a.public,a.output)
