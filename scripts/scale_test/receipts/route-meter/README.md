# Archive meter control · single-host TEST

The host is a development filesystem. No campaign ran. The [original adverse archive](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49015875901/artifacts/16638568144) is an input for a packing test only. Its existing h493 disposition is unchanged. The live 250 a3 workflow uses its original code.

* [231 isolated-environment checks](checks.txt) exercised the registered suite including eight archive checks. The altered and missing file controls intentionally create failed readbacks.
* [Local reconstruction](readback.jsonl) covered 1,570 original files and the inventory, 204 data parts, one catalog, one manifest and 14 deterministic grouped ZIPs. Each provisional output was verified before consumption. The receipt gives the original ZIP pin, inventory pin, every group size and digest, temporary allocated bytes and elapsed nanoseconds. The output allocated bytes omit directory metadata. Concurrent background writes may affect the sampled filesystem delta.
* Producer copies occupied 426,713,088 file bytes on disk. The unpacked parts and verified copy occupied 429,023,232 file bytes. Both sets were retained together until comparison. The sampled filesystem drop across the whole test was 923,369,472 B. The two groups of measurements overlap.
* No network transfer or independent consensus replay was timed by this local test. Use the respective hosted logs for service evidence. Check the original [h47 hosted transport](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49020151609) separately.

To reproduce, check SHA256SUMS here. From repository root run the unittest command in scripts/scale_test/ladder_install.sh under the pinned environment. With the original ZIP downloaded as ../h493.zip, use the original wheel in the isolated interpreter and a separate scratch location with sufficient disk. Run the following in that interpreter with -IB from the repository root. Compare the inventory, original hash and group pins. Disk usage and intervals vary by machine.

```python
from pathlib import Path
import sys,zipfile,json
sys.path.insert(0,str(Path("scripts/scale_test").resolve()))
import route_stage as r
import exact_ladder as e
import tempfile,os
from time import monotonic_ns
from hashlib import sha256
ref=e.recovery_basis()["adverse"]
z=Path("../h493.zip")
assert r.ladder_index.digest(z)==ref["sha256"] and z.stat().st_size==ref["bytes"]
with tempfile.TemporaryDirectory(dir=Path("..").resolve()) as out:
    root=Path(out)
    public=root/"public"
    with zipfile.ZipFile(z) as arch:
        assert not arch.testzip()
        arch.extractall(public)
    pin=ref["inventory"]
    r.ladder_index.index(public,pin)
    size=sum(f.stat().st_size for f in public.rglob("*") if f.is_file())
    cfg=r.budget.layout(size,250,16781129)
    os.environ["RUNNER_TEMP"]=str(root)
    r.reserve(public,"calibrate",**r.budget.current_stream(size,cfg))
    with r.route_meter.sample(root,"staging_control") as stage:
        indexed=r.package(public,root/"parts",root/"groups",pin,cfg)
        clock=r.restore(root/"groups",root/"restored-parts",root/"copy",indexed,pin)
        assert r.ladder_index.index(root/"copy",pin)==pin
        assert r.ladder_index.index(public,pin)==pin
        actual={}
        for label in ("parts","groups","restored-parts","copy"):
            files=[p for p in (root/label).rglob("*") if p.is_file()]
            actual[label]=dict(logical=sum(p.stat().st_size for p in files),allocated=sum(p.stat().st_blocks*512 for p in files),files=len(files))
        assert indexed["staging"]["output_allocated_bytes"] == sum(actual[x]["allocated"] for x in ("parts","groups"))
        assert clock["staging"]["output_allocated_bytes"] == sum(actual[x]["allocated"] for x in ("restored-parts","copy"))
        assert indexed["pin"]=="cc40281ab9e43b750e7a06d5ccf626257d21ffab7a1e5ad157690dcbb7658642"
    print(json.dumps(dict(scope="historical h493 - local route only",qualification_credit=False,
        sha256=ref["sha256"],inventory=pin,stage=stage,actual=actual,receipt=indexed,restore=clock),sort_keys=True))
```
