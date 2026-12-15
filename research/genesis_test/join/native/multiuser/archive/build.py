"""Build an empty static directory from authenticated public fixtures only."""
import base64
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from reader import check, require, port, canonical

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
WEB = BASE.parent / "web"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def cid(raw):
    return "b" + base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(raw).digest()).decode().lower().rstrip("=")


def read(path):
    return json.loads(path.read_bytes())


def build(out):
    out.mkdir(exist_ok=True)
    require(not any(out.iterdir()), "use an empty output directory")
    files = read(WEB.parent/"app.json")["files"]
    require(cid(json.dumps(dict(schema="join-native-app-1",files=files),
                           separators=(",",":")).encode()) ==
            "bafkreibtrx2wyqnrwpsr7vbpkycmn7tl7rswqnbnnppzh7dnxgxvqfab4y", "baseline")
    for name, item in files.items():
        if name in ("core.zip", "port.py", "pq.js") or name.startswith("py/"):
            raw = (WEB/name).read_bytes()
            require(sha(raw) == item["sha256"], name)
            (out/name).parent.mkdir(exist_ok=True)
            (out/name).write_bytes(raw)
    for name in ("reader.py", "index.html", "style.css", "app.js", "verify.js"):
        shutil.copyfile(HERE/name, out/name)
    archive = BASE/"proofs.zip"
    require(sha(archive.read_bytes()) ==
            "25f6572ffcd64641d9f6995047ae32cdb25cd461416e1f8f6b0e81b1ac80ea28", "proof pack")
    catalog = {}
    blocks = out/"blocks"
    blocks.mkdir()

    def put(raw):
        key = cid(raw)
        require(len(raw) <= 1048576, "raw block budget")
        (blocks/key).write_bytes(raw)
        return key

    with zipfile.ZipFile(archive) as z:
        for kind, folder in (("overlap", BASE/"phone2"), ("prior", BASE), ("jobs", BASE/"candidate")):
            if kind == "jobs":
                record = json.loads(z.read("offline/eleven.json"))
                data = record["history"]
                control = read(folder/"control.json")
                pin = dict(chain=control["chain"], pin=control["pin"], head=control["checkpoint1"],
                           tip=record["states"][1]["tip"], height=11, last=control["tip"])
                manifest = dict(schema="join-job-archive-1",
                                profile=put(canonical({k:v for k,v in data.items()
                                                       if k not in ("seals","checkpoints")})))
                for k in ("seals", "checkpoints"):
                    manifest[k] = [put(canonical(v)) for v in data[k]]
                root = put(canonical(manifest))
            else:
                known = read(folder/"verified.json")
                pin = read(folder/"bootstrap.json")
                pin = {k:pin[k] for k in ("chain","pin","head","tip")}
                pin.update(height=known["height"], last=known["tip"])
                root = known["root"]

                def get(key):
                    raw = z.read(kind+"/"+key)
                    require(put(raw) == key, "bad block")
                    return json.loads(raw)

                manifest = get(root)
                data = get(manifest["profile"])
                for k in ("seals","checkpoints","receipts"):
                    data[k] = [get(key) for key in manifest[k]]
            pin.update(kind=kind, genesis=port.digest(data["genesis"]), root=root)
            result = check(data, pin)
            if kind == "jobs":
                require(pin["genesis"] == control["genesis"] and result["balances"] == control["final"], "control")
                for event, ref in zip(result["events"], control["covered"], strict=True):
                    require(all(event[k] == ref[k] for k in ("state","settlement","escrow","votes")), "control row")
            pin["expected"] = port.digest(result)
            pin["ids"] = [e["id"] for e in result["events"]]
            pin["prefixes"] = []
            if kind != "jobs":
                for i in range(1,pin["height"]+1):
                    prefix = {k:(v[:i] if isinstance(v,list) else v) for k,v in manifest.items()}
                    pin["prefixes"].append(cid(canonical(prefix)))
                require(pin["prefixes"][-1] == root, "prefix")
            catalog[kind] = pin
            print(kind, root, pin["expected"], result["fees"], len(result["probes"]), flush=True)
    # Publish only the certified 21-block prefix, before any guest Wasm.
    evidence = BASE/"flagship"/"evidence"
    descriptor = read(evidence/"continuity.json")
    with zipfile.ZipFile(evidence/"blocks.zip") as z:
        def read_block(key):
            raw = z.read(key)
            require(put(raw) == key, "continuity block")
            return json.loads(raw)
        root = descriptor["roots"][20]
        manifest = read_block(root)
        data = read_block(manifest["profile"])
        for key in ("seals","checkpoints","receipts"):
            data[key] = [read_block(k) for k in manifest[key]]
        pin = {k:descriptor["anchor"][k] for k in ("chain","pin","head","tip")}
        pin.update(kind="continuity",height=21,root=root,genesis=descriptor["genesis"],
                   last=descriptor["tip21"],prefixes=descriptor["roots"][:21])
        result = check(data,pin)
        pin["ids"] = [e["id"] for e in result["events"]]
        for i, prefix in enumerate(pin["prefixes"],1):
            require(cid(canonical({k:(v[:i] if isinstance(v,list) else v)
                                    for k,v in manifest.items()})) == prefix, "prefix")
        pin["expected"] = port.digest(result)
        catalog["continuity"] = pin
        print("continuity", root, pin["expected"], result["fees"], flush=True)
    (out/"catalog.json").write_bytes(canonical(catalog))
    (out/"verify.js").write_text((out/"verify.js").read_text().replace("CATALOG_SHA",sha(canonical(catalog))))
    sums = "".join(sha(f.read_bytes())+"  "+f.relative_to(out).as_posix()+"\n"
                   for f in sorted(out.rglob("*")) if f.is_file())
    (out/"SHA256SUMS").write_text(sums)
    print("SHA256SUMS", sha(sums.encode()))


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
