"""Single-host, disposable LIGHT restoration. No network, identity import or key output."""
import fcntl
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"light_grant_match"))
from qualify import admission, assemble, setup, exclusive, canonical, f, ledger, loads, port
from tip_renewal import verify_extension

CTX = multiprocessing.get_context("spawn")
W = tuple("lab-witness-"+str(i) for i in range(3))
FILES = ("public.sqlite","public-00001.sqlite","sponsor-2.claim")
PIN = "9530e75441e0cbb6e02428244c9033fe718458cd8e6efd8bf2b7c2c6cd4e66d3"


def need(ok,label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def seal(key,raw,aad):
    nonce = os.urandom(12)
    return nonce+AESGCM(key).encrypt(nonce,raw,aad)


def unseal(key,record,aad):
    return AESGCM(key).decrypt(record[:12],record[12:],aad)


def run_one(target,*args):
    receive,send = CTX.Pipe(False)
    p = CTX.Process(target=target,args=(*args,send))
    p.start()
    send.close()
    try:
        need(receive.poll(90),"worker timeout")
        result = receive.recv()
        p.join(10)
        need(p.exitcode==0,"worker exit")
        return result
    finally:
        receive.close()
        if p.is_alive():
            p.kill()
            p.join()


def create(root,wrapping,stop,send):
    # All original private signing identities exist only in this disposable child.
    _,cls,gate = setup(root/"overlay")
    lab = f.Lab()
    lab.renew()
    bank = lab.head.state["accounts"]["sponsor"]
    scope = dict(profile=cls.profile_name,chain=lab.chain,floor_height=5,floor_tip=lab.head.tip,
                 sponsor_policy_sha256=port.digest(bank["policy"]),ttl_blocks=12,
                 witness_policy_pin=lab._profile["pin"],tranche=dict(sponsor="sponsor",amount=25,
                 fee=14,first_nonce=2,max_grants=100,reserve=5671))
    source = root/"source"
    source.mkdir(mode=0o700)
    gate(source,initialize=True)
    visitor = f.fresh()
    body = lab._registration(port.policy(visitor),25)
    req = dict(body=body,proof=f.wallet.sign_message(f.c,visitor,ledger.proof_message(body)))
    def sign(msg):
        need(msg==ledger.tx_message(body),"scope")
        with closing(gate(source).connect()) as db, db:
            db.execute("INSERT INTO reservations VALUES (?,?,?,?)",
                       (2,body["payload"]["account"],port.digest(req),int(time.time())))
        exclusive(source/"sponsor-2.claim",canonical(dict(scope=port.digest(scope),kind="sponsor",
                                                      slot="2",ref=port.digest(body))))
        return f.wallet.sign_message(f.c,lab._sponsor,msg)
    out = []
    def api():
        return admission(cls,source,scope,lab.payload(),lab.reader_pins(),sign,out.append)[0]
    grant = api().grant(canonical(req))
    need(len(out)==1 and lab._include(loads(out.pop()))==grant,"registration")
    account = body["payload"]["account"]
    tx = f.signed(visitor,lab.head.transaction("transfer",account,dict(to=lab.recipient,amount=7,fee=9)))
    payment = api().payment(canonical(tx))
    need(len(out)==1 and lab._include(loads(out.pop()))==payment,"payment")
    need(all(api().status(t)["status"]=="Finalized" for t in (grant,payment)), "source receipts")
    need(set(p.name for p in source.iterdir())==set(FILES),"unsettled database sidecars")
    public = pack(lab.payload())
    meta = dict(domain="light-disposable-native-restoration/1",scope=scope,floor=lab.floor,
                head=lab.reader_pins(),account=account,ids=[grant,payment],stop=stop,
                records={n:sha((source/n).read_bytes()) for n in FILES},public=sha(public))
    backup = root/"backup"
    for name in FILES:
        exclusive(backup/name,seal(wrapping["records"],(source/name).read_bytes(),pack([meta,name])))
    exclusive(backup/"history",seal(wrapping["records"],public,pack([meta,"history"])))
    for name in W:
        document = canonical(f.wallet.wallet_document(lab._witnesses[name]))
        exclusive(backup/name,seal(wrapping[name],document,pack([meta,name])))
    # Sponsor credentials are deliberately excluded. Production custody is out of scope.
    send.send(meta)


def private(path, *, directory=False):
    info = path.lstat()
    if directory:
        need(stat.S_ISDIR(info.st_mode), "directory required")
    else:
        need(stat.S_ISREG(info.st_mode) and info.st_nlink==1, "private file required")
    need(info.st_uid==os.geteuid() and info.st_mode & 0o077 == 0, "not private")


def inventory(dest,meta):
    private(dest,directory=True)
    need({p.name for p in dest.iterdir()}==set(FILES), "unexpected files")
    for n in FILES:
        private(dest/n)
    need({n:sha((dest/n).read_bytes()) for n in FILES}==meta["records"],"store changed")


def check_records(root,meta,payload,*,dest=None):
    m,_,_ = setup(root/"overlay")
    dest = root/"restored" if dest is None else dest
    inventory(dest,meta)
    data = port.decode_parts(payload)
    reader = port.Reader(data,meta["head"])
    h = reader.current
    approved = [row["ids"][0] for row in reader.rows]
    need(h.height==7 and approved[5:]==meta["ids"] and len(set(approved))==7 and
         h.state["accounts"][meta["account"]]["balance"]==9 and
         h.state["accounts"]["sponsor"]["nonce"]==3 and
         all(sum(a[0] for a in r["accounts"].values())==10000 for r in reader.rows),"history")
    m.match_certified_journals(dest,meta["scope"],h,data,set(approved))
    inventory(dest,meta)
    return reader


@contextmanager
def guarded(root,meta):
    # A stopped or frozen worker must not strand the next caller on flock.
    # Never steal the guard or sign outside it, even on timeout.
    private(root,directory=True)
    private(root/"guard")
    with (root/"guard").open("rb") as lock:
        end = time.monotonic()+min(240,max(0,meta["stop"]-time.time()))
        while not os.path.lexists(root/"STOP") and time.time()<meta["stop"] and time.monotonic()<end:
            try:
                fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                time.sleep(.05)
                continue
            private(root,directory=True)
            private(root/"guard")
            need(os.path.samestat(os.fstat(lock.fileno()),(root/"guard").lstat()),"guard changed")
            yield not os.path.lexists(root/"STOP") and time.time()<meta["stop"] and time.monotonic()<end
            return
        yield False


def restore_allowed(root,meta):
    eligible(root,meta)
    need(not os.path.lexists(root/"source"),"source retained")
    for name in ("epoch","anchor"):
        private(root/name)
    need((root/"epoch").read_bytes()==b"0" and
         (root/"anchor").read_bytes()==sha(pack(meta)).encode(),"stale restore")
    need(not any(root.glob("spent-*")), "spent restore")


def finish_record(path,raw):
    # Resume only a byte-for-byte prefix of the authenticated backup. A
    # mismatch is evidence: retain it and refuse to append or replace it.
    if not os.path.lexists(path):
        exclusive(path,raw)
        return
    private(path)
    prefix = path.read_bytes()
    need(raw.startswith(prefix), "different partial record")
    with path.open("ab") as out:
        out.write(raw[len(prefix):])
        out.flush()
        os.fsync(out.fileno())


def restore_files(root,meta,key):
    """Only the local disposable producer and readers share this private root."""
    dest,stage = root/"restored",root/"restore-pending"
    with guarded(root,meta) as active:
        need(active,"stopped")
        restore_allowed(root,meta)
        private(root/"backup",directory=True)
        def read(n):
            path = root/"backup"/n
            private(path)
            raw = unseal(key,path.read_bytes(),pack([meta,n]))
            expected = meta["public"] if n=="history" else meta["records"][n]
            need(sha(raw)==expected,"record pin")
            return raw
        payload = json.loads(read("history"))
        records = {name:read(name) for name in FILES}
        if os.path.lexists(dest):
            # A crash can occur after the rename and before acknowledgement.
            need(not os.path.lexists(stage),"ambiguous restoration")
            check_records(root,meta,payload)
        else:
            if not os.path.lexists(stage):
                stage.mkdir(mode=0o700)
                f.wallet.sync_directory(root)
            private(stage,directory=True)
            need({p.name for p in stage.iterdir()} <= set(FILES),"unexpected partial files")
            for name,raw in records.items():
                restore_allowed(root,meta)
                finish_record(stage/name,raw)
            f.wallet.sync_directory(stage)
            check_records(root,meta,payload,dest=stage)
            restore_allowed(root,meta)
            need(not os.path.lexists(dest),"publication conflict")
            stage.rename(dest)
        f.wallet.sync_directory(root)
        restore_allowed(root,meta)
        return payload


def eligible(root,meta):
    need(not os.path.lexists(root/"STOP") and time.time()<meta["stop"],"stopped")


def witness(root,meta,name,key,epoch,payload,issued,send):
    # A fresh process receives one disposable wrapping key and only public inputs.
    # The guard and its monotonic epoch survive source loss. No fallback to an old copy.
    with guarded(root,meta) as active:
        if not active:
            send.send("stopped")
            return
        need(not os.path.lexists(root/"source"),"source retained")
        need(name in W,"unknown role")
        private(root/"backup",directory=True)
        for path in (root/"epoch",root/"anchor",root/"backup"/name):
            private(path)
        current = (root/"epoch").read_text()
        if (str(epoch)!=current or epoch!=1 or sha(pack(payload))!=meta["public"] or
                sha(pack(meta))!=(root/"anchor").read_text()):
            send.send("stale")
            return
        slot = root/("spent-"+name)
        if os.path.lexists(slot):
            send.send("spent")
            return
        view = check_records(root,meta,payload)
        old = view.last["statement"]
        profile = json.loads(payload["profile"])
        policy = profile["policy"]
        now = int(time.time())
        need(old["issued_at"]<issued<=now<old["valid_until"] and now-issued<60,"continuity")
        f.history.authenticate(policy,profile["pin"],view.last,at_unix=now,
                               minimum_height=7,backend=f.c)
        msg = dict(old,issued_at=issued,valid_until=issued+1800)
        need(msg["valid_until"]>max(old["valid_until"],meta["stop"]),"renewal")
        record = (root/"backup"/name).read_bytes()
        try:
            doc = loads(unseal(key,record,pack([meta,name])))
        except InvalidTag:
            send.send("refused")
            return
        keys = f.wallet.validate_wallet(doc,f.c)
        need(port.policy(keys)["keys"]==policy["witnesses"][name]["keys"],"wrong role")
        eligible(root,meta)
        exclusive(slot,pack(dict(epoch=epoch,statement=port.digest(msg))))
        eligible(root,meta)
        approval = f.history._sign(name,keys,msg,policy,f.c)
        eligible(root,meta)
        need(int(time.time())<old["valid_until"],"lost renewal window")
        send.send(approval)


def pair(root,meta,keys,payload,issued):
    recv,send = CTX.Pipe(False)
    procs = [CTX.Process(target=witness,args=(root,meta,w,keys[w],1,payload,issued,send))
             for w in W[:2] for _ in range(2)]
    try:
        for p in procs:
            p.start()
        send.close()
        results = []
        for _ in procs:
            need(recv.poll(60),"deadline")
            results.append(recv.recv())
        for p in procs:
            p.join(10)
            need(p.exitcode==0,"process failure")
        need(results.count("spent")==2,"duplicate votes")
        votes = [x for x in results if type(x) is dict]
        need(sorted(v["witness"] for v in votes)==list(W[:2]),"witness names")
        return f.history.assemble(votes)
    finally:
        for p in procs:
            if p.is_alive():
                p.kill()
                p.join()
        recv.close()


def advance(root,meta,payload):
    with guarded(root,meta) as active:
        need(active,"stopped")
        restore_allowed(root,meta)
        need(sha(pack(payload))==meta["public"],"wrong restored history")
        need(not os.path.lexists(root/"restore-pending"),"publication incomplete")
        check_records(root,meta,payload)
        restore_allowed(root,meta)
        finish_record(root/"incoming",b"1")
        restore_allowed(root,meta)
        os.replace(root/"incoming",root/"epoch")
        f.wallet.sync_directory(root)


def main(build,root):
    need(assemble(build,root/"overlay")==PIN,"inventory pin")
    start = time.monotonic()
    stop = int(time.time())+240
    keys = {name:AESGCM.generate_key(bit_length=256) for name in (*W,"records")}
    (root/"backup").mkdir(mode=0o700)
    exclusive(root/"guard",b"")
    exclusive(root/"epoch",b"0")
    meta = run_one(create,root,keys,stop)
    need(meta["stop"]==stop,"deadline changed")
    exclusive(root/"anchor",sha(pack(meta)).encode())
    # The child has exited and only the disposable source is removed.
    shutil.rmtree(root/"source")
    need(not os.path.lexists(root/"source"),"source retained")
    print("PASS producer exited, original disposable source removed, backup and retained guard only")
    payload = restore_files(root,meta,keys["records"])
    print("PASS native H7, both SQLite files and claim restored, 25 TEST registration and 7 TEST transfer verified")
    advance(root,meta,payload)
    old = json.loads(payload["checkpoints"][-1])
    while int(time.time())<=old["statement"]["issued_at"]:
        time.sleep(.05)
    issued = int(time.time())
    def attempt(name,key,epoch=1,source=payload,stamp=meta):
        return run_one(witness,root,stamp,name,key,epoch,source,issued)
    need(attempt(W[0],keys[W[0]],0)=="stale","prior epoch")
    need(attempt(W[0],keys[W[0]],source=dict(payload,receipts=[]))=="stale","history changed")
    need(attempt(W[0],keys[W[0]],stamp=dict(meta,stop=stop+1))=="stale","STOP extension")
    need(attempt(W[0],keys[W[1]])=="refused","wrong wrapping key")
    need(not list(root.glob("spent-*")),"refusal spent claim")
    print("PASS prior epoch, edited history, deadline extension and wrong role key refused before claim")
    cp = pair(root,meta,keys,payload,issued)
    now = int(time.time())
    result,proof = verify_extension(payload,cp,floor=meta["floor"],current=meta["head"],now=now,stop=stop)
    need(proof["txid"]==meta["ids"][1] and proof["prior_digest"]!=proof["digest"],"payment receipt")
    updated = dict(meta,head=dict(meta["head"],head=port.digest(cp)))
    view = check_records(root,updated,result)
    need(view.last==cp and view.rows[6]["settlements"]==[proof["digest"]],"final replay")
    print("PASS four replacement workers, two distinct approvals, two duplicates held, H7 renewed at unchanged tip")
    need(attempt(W[0],keys[W[0]])=="spent","restart replay")
    exclusive(root/"STOP",b"")
    need(attempt(W[2],keys[W[2]])=="stopped" and not (root/("spent-"+W[2])).exists(),"STOP")
    need(time.monotonic()-start<240 and time.time()<stop,"time budget")
    print("PASS third unused identity held by STOP, no sponsor key restored, 10000 conserved, visitor 9 TEST")
    print("PASS public TEST evidence",sha(pack(dict(scope=meta["public"],old=port.digest(old),
          renewed=port.digest(cp),receipt=proof["digest"],transaction=proof["txid"]))))


if __name__=="__main__":
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as work:
        main(Path(sys.argv[1]).resolve(strict=True),Path(work))
