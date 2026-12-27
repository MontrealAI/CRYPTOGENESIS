"""Build an isolated review overlay. Never edit the supplied candidate."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"browser_visitor_service"/"renewal_review"))
from build_candidate import read, names, need, sha

BASE = "d9ce1f50cb61c048bb8f28f35acbd64fc2c3fa62d0915e0514c1a891ed5c1d54"


def assemble(build, dest):
    prior = json.loads(read(build/"candidate.json",BASE))
    need(prior["live"] is False and prior["signing"] is False)
    old = build/"overlay"
    need(len(prior["files"]) == 37 and names(old) == set(prior["files"]))
    files = {name:read(old/name,pin) for name,pin in prior["files"].items()}
    target = "community_window.py"
    src = files[target].decode()
    def replace(a,b):
        nonlocal src
        need(src.count(a)==1)
        src = src.replace(a,b)
    replace("class LocalOwner:", (HERE/"match.py").read_text()+"\n\nclass LocalOwner:")
    replace("        self.admission = CommunityH5Admission(", """        quiet_owner_databases(directory, first_window=head.height == 5)
        frozen = deepcopy(evidence())
        def source():
            return frozen if frozen is not None else evidence()
        self.admission = CommunityH5Admission(""")
    replace("tip_at=lambda height:evidence()", "tip_at=lambda height:source()")
    replace("read_history=evidence,", "read_history=source,")
    replace("        self.gate.reconcile(head,entries)", """        self.gate.reconcile(head,entries)
        match_certified_journals(directory,scope,head,frozen,seen)
        frozen = None
        window.guard()""")
    need(src.index("match_certified_journals(directory,scope") < src.index('check(claim("window"') < src.index("window.once(unlock)"))
    need(src.index("quiet_owner_databases(directory, first_window=") < src.index("self.admission = CommunityH5Admission("))
    files[target] = src.encode()
    dest.mkdir(mode=0o700)
    for name,data in files.items():
        if name.endswith(".py"):
            compile(data,name,"exec")
        out = dest/name
        out.parent.mkdir(exist_ok=True)
        with out.open("xb") as stream:
            stream.write(data)
    pins = {n:sha((dest/n).read_bytes()) for n in files}
    need(names(dest)==set(files) and [n for n in pins if pins[n]!=prior["files"][n]] == [target])
    return sha(json.dumps(dict(base=BASE,files=pins,live=False,signing=False),sort_keys=True).encode())
