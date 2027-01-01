"""Verify both publication inventories against fixed release pins. No private inputs."""
from hashlib import sha256
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/"scripts"))
import internet_edition
import node_edition

PINS = {"node": "f065368ae198804647e422e0e4e38b9a4b515cdfb5e11bc8be62318e415ba0ec",
        "node-internet": "c7231f09e04fdf65739457c1d34cc76eedf0de720a0ccaeeabe7af8c1591d6d8"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(files, pin):
    digest = lambda raw: sha256(raw).hexdigest()
    require(digest(files["SHA256SUMS"]) == pin, "wrong outer pin")
    rows = [digest(b)+"  "+n for n, b in sorted(files.items()) if n != "SHA256SUMS"]
    require(files["SHA256SUMS"].decode().splitlines() == rows, "wrong inventory")
    for n, b in files.items():
        if n.endswith(".zip"):
            with ZipFile(BytesIO(b)) as z:
                require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), n)
                if "SHA256SUMS" in z.namelist():
                    verify({k: z.read(k) for k in z.namelist()}, digest(z.read("SHA256SUMS")))


def main(staged):
    for name, mod in (("node", node_edition), ("node-internet", internet_edition)):
        files = mod.publish(ROOT, lambda p,n: (p/n).read_bytes())
        verify(files, PINS[name])
        if staged:
            for key, raw in files.items():
                conn = HTTPConnection("127.0.0.1", 8765, timeout=60)
                try:
                    conn.request("GET", "/"+name+"/"+key)
                    r = conn.getresponse()
                    require(r.status == 200 and r.read(len(raw)+1) == raw, name+"/"+key)
                finally:
                    conn.close()
        else:
            other = mod.publish(ROOT, lambda p,n: (p/n).read_bytes())
            require(files == other, "second build")
        if name == "node":
            lineage = json.loads((Path(__file__).parent/"lineage.json").read_bytes())
            actual = {n:sha256(b).hexdigest() for n,b in files.items()}
            require(actual == lineage["integrated_sha256"], "provenance mismatch")
            require(sorted(n for n in actual if actual[n] != lineage["original_sha256"][n]) ==
                    ["SHA256SUMS", "provenance.json"], "changed user payload")
        else:
            with ZipFile(BytesIO(files[mod.DESKTOP])) as z:
                require(z.read("NODE.html")==files[mod.OFFLINE] and z.read(mod.NATIVE)==files[mod.NATIVE],
                        "portable package")
        print(json.dumps(dict(section=name, files=len(files), manifest=PINS[name], staged=staged)),flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] == ["--staged"])
