"""Read the original public h493 runtime trace only. Never run a validator."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns, monotonic_ns
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import block_writes
import exact_ladder
from ladder_index import digest
from subset_replay import interrupted_rows


def read(mode,path):
    start = monotonic_ns()
    cpu = process_time_ns()
    if mode == "materialized":
        with path.open() as source:
            full = [json.loads(line) for line in source]
        observations = [(row["height"], row["tip"]) for row in full]
    else:
        assert mode == "streamed"
        observations = [(row["height"], row["tip"]) for row in interrupted_rows(path,493)]
    assert [h for h,_ in observations] == list(range(1,494))
    encoded = json.dumps(observations, separators=(",",":")).encode()
    return dict(rows=len(observations), height_tip_sha256=sha256(encoded).hexdigest(),
                cpu_ns=process_time_ns()-cpu, wall_ns=monotonic_ns()-start,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def compare(archive):
    ref = exact_ladder.recovery_basis()["adverse"]
    assert digest(archive) == ref["sha256"] and archive.stat().st_size == ref["bytes"]
    member = "stage-250/native/local-runtime-samples.jsonl"
    with TemporaryDirectory(dir=Path.cwd()) as tmp, ZipFile(archive) as z:
        path = Path(tmp)/"trace"
        index = z.read("inventory.json")
        assert sha256(index).hexdigest() == ref["inventory"]
        before = block_writes.snapshot(Path.cwd(),path.parent)
        with z.open(member) as src, path.open("xb") as dst:
            shutil.copyfileobj(src,dst,1<<20)
            dst.flush()
            os.fsync(dst.fileno())
        after = block_writes.snapshot(Path.cwd(),path.parent)
        assert json.loads(index)[member] == [path.stat().st_size,digest(path)]
        output = dict(archive=ref["sha256"], inventory=ref["inventory"],
                      trace_bytes=path.stat().st_size, trace_sha256=digest(path),
                      workspace_observation=block_writes.interval(before,after,"control","extract"),
                      qualification_credit=False, scope="historical h493 trace only")
        for mode in ("materialized","streamed"):
            output[mode] = json.loads(subprocess.check_output(
                [sys.executable,"-IB",__file__,mode,path],text=True))
        assert output["materialized"]["height_tip_sha256"] == output["streamed"]["height_tip_sha256"]
        return output


if __name__ == "__main__":
    assert __debug__ and sys.flags.isolated
    result = compare(Path(sys.argv[1])) if len(sys.argv)==2 else read(sys.argv[1],Path(sys.argv[2]))
    print(json.dumps(result,indent=2,sort_keys=True))
