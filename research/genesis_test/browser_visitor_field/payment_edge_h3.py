"""Payment-only derivative of the previously reviewed private HTTPS edge.

Preparation only. The original edge owns HTTP/TLS, cookie enforcement, read
allowlists, snapshot hashes and the exclusive mailbox. Reuse only the measured
base. The operator must independently authenticate the actual restored H3,
retained grant mailbox, origin, proof publisher, and cutoff before activation.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

BASE = "164cded503a54b4e99c0d0f3a7cc7ff35174d7d863ebc5365c4a1df41ffaa9d8"
GUIDED_RENDER = "17f38fc7f256715672379e7d54bb092706429df2e5dcb1d1c2ebcd926cf734f3"
H3_TIP = (
    "0acc258fcc7daeba04d5abf8123a2985b11ce5d96953ca921133e31ec63da4985deb10f07072e9a3581e7ce24eef2871:"
    "35fb72f310860d449c954e5bf7e354dacd5ef105a59579ecc0e09c31aa313f963fd4487f5c34ce3282bfe28cab21a2fe"
)


def _exact(text, old, new):
    if text.count(old) != 1:
        raise ValueError("the reviewed source shape changed")
    return text.replace(old, new)


def _pin(raw, expected):
    if sha256(raw).hexdigest() != expected:
        raise ValueError("unreviewed gateway source")


def edge_source(base):
    _pin(base, BASE)
    s=base.decode("utf-8")
    s=_exact(s,"f[\"height\"]==2","f[\"height\"]==3")
    s=_exact(s,"f[\"tip\"]==CHAIN2","f[\"tip\"]=="+repr(H3_TIP))
    s=_exact(s,'info["walletFloor"]["height"]==2','info["walletFloor"]==self.p["walletFloor"]')
    s=_exact(s,'info["height"]>=2','info["height"] in (3,4)')
    s=_exact(s,'        self.files=manifest["files"]','''        self.returned=manifest["returningWallet"]
        require(set(self.returned)=={"account","id"} and full(ACCOUNT,self.returned["account"])
                and full(H,self.returned["id"]))
        self.files=manifest["files"]''')
    s=_exact(s,'        self.snapshot()\n        value=parse(wire)','''        require(kind=="pay" and self.snapshot()[1]==3)
        value=parse(wire)''')
    s=_exact(s,'and integer(b["nonce"]) and b["nonce"]>=0 and integer(b["valid_until"]))',
             'and integer(b["nonce"]) and b["nonce"]==0 and integer(b["valid_until"]))')
    s=_exact(s,'            require(g["body"]["payload"]["account"]==b["actor"] and self.status(g["id"])["status"]=="Finalized")',
             '''            require(g["id"]==self.returned["id"]
                    and g["body"]["payload"]["account"]==self.returned["account"]==b["actor"]
                    and self.status(g["id"])["status"]=="Finalized")''')
    # The inherited grant branch and helper are unreachable from this edge.
    return _exact(s,'("/session","/operations/grant","/operations/pay")',
                    '("/session","/operations/pay")').encode("utf-8")


def load_edge(base_path):
    """Load a measured derivative; no listener is constructed by this call."""
    m=ModuleType("payment_only_h3_edge")
    exec(compile(edge_source(Path(base_path).read_bytes()),str(base_path),"exec"),m.__dict__)
    return m


def render(base_path, guided_render_path, closed, old_modules, guided_source, profile,
           out, *, ends_at, verified_binding, disposable=False):
    """Render a fresh private returning-wallet build; never open a listener."""
    m=load_edge(base_path)
    src=Path(guided_render_path).read_bytes()
    _pin(src,GUIDED_RENDER)
    ns={"__name__":"payment_only_guided_renderer"}
    exec(compile(src,str(guided_render_path),"exec"),ns)
    returned=verified_binding["visitor_return"]
    if (set(verified_binding)!={"visitor_return","native_grant_txid"}
        or not m.full(m.H,verified_binding["native_grant_txid"])
        or verified_binding["native_grant_txid"]==returned["id"]):
        raise ValueError("need separately verified original grant binding")
    out=Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    with TemporaryDirectory(prefix=".return-h3-",dir=out.parent) as tmp:
        p=Path(tmp)/"edge.py";changed=edge_source(Path(base_path).read_bytes())
        p.write_bytes(changed)
        ns["BASE"]=sha256(changed).hexdigest()
        staged=Path(tmp)/"bundle"
        ns["render"](p,closed,old_modules,guided_source,profile,staged,ends_at=ends_at,
                     disposable=disposable,visitor_return=returned)
        js=staged/"verify.js"
        before=js.read_bytes()
        after=_exact(before.decode("utf-8"),
          "grant:proof=>browserOperation('grant',JSON.stringify(proof))",
          "grant:async ()=>{throw Error('This returning-wallet trial cannot request TEST')}").encode()
        js.write_bytes(after)
        for name in ("index.html","fr.html"):
            page=staged/name
            page.write_text(_exact(page.read_text(),ns["sri"](before),ns["sri"](after)))
        manifest=m.parse((staged/"build.json").read_bytes())
        manifest["returningWallet"]=returned
        for name in ("verify.js","index.html","fr.html"):
            manifest["files"][name]=m.sha((staged/name).read_bytes())
        wire=m.canon(manifest)
        (staged/"build.json").write_bytes(wire)
        if out.exists() or out.is_symlink():
            raise FileExistsError(out)
        staged.rename(out)
    return m.sha(wire)
