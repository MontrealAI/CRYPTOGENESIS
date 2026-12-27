"""Linux, disposable TEST only. No signing key or live data enters a worker."""
import os
import sys
import tempfile
import sqlite3
import json
import subprocess
import time
import shutil
from contextlib import closing, ExitStack
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve()
sys.path.insert(0,str(HERE.parent))
from assemble import assemble, need
import lab_ledger as f
from lab_ledger import port, ledger, wire
from cryptogenesis.codec import canonical, loads


def setup(overlay):
    sys.path.insert(0,str(overlay))
    import community_window as m
    from public_visitor_admission import PublicVisitorAdmission
    from community_grant_gate import GrantGate
    need(Path(m.__file__).resolve()==overlay/"community_window.py")
    return m,PublicVisitorAdmission,GrantGate


def denied(fn):
    try:
        fn()
    except (ValueError, OSError, sqlite3.Error):
        return
    raise AssertionError("expected HOLD")


def forbidden(*args):
    raise AssertionError("unexpected signer or submission callback")


def admission(cls,root,scope,payload,pins,sign=forbidden,submit=forbidden):
    parsed = port.decode_parts(payload)
    h = port.Reader(parsed,pins).current
    data = {k:parsed[k] for k in ("policy","seals","checkpoints")}
    service = cls(root/"public.sqlite",scope=scope,expected_scope_sha256=port.digest(scope),
            verified_view=lambda:h,tip_at=lambda n:data["checkpoints"][n-1]["statement"]["block_id"],
            read_history=lambda:data,sign_sponsor=sign,enqueue_once=submit)
    return service,h,data


def exclusive(path,raw):
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    fd = os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def child(overlay,root,mode,index):
    m,cls,gate = setup(overlay)
    packet = json.loads((root/("next-"+index if mode=="contest" else "fixture")).read_bytes())
    scope,req = packet["scope"],packet["request"]
    body = req["body"]
    ordinal = str(body["nonce"])
    def sign(message):
        need(message == ledger.tx_message(body))
        # Simulate only the durable writes for the disposable profile.
        # Do not substitute a test identity into the live H5 gate.
        with closing(gate(root).connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO reservations VALUES (?,?,?,?)",
                       (body["nonce"],body["payload"]["account"],port.digest(req),int(time.time())))
        if mode=="reserve":
            os._exit(31)
        exclusive(root/("sponsor-"+ordinal+".claim"),canonical(dict(scope=port.digest(scope),kind="sponsor",
                                                      slot=ordinal,ref=port.digest(body))))
        if mode=="claim":
            os._exit(32)
        print("SIGN",flush=True)
        result = json.loads(sys.stdin.buffer.readline())
        if mode=="signed":
            os._exit(33)
        return result
    def submit(raw):
        if mode=="commit":
            os._exit(34)
        exclusive(root/("second" if mode=="contest" else "outbox"),raw)
        os._exit(35)  # simulate a lost reply after enqueue
    api,_,_ = admission(cls,root,scope,packet["payload"],packet["pins"],sign,submit)
    print("READY",flush=True)
    need(sys.stdin.buffer.readline()==b"go\n")
    try:
        txid = api.grant(canonical(req))
    except sqlite3.IntegrityError:
        if mode!="blocked":
            raise
        print("HELD",flush=True)
        return
    except ValueError as error:
        if mode!="contest" or str(error)!="sponsor nonce already reserved; reconcile first":
            raise
        print("HELD",flush=True)
        return
    need(mode in ("race","recheck"))
    print("KNOWN "+txid,flush=True)


