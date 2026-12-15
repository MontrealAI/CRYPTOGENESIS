"""Build an isolated qualification input from the retained, public-safe desktop history."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inspect_chain import verify
raw=Path(sys.argv[1])
ref=Path(__file__).resolve().parents[1]/"phone2"
anchor=json.loads((ref/"bootstrap.json").read_bytes())
root=json.loads((ref/"verified.json").read_bytes())["root"]
def read(k):return json.loads((raw/k).read_bytes())
v=verify(raw,root,anchor)
manifest=read(root)
p=read(manifest["profile"])
for f in ("seals","receipts","checkpoints"):
    p[f]=[read(k) for k in manifest[f]]
print(json.dumps(dict(history=p,anchor=anchor,tip=v["tip"],root=root),separators=(',',':')))
