"""Assemble only pinned public overlay files into a fresh private directory."""
import hashlib,sys,os,json,stat
from pathlib import Path

def assemble(manifest,expected,dest,roots):
    raw=manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("manifest hold")
    selected={}
    for name,want in json.loads(raw)["files"].items():
        p=Path(name)
        if p.parent not in (Path("."),Path("public")) or p.suffix not in (".py",".mjs"):
            raise ValueError("path hold")
        for root in roots:
            f=root/p.name
            if not f.is_file() or f.is_symlink() or f.stat().st_size>2**20:continue
            data=f.read_bytes()
            if hashlib.sha256(data).hexdigest()==want:
                selected[p]=data
                break
        else:raise ValueError("missing pinned source "+name)
    os.umask(0o077)
    dest.mkdir(mode=0o700)
    (dest/"public").mkdir(mode=0o700)
    for p,data in selected.items():
        with (dest/p).open("xb") as f:f.write(data)
        if (dest/p).read_bytes()!=data:raise ValueError("overlay readback hold")
    print("PUBLIC OVERLAY MATCH",len(selected),"files | no activation")
if __name__=="__main__":
    assemble(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),list(map(Path,sys.argv[4:])))