def launch(overlay,root,mode,lab,req,count=1):
    env = {k:os.environ[k] for k in ("PATH","FIXTURE_RUNTIME","CRYPTOGENESIS_BUNDLED_LIBCRYPTO")}
    with ExitStack() as stack:
        def finish(p):
            if p.poll() is None:
                p.kill()
            p.wait(timeout=10)
            p.stdin.close()
            p.stdout.close()
        ps = []
        for index in range(count):
            p = subprocess.Popen([sys.executable,"-ISBu",str(HERE),str(overlay),str(root),mode,str(index)],
                                 env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            stack.callback(finish,p)
            ps.append(p)
        need(all(p.stdout.readline()==b"READY\n" for p in ps))
        for p in ps:
            p.stdin.write(b"go\n")
            p.stdin.flush()
        import selectors
        signs, known, held = 0, [], 0
        with selectors.DefaultSelector() as selector:
            for p in ps:
                selector.register(p.stdout,selectors.EVENT_READ,p)
            while selector.get_map():
                events = selector.select(timeout=30)
                need(events)
                for key,_ in events:
                    p = key.data
                    line = p.stdout.readline()
                    if not line:
                        selector.unregister(p.stdout)
                    elif line==b"SIGN\n":
                        need(mode in ("signed","commit","race","contest") and signs==0)
                        selected = req[ps.index(p)] if mode=="contest" else req
                        sig = f.wallet.sign_message(f.c,lab._sponsor,ledger.tx_message(selected["body"]))
                        p.stdin.write(canonical(sig)+b"\n")
                        p.stdin.flush()
                        signs += 1
                    elif line.startswith(b"KNOWN "):
                        known.append(line.decode().strip().split()[1])
                    elif line==b"HELD\n":
                        held += 1
                    else:
                        raise AssertionError("worker protocol")
        exits = sorted(p.wait(timeout=10) for p in ps)
        need(signs==int(mode in ("signed","commit","race","contest")))
        if mode=="race":
            need(exits==[0]*(count-1)+[35] and len(known)==count-1 and len(set(known))==1)
        elif mode=="contest":
            need(exits==[0]*(count-1)+[35] and held==count-1 and not known)
        elif mode=="blocked":
            need(exits==[0] and held==1 and not known)
        elif mode=="recheck":
            need(exits==[0] and len(known)==1)
        else:
            need(exits==[dict(reserve=31,claim=32,signed=33,commit=34)[mode]])
        return known


def main(build,work):
    overlay = work/"overlay"
    pin = assemble(build,overlay)
    need(pin=="d6bd028d1ccfecb9b37f2f4d06633f90b58cfca21e72c8c56895f9ecf5b5fed1")
    need(pin==assemble(build,work/"repeat"))
    print("PASS identical inactive 37-file overlays",pin)
    m,cls,gate = setup(overlay)
    lab = f.Lab()
    lab.renew()
    bank = lab.head.state["accounts"]["sponsor"]
    scope = dict(profile=cls.profile_name,chain=lab.chain,floor_height=5,floor_tip=lab.head.tip,
                sponsor_policy_sha256=port.digest(bank["policy"]),ttl_blocks=12,
                witness_policy_pin=lab._profile["pin"],tranche=dict(sponsor="sponsor",amount=25,
                fee=14,first_nonce=2,max_grants=100,reserve=5671))
    def inspect(root):
        api,h,data = admission(cls,root,scope,lab.payload(),lab.reader_pins())
        seen = api._historical_floor()[0]
        def check():
            m.match_certified_journals(root,scope,h,data,seen)
        return api,check
    for mode in ("reserve","claim","signed","commit","race"):
        # Each failure scenario uses its own disposable sponsor and chain.
        if mode!="reserve":
            lab = f.Lab()
            lab.renew()
            scope = dict(scope,chain=lab.chain,floor_tip=lab.head.tip,
                         witness_policy_pin=lab._profile["pin"],
                         sponsor_policy_sha256=port.digest(lab.head.state["accounts"]["sponsor"]["policy"]))
        keys = f.fresh()
        body = lab._registration(port.policy(keys),25)
        req = dict(body=body,proof=f.wallet.sign_message(f.c,keys,ledger.proof_message(body)))
        root = work/mode
        root.mkdir(mode=0o700)
        gate(root,initialize=True)
        api,check = inspect(root)
        check()
        exclusive(root/"fixture",json.dumps(dict(scope=scope,payload=lab.payload(),
                              pins=lab.reader_pins(),request=req)).encode())
        known = launch(overlay,root,mode,lab,req,8 if mode=="race" else 1)
        api,check = inspect(root)
        denied(check)
        if mode!="race":
            need(not (root/"outbox").exists())
            if mode=="commit":
                txid, = launch(overlay,root,"recheck",lab,req)
                need(api.status(txid)==dict(id=txid,status="Unknown"))
            else:
                launch(overlay,root,"blocked",lab,req)
            need(not (root/"outbox").exists())
            print("PASS crash at",mode,"restart held, no new signature or submission")
    raw = (root/"outbox").read_bytes()
    tx = loads(raw)
    txid = port.transaction_id(tx)
    need(known==[txid]*7 and api.status(txid)["status"]=="Unknown")
    need(lab._include(tx)==txid)
    api,check = inspect(root)
    check()
    need(api.status(txid)["status"]=="Finalized")
    need(launch(overlay,root,"recheck",lab,req)==[txid])
    print("PASS eight contenders, one signature, one enqueue, H6 certified, restart matched without resending")
    actor = body["payload"]["account"]
    pay = f.signed(keys,lab.head.transaction("transfer",actor,dict(to=lab.recipient,amount=7,fee=9)))
    api,_,_ = admission(cls,root,scope,lab.payload(),lab.reader_pins(),submit=lambda b:exclusive(root/"payment",b))
    payment = api.payment(canonical(pay))
    need(lab._include(loads((root/"payment").read_bytes()))==payment)
    api,check = inspect(root)
    check()
    need(api.status(payment)["status"]=="Finalized" and lab.head.state["accounts"][actor]["balance"]==9)
    print("PASS H7 transfer, exact receipts and journal, visitor 9 TEST, supply 10000")
    _,_,api_data = admission(cls,root,scope,lab.payload(),lab.reader_pins())
    seen_ids = api._historical_floor()[0]
    tests = [
        ("public-00001.sqlite","UPDATE reservations SET request=?",("0"*64,)),
        ("public-00001.sqlite","UPDATE reservations SET account=?",(lab.recipient,)),
        ("public-00001.sqlite","DELETE FROM reservations",()),
        ("public.sqlite","UPDATE grant_nonce SET txid=?",(payment,)),
        ("public.sqlite","UPDATE journal SET signed=x'00' WHERE slot LIKE 'grant:%'",()),
        ("public.sqlite","UPDATE journal SET intent=x'00' WHERE slot LIKE 'grant:%'",()),
        ("public.sqlite","DELETE FROM journal WHERE slot LIKE 'pay:%'",()),
        ("public.sqlite","UPDATE starter_tranche SET pin='bad'",()),
        ("public.sqlite","UPDATE public_scope SET pin='bad'",())]
    for index,(name,sql,params) in enumerate(tests):
        copy = work/("mutant-"+str(index))
        shutil.copytree(root,copy)
        with closing(sqlite3.connect(copy/name)) as db, db:
            need(db.execute(sql,params).rowcount==1)
        denied(lambda:m.match_certified_journals(copy,scope,lab.head,api_data,seen_ids))
    for index in range(3):
        copy = work/("claim-"+str(index))
        shutil.copytree(root,copy)
        claim = copy/"sponsor-2.claim"
        if index==0:
            claim.unlink()
        elif index==1:
            claim.write_bytes(b"x"*claim.stat().st_size)
        else:
            os.link(claim,copy/"other-link")
        denied(lambda:m.match_certified_journals(copy,scope,lab.head,api_data,seen_ids))
    check()
    print("PASS twelve inconsistent stores refused, intact source still matched")

    # Carry the exact same journals forward. Eight fresh public requests use
    # the next sponsor nonce. Each worker sees only its own public request.
    with closing(gate(root).connect()) as db:
        accepted, = db.execute("SELECT max(accepted) FROM reservations").fetchone()
    while int(time.time()) <= accepted:
        time.sleep(.05)
    requests = []
    for index in range(8):
        key = f.fresh()
        b = lab._registration(port.policy(key),25)
        need(b["nonce"]==3)
        requests.append(dict(body=b,proof=f.wallet.sign_message(f.c,key,ledger.proof_message(b))))
        exclusive(root/("next-"+str(index)),json.dumps(dict(scope=scope,payload=lab.payload(),
                  pins=lab.reader_pins(),request=requests[-1])).encode())
    names = {r["body"]["payload"]["account"] for r in requests}
    need(len(names)==8 and actor not in names)
    launch(overlay,root,"contest",lab,requests,8)
    denied(check)  # durable enqueue, certified history still at H7
    next_item = loads((root/"second").read_bytes())
    winner = next_item["body"]["payload"]["account"]
    need(winner in names and dict(body=next_item["body"],proof=next_item["proof"]) in requests)
    second_id = lab._include(next_item)
    need(len({txid,payment,second_id})==3)
    current,ready = inspect(root)
    ready()
    for operation in (txid,payment,second_id):
        need(current.status(operation)==dict(id=operation,status="Finalized"))
    accounts = lab.head.state["accounts"]
    need(lab.head.height==8 and accounts["sponsor"]["nonce"]==4 and
         accounts["sponsor"]["balance"]==9493 and accounts[actor]["balance"]==9 and
         accounts[winner]["balance"]==25 and set(accounts).intersection(names)=={winner} and
         sum(v["balance"] for v in accounts.values())==10000)
    print("PASS H8 eight distinct wallets, seven held, one grant, all three post-floor receipts verified")
    # Substitutions use real, finalized identifiers and account names. Counts,
    # membership and ordinal continuity alone would not detect these swaps.
    _,_,at_eight = admission(cls,root,scope,lab.payload(),lab.reader_pins())
    ids = current._historical_floor()[0]
    for index,(name,table,field) in enumerate((
        ("public.sqlite","grant_nonce","txid"),
        ("public-00001.sqlite","reservations","account"),
        ("public-00001.sqlite","reservations","request"))):
        copy = work/("swap-"+str(index))
        shutil.copytree(root,copy)
        with closing(sqlite3.connect(copy/name)) as db, db:
            left,right = [r[0] for r in db.execute("SELECT "+field+" FROM "+table+" ORDER BY nonce")]
            for n,value in ((2,"swap"),(3,left),(2,right)):
                db.execute("UPDATE "+table+" SET "+field+"=? WHERE nonce=?",(value,n))
            need(db.execute("PRAGMA integrity_check").fetchone()==("ok",))
        denied(lambda:m.match_certified_journals(copy,scope,lab.head,at_eight,ids))
    ready()
    print("PASS three cross-grant swaps refused despite valid counts, accounts and transaction IDs")


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)==5:
        child(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4])
    else:
        with tempfile.TemporaryDirectory() as work:
            main(Path(sys.argv[1]).resolve(strict=True),Path(work))
