"""Inactive private derivative. No owner session, networking or signing here.
The controller supplies a fresh private mailbox, exact H3 pins, independently
verified finality status and current native proof snapshots at each height.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from payment_edge_h3 import BASE, GUIDED_RENDER, H3_TIP, _exact, _pin


def source(base, original):
    _pin(base, BASE)
    import re
    if not re.fullmatch("wallet-[0-9a-f]{40}",original):
        raise ValueError("missing original account exclusion")
    s = base.decode()
    for old, new in [
        ('f["height"]==2','f["height"]==3'),
        ('(disposable or f["tip"]==CHAIN2)','f["tip"]=='+repr(H3_TIP)),
        ('info["walletFloor"]["height"]==2','info["walletFloor"]==self.p["walletFloor"]'),
        ('info["height"]>=2','info["height"] in (3,4,5)'),
        ('        self.snapshot()\n        value=parse(wire)',
         '        height=self.snapshot()[1]\n        value=parse(wire)'),
        ('            require(set(value)=={"body","proof"}',
         '''            require(height==3 and b["nonce"]==1 and p["account"]!='''+repr(original)+'''
                and b["valid_until"]==3+self.p["sponsorTTLBlocks"])
            require(set(value)=={"body","proof"}'''),
        ('            require(set(value)=={"body","signatures","proof","approvals"}',
         '''            require(kind=="pay" and height==4 and b["nonce"]==0 and b["valid_until"]==104
                    and b["actor"]!='''+repr(original)+''')
            require(set(value)=={"body","signatures","proof","approvals"}'''),
        ('            require(g["body"]["payload"]["account"]==b["actor"]',
         '''            require(g["body"]["nonce"]==1 and g["id"]==sha(canon({"body":g["body"],"proof":g["proof"]})))
            require(g["body"]["payload"]["account"]==b["actor"]''')
    ]:
        s = _exact(s,old,new)
    return s.encode()


def render(base_path, renderer, closed, modules, entrance, profile, out, ends_at, original):
    raw = Path(renderer).read_bytes()
    _pin(raw,GUIDED_RENDER)
    ns = {"__name__":"fresh_guided_renderer"}
    exec(compile(raw,str(renderer),"exec"),ns)
    edge = source(Path(base_path).read_bytes(),original)
    with TemporaryDirectory(dir=out.parent) as root:
        path = Path(root)/"gateway.py"
        path.write_bytes(edge)
        ns["BASE"] = sha256(edge).hexdigest()
        ns["render"](path,closed,modules,entrance,profile,out,ends_at=ends_at)
    return ns["BASE"]
