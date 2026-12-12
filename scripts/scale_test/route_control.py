"""Read-only h47 public transport exercise. No validator or scale dispatch."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from time import monotonic_ns
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artifact_groups as groups
import public_segments as stream
from ladder_index import digest, index

ORIGINAL = "638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0"
INDEX = "0d334cb4faaa9d8b52b7f126cf22ab444bec398e4cdd6b2fbd50e6d096bb3383"
ROOT = "d33e5ce5f648ead995e8146502836c61aebd444f9a58460f6dbc107b39a3dfe6"
RECEIPT = "445e2bc2cd56bc3a2589acae1a6c5a58e4415abde7485e5178a28d4675d28968"
WHEEL = "db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc"
PROVIDER = "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"
INSTALLED = "1e650daef6e9227c3a8984dd3fbf4a4502fc935879ac813a2b0097ff7cbfbd67"
HISTORY = "9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e"
TREE = "570e9654cee342a214a0eb1c9beb7fea059ccf9c"
require = stream.require


def mark(name):
    with Path(name+".ns").open("x") as f:
        print(monotonic_ns(), file=f)


def elapsed(name):
    return monotonic_ns()-int(Path(name+".ns").read_text())


def emit(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        print(key+"="+json.dumps(value, sort_keys=True, separators=(",",":")), file=f)


def package():
    start = monotonic_ns()
    source, = (p for p in Path("input").rglob("*") if p.is_file())
    require(source.is_file() and digest(source) == ORIGINAL, "wrong signed historical input")
    public = Path("public")
    public.mkdir()
    with ZipFile(source) as archive:
        require(archive.testzip() is None and len(archive.infolist()) == 217, "input ZIP mismatch")
        archive.extractall(public)
    require(index(public,None) == INDEX, "wrong original inventory")
    split = monotonic_ns()
    require(stream.pack(public, Path("segments"), INDEX, 1<<20) == ROOT, "wrong segment root")
    packed = monotonic_ns()
    # Explicit diagnostic grouping, intentionally exercise two upload objects.
    # Never use this fixture allocation as a live stage budget.
    plan = groups.group(Path("segments"), Path("bundles"), INDEX, ROOT, 17<<20, 2)
    end = monotonic_ns()
    require(len(plan["groups"]) == 2 and plan["data_parts"] == 31, "grouping control changed")
    out = dict(plan=plan, pin=groups.group_pin(plan), input_verify_extract_index_ns=split-start,
               segment_ns=packed-split, group_ns=end-packed, packaging_ns=end-split)
    emit("package", out)
    print(json.dumps(out,sort_keys=True))


def restore():
    data = json.loads(os.environ["PACKAGE"])
    plan = data["plan"]
    require(plan["inventory"] == INDEX and plan["manifest"] == ROOT and len(plan["groups"]) == 2,
            "cross-run transport substitution")
    start = monotonic_ns()
    groups.unpack(Path("input"),Path("segments"),plan,data["pin"])
    mid = monotonic_ns()
    result = stream.restore(Path("segments"),Path("public"),INDEX,ROOT)
    end = monotonic_ns()
    require(result["files"] == 218 and result["stream_bytes"] == 32078772, "unexpected size")
    require(index(Path("public"),INDEX) == INDEX, "wrong restored inventory")
    wheel, = Path("public").glob("*.whl")
    require(digest(wheel) == WHEEL, "wrong application wheel")
    stream.write(Path("transport.json"), stream.encoded(dict(
        package=data, upload_steps_ns=json.loads(os.environ["UPLOAD_NS"]),
        download_step_ns=int(os.environ["DOWNLOAD_NS"]), group_readback_ns=mid-start,
        segment_restore_ns=end-mid, unpack_and_verify_ns=end-start, stream=result)))


def verify():
    start = monotonic_ns()
    require(digest(Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])) == PROVIDER,"provider mismatch")
    wheel, = Path("public").glob("*.whl")
    require(digest(wheel) == WHEEL, "wrong input wheel")
    with ZipFile(wheel) as pkg:
        rows = []
        for name in sorted(pkg.namelist()):
            if ".dist-info/" in name:
                continue
            data = pkg.read(name)
            require(data == (Path(sysconfig.get_path("purelib"))/name).read_bytes()
                    == (HERE.parents[1]/name).read_bytes(), "changed installed bytes")
            rows.append((name,sha256(data).hexdigest()))
    require(len(rows)==922 and sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest()
            == INSTALLED, "wrong installed application")
    signed = Path("public/smoke/receipt-bridge.json")
    require(digest(signed) == RECEIPT,"wrong historical disposition")
    before = monotonic_ns()
    actual = subprocess.check_output([sys.executable,"-IB", HERE/"receipt_bridge.py","public/smoke",
        "--diagnostic","7","--paid-seven-v1","--source",HISTORY,"--tree",TREE])
    after = monotonic_ns()
    require(actual == signed.read_bytes(), "independent receipt mismatch")
    verdict = json.loads(actual)
    require(verdict["replayed"]==47 and verdict["diagnostic"] is True and verdict["qualifying_trials"]==0,
            "invalid diagnostic scope")
    data = json.loads(Path("transport.json").read_bytes())
    data.update(schema="docket-184-real-group-control-v1",run=os.environ["GITHUB_RUN_ID"],
                attempt=os.environ["GITHUB_RUN_ATTEMPT"],source=os.environ["GITHUB_SHA"],
                source_zip=ORIGINAL,source_artifact=16618525921,group_ids=json.loads(os.environ["GROUP_IDS"]),
                installed_sha256=INSTALLED,wheel=WHEEL,provider=PROVIDER,verify_installed_ns=before-start,
                historical_receipt_sha256=RECEIPT,clean_replay_ns=after-before,replayed=47,
                duties=verdict["duties"],qualification_credit=False,
                scope="Historical h47 only. Transport action times include step overhead.")
    stream.write(Path("route-receipt.json"),stream.encoded(data))
    print(json.dumps(data,sort_keys=True))
    print("route_sha256="+digest(Path("route-receipt.json")))


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__, "isolated interpreter required")
    if sys.argv[1] == "mark":
        mark(sys.argv[2])
    elif sys.argv[1] == "elapsed":
        emit("ns",elapsed(sys.argv[2]))
    else:
        {"package":package, "restore":restore, "verify":verify}[sys.argv[1]]()
