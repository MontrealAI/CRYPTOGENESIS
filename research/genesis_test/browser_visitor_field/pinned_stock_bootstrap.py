"""Authenticate one exact inactive stock release before enabling native imports."""
from hashlib import sha256
from pathlib import Path
import importlib.machinery,json,sys

STOCK_MANIFEST="37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626"
STOCK_RUNTIME="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
STOCK_FILES=1448

def need(ok):
    if not ok:raise RuntimeError("authenticated original stock bootstrap was not verified")
def h(b):return sha256(b).hexdigest()

def attach_stock_baseline(expected_kit=None):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    exe=Path(sys.executable).resolve(strict=True)
    root=exe.parents[2]
    need(exe==root/"python/bin/python3.12")
    if expected_kit is not None:
        need(Path(expected_kit).resolve(strict=True)==root)
    m=root/"MANIFEST.json"
    need(m.is_file() and not m.is_symlink())
    raw=m.read_bytes()
    need(h(raw)==STOCK_MANIFEST)
    j=json.loads(raw)
    need(j["activation"] is False and j["authority"] is None and j["genesis"] is None
         and j["runtime"]==STOCK_RUNTIME)
    found={}
    for p in root.rglob("*"):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()))
        if p.is_file() and p!=m:found[str(p.relative_to(root))]=h(p.read_bytes())
    need(len(found)==STOCK_FILES and found==j["files"])
    base=root/"candidate/baseline"
    need(base.is_dir() and (base/"cryptogenesis/__init__.py").is_file()
         and (base/"qualification").is_dir() and not (base/"qualification/__init__.py").exists())
    for k,o in tuple(sys.modules.items()):
        if k.partition(".")[0] not in {"cryptogenesis","qualification"}:continue
        f=getattr(o,"__file__",None)
        if not f and k=="qualification":
            # Support a stock namespace only when its exact path was
            # already bound to this identical measured directory.
            need(list(getattr(o,"__path__",[]))==[str(base/"qualification")])
        else:
            need(bool(f) and Path(f).resolve().is_relative_to(base))
    if str(base) in sys.path:sys.path.remove(str(base))
    sys.path.insert(0,str(base))
    c=importlib.machinery.PathFinder.find_spec("cryptogenesis")
    q=importlib.machinery.PathFinder.find_spec("qualification")
    need(c is not None and c.origin==str(base/"cryptogenesis/__init__.py") and q is not None
         and q.origin is None and list(q.submodule_search_locations)==[str(base/"qualification")])
    return root,base

def verify_stock_only():
    import cryptogenesis.ledger,cryptogenesis.history
    from qualification.unified_rules import StandardNativeLedger
    need(StandardNativeLedger is not None)
    print("PASS: authenticated 1448-file original runtime; exact native imports; inactive")
