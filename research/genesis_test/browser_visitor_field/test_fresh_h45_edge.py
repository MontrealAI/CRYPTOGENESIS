"""Offline fixture. Arguments are measured companion directory and private render archive."""
import base64, json, sys, time, zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest import TestCase
import fresh_h45_edge as edge


def run(src, archive):
    t = TestCase()
    old = "wallet-"+"0"*40
    base = src/"gateway.py"
    m = ModuleType("offline_edge")
    exec(compile(edge.source(base.read_bytes(),old),"edge","exec"),m.__dict__)
    with TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        root = Path(tmp)
        for name in z.namelist():
            if name.startswith(("closed/","modules/")) and not name.endswith("/"):
                dest = root/name
                t.assertTrue(dest.resolve().is_relative_to(root))
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(z.read(name))
        pins = json.loads(z.read("historical-proof/pins.json"))
        profile = dict(origin="https://example.invalid",room="1"*64,readerPins=pins["readerPins"],
                       walletFloor=pins["walletFloor"],genesisSha256=m.GENESIS,
                       sponsorTTLBlocks=1,recipient="alice")
        out = root/"build"
        edge.render(base,src/"guided_render.py",root/"closed",root/"modules",src/"entrance.mjs",
                    profile,out,int(time.time())+300,old)
        t.assertTrue(all((out/f).is_file() for f in ("index.html","fr.html")))
        t.assertNotIn("visitorReturn",json.loads((out/"build.json").read_bytes())["profile"])
        app = m.App.__new__(m.App)
        app.p = profile
        app.mailbox = root
        app.status_dir = root
        height = 3
        app.snapshot = lambda: (None,height,None)
        sig = {k:base64.b64encode(bytes(n)).decode() for k,n in
               [("ml-dsa-65",3309),("slh-dsa-sha2-128f",17088)]}
        policy = dict(keys={k:"fixture" for k in sig},threshold=2,version=1)
        new = "wallet-"+m.sha(m.canon(policy))[:40]
        body = dict(protocol=1,chain_id=profile["readerPins"]["chain"],policy_version=1,
                    kind="sponsor_account",actor="sponsor",nonce=1,valid_until=4,
                    payload=dict(account=new,policy=policy,amount=100,fee=14))
        grant = lambda b: app.operation("grant",m.canon(dict(body=b,proof=sig)))
        for change in (dict(nonce=0),dict(valid_until=5),dict(payload=dict(body["payload"],account=old))):
            with t.assertRaises(ValueError):
                grant(body|change)
        g = grant(body)
        payment = dict(body=dict(body,kind="transfer",actor=new,nonce=0,valid_until=104,
                       payload=dict(to="alice",amount=7,fee=9)),signatures=sig,proof={},approvals={})
        pay = lambda: app.operation("pay",m.canon(payment))
        with t.assertRaises(ValueError):
            pay()
        height = 4
        with t.assertRaises(ValueError):
            grant(body)
        with t.assertRaises(ValueError):
            pay()
        (root/(g["id"]+".json")).write_bytes(m.canon(dict(g,status="Finalized")))
        payment["body"]["actor"] = old
        with t.assertRaises(ValueError):
            pay()
        payment["body"]["actor"] = new
        t.assertEqual(pay()["status"],"Pending")
        height = 5
        with t.assertRaises(ValueError):
            pay()
        print("EN/FR render and private slot sequencing PASS. No signatures or finality tested.")


if __name__=="__main__":
    run(Path(sys.argv[1]),sys.argv[2])
