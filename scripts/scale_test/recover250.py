"""Read-only C$0 TEST recovery inputs. Failed h493 contributes lower bounds only."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import gzip
import json
import shutil
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import exact_ladder as exact
from exact_ladder import require
import ladder_index
import legacy_cutover as legacy
import successor_capacity as capacity


def select(folder, expected):
    files = [f for f in folder.rglob("*") if not f.is_dir()]
    paths = {}
    require(len(files) == len(expected), "missing or extra original archive")
    for f in files:
        require(f.is_file() and not f.is_symlink(), "not an original ZIP")
        pin = ladder_index.digest(f)
        matches = [o["id"] for o in expected if o["sha256"] == pin and o["bytes"] == f.stat().st_size]
        require(len(matches) == 1 and matches[0] not in paths,"wrong or repeated original ZIP")
        paths[matches[0]] = f
    return paths


def check_pair(z, prefix, previous, bridge):
    def read(name):
        return z.read(prefix+name)
    receipt = read("receipt-bridge.json")
    v = json.loads(receipt)
    raw = read("native/verified-local-stage.json")
    local = json.loads(raw)
    trace = json.loads(read("profile-summary.json"))
    require(sha256(read("stage-plan.json")).hexdigest() == previous["host_pin"]
            and sha256(receipt).hexdigest() == bridge and sha256(raw).hexdigest() == v["receipt_sha256"]
            and (v["source"],v["tree"]) == (previous["source"],previous["tree"])
            and v["diagnostic"] is False and v["qualifying_trials"] == 1 and v["refused_mutations"] == 70
            and v["operators"] == len(set(local["duty_window"]["performed"])) == 100
            and v["epochs"] == 160 and v["replayed"] == local["keyless_prefix_replay_height"] == 519
            and local["gate_pass"] is True and v["metrics"] == local["metrics"]
            and v["duties"] == local["duty_audit"]["counts"] == dict(scheduled_duties=1578,
                performed_duties=1578,certificate_included_duties=1262,without_matching_application_duty=0)
            and trace["return_code"] == v["metrics"]["kernel_oom_kills"] == 0
            and not trace["workspace_disk_floor_hit"],"wrong 100 readback")
    return dict(v["metrics"],elapsed_s=trace["elapsed_s"])


def from_archives(root, original):
    r = exact.recovery_basis()
    prev, a = r["previous"],r["adverse"]
    files = select(root/"pair",r["objects"])
    with ZipFile(select(root/"adverse",[a])[a["id"]]) as z:
        entries = legacy.inventory(z,a["inventory"])
        trace = json.loads(z.read("stage-250/profile-summary.json"))
        require(len(entries) == 1570 and entries["host.json"][1] == legacy.PLAN
                and z.read("source-tree.txt").decode().split() == [legacy.SOURCE,legacy.TREE]
                and trace["return_code"] == 1 and trace["safety_stop"] is None
                and trace["child_cpu_seconds"] == a["cpu_seconds"] and trace["elapsed_s"] == a["elapsed_s"]
                and trace["peak_sampled_process_pss_kib"] == a["peak_pss_kib"]
                and trace["peak_sampled_workspace_growth_bytes"] == a["peak_workspace_growth_bytes"],
                "wrong adverse 250 trace")
    with ZipFile(files[16621748121]) as z:
        first = check_pair(z,"first-100/",prev,"85bcf5fce4b097c34974d05be0a24250b84a48945f34c3784935b6dd45997727")
    with ZipFile(files[16625606134]) as z:
        second = check_pair(z,"",prev,prev["verified_pin"])
        original.mkdir()
        for obj in z.infolist():
            if obj.is_dir():
                continue
            dest = original/obj.filename
            require(dest.resolve().is_relative_to(original.resolve()),"invalid calibration path")
            dest.parent.mkdir(exist_ok=True,parents=True)
            with z.open(obj) as src, dest.open("xb") as out:
                shutil.copyfileobj(src,out,1<<20)
    with gzip.open(original/"profile-samples.jsonl.gz","rb") as f:
        expanded = sum(len(chunk) for chunk in iter(lambda:f.read(1<<20),b""))
    require(ladder_index.index(original,None) == prev["inventory_pin"] and expanded == r["expanded_samples_bytes"]
            and sum(f.stat().st_size for f in original.rglob("*") if f.is_file()) == r["unpacked_public_bytes"],
            "incomplete full-size calibration")
    for key,value in dict(cpu_seconds=r["cpu_seconds"],peak_pss_kib=r["peak_pss_kib"],
                          peak_workspace_growth_bytes=r["peak_profiled_workspace_bytes"],
                          shared_pool_bytes=r["shared_pool_bytes"],elapsed_s=r["timing"]["profiled_elapsed_s"]).items():
        require(max(first[key],second[key]) == value,"wrong measured high-water value "+key)
    return dict(capacity.recovery_projection(),prior=prev)


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    import route_budget
    with TemporaryDirectory() as tmp:
        projection = from_archives(Path(sys.argv[1]),Path(tmp)/"prior")
    record = exact.recovery_basis()
    request = dict(target=250,previous=record["previous"],policy=exact.POLICY)
    exact.registration(request)
    print(json.dumps(dict(request=request,projection=projection,route=route_budget.estimate(record,request["previous"]),
                          launch_authorized=False),sort_keys=True,indent=2))
