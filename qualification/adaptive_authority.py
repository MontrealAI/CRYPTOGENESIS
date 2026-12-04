"""Valueless laboratory: signed atomic authority cutover of adaptive range state.

SQLite is the trusted serial fence in this experiment, not distributed finality.
Owner-level permission is abstracted: signatures authorize domain-role operations.
No native SOV, live keys, network or production activation.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha384
import base64
import json
import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import sys

import adaptive_ranges as ar

TAG = b"SOVEREIGN/adaptive-authority-lab/v1\0"
SUITES = ("ML-DSA-65", "SLH-DSA-SHA2-128f")
ROLES = ("governor", "parent", "left", "right", "successor")
CONTEXT = "context-string:SOVEREIGN-Authority-Lab-v1"
BUDGET = 1024 * 1024


def need(ok, message):
    if not ok:
        raise ValueError(message)


def enc(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def pin(value):
    return sha384(TAG + enc(value)).hexdigest()


def openssl(*args, check=True):
    return subprocess.run(["openssl", *args], capture_output=True, check=check, timeout=20)


def keys(directory):
    public = {}
    for role in ROLES:
        public[role] = {}
        for j, suite in enumerate(SUITES):
            secret = directory / f"{role}-{j}.pem"
            openssl("genpkey", "-algorithm", suite, "-out", str(secret))
            secret.chmod(0o600)
            der = openssl("pkey", "-in", str(secret), "-pubout", "-outform", "DER").stdout
            public[role][suite] = base64.b64encode(der).decode("ascii")
    need(len({key for row in public.values() for key in row.values()}) == len(ROLES)*2, "key reuse")
    return public


def signed(directory, command, roles):
    with tempfile.TemporaryDirectory() as temp:
        msg = Path(temp) / "message"; msg.write_bytes(TAG + enc(command))
        signatures = {}
        for role in roles:
            signatures[role] = {}
            for j, suite in enumerate(SUITES):
                value = openssl("pkeyutl", "-sign", "-rawin", "-inkey", str(directory / f"{role}-{j}.pem"), "-in", str(msg), "-pkeyopt", CONTEXT).stdout
                signatures[role][suite] = base64.b64encode(value).decode("ascii")
    return {"command": command, "signatures": signatures}


def verify(public, envelope, roles):
    need(set(envelope) == {"command", "signatures"}, "invalid envelope")
    signatures = envelope["signatures"]
    need(set(signatures) == set(roles), "missing or extra role")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp); msg = root / "message"; msg.write_bytes(TAG + enc(envelope["command"]))
        for role in roles:
            need(set(signatures[role]) == set(SUITES), "both PQ families required")
            for suite in SUITES:
                der = root / "public.der"; der.write_bytes(base64.b64decode(public[role][suite], validate=True))
                sig = root / "signature"; sig.write_bytes(base64.b64decode(signatures[role][suite], validate=True))
                need(openssl("pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER", "-inkey", str(der), "-in", str(msg), "-sigfile", str(sig), "-pkeyopt", CONTEXT, check=False).returncode == 0, "invalid signature")


def record(node, epoch, role):
    return {"epoch": epoch, "role": role, "head": node.head.wire(), "packet": ar.checkpoint(node)}


def node(row):
    lo, hi, total, digest, uniform = row["head"]
    h = ar.Head(ar.decimal(lo), ar.decimal(hi), ar.decimal(total), digest, None if uniform is None else tuple(map(ar.decimal, uniform)))
    return ar.restore(h, row["packet"])


def initial(population, public):
    return {"chain": pin({"population": str(population), "public": public}), "population": str(population), "sequence": 0, "next_epoch": 2,
            "active": {"r": record(ar.uniform(0, population), 1, "parent")}}


def validate(state):
    end = total = 0; epochs = set(); roles = set()
    for ident, row in sorted(state["active"].items(), key=lambda x: int(x[1]["head"][0])):
        need(ident.startswith("r") and set(ident[1:]) <= {"0", "1"}, "bad domain identity")
        n = node(row)
        need(n.head.lo == end and row["epoch"] not in epochs and row["role"] not in roles, "overlap or duplicate authority")
        need(0 < row["epoch"] < state["next_epoch"] and row["role"] in ROLES[1:], "bad authority")
        epochs.add(row["epoch"]); roles.add(row["role"])
        end = n.head.hi; total += n.head.total
    need(end == total == int(state["population"]), "partition or conservation failure")


def apply(state, cmd):
    need(cmd["chain"] == state["chain"] and cmd["prior"] == pin(state), "stale or foreign registry head")
    op = cmd["op"]; body = cmd["body"]
    need(set(cmd) == {"chain", "prior", "op", "body"}, "wrong command fields")
    out = deepcopy(state); active = out["active"]
    def current(ident, epoch):
        need(ident in active and type(epoch) is int and active[ident]["epoch"] == epoch, "retired or wrong epoch")
        return active[ident]
    def admit(ident, n, role):
        need(ident not in active and role in ROLES[1:], "invalid new authority")
        active[ident] = record(n, out["next_epoch"], role); out["next_epoch"] += 1
    if op == "transfer":
        need(set(body) == {"domain", "epoch", "src", "dst", "amount", "nonce"}, "wrong transfer fields")
        ident = body["domain"]; row = current(ident, body["epoch"]); n = node(row)
        moved = ar.transfer(n, *[ar.decimal(body[k]) for k in ("src", "dst", "amount", "nonce")], authorized=True)
        active[ident] = record(moved, row["epoch"], row["role"]); roles = (row["role"],)
    elif op == "split":
        need(set(body) == {"domain", "epoch", "left_role", "right_role"}, "wrong split fields")
        ident = body["domain"]; row = current(ident, body["epoch"]); a, b = ar.split(node(row))
        roles = ("governor", row["role"], body["left_role"], body["right_role"])
        need(len(set(roles)) == 4, "separate incoming authority required")
        del active[ident]; admit(ident+"0", a, body["left_role"]); admit(ident+"1", b, body["right_role"])
    elif op == "merge":
        need(set(body) == {"parent", "left_epoch", "right_epoch", "role"}, "wrong merge fields")
        ident = body["parent"]; a = current(ident+"0", body["left_epoch"]); b = current(ident+"1", body["right_epoch"])
        joined = ar.join(node(a), node(b)); roles = ("governor", a["role"], b["role"], body["role"])
        need(len(set(roles)) == 4, "separate incoming authority required")
        del active[ident+"0"]; del active[ident+"1"]; admit(ident, joined, body["role"])
    else:
        raise ValueError("unknown operation")
    out["sequence"] += 1; validate(out)
    return out, roles


def command(state, op, **body):
    return {"chain": state["chain"], "prior": pin(state), "op": op, "body": body}


def connect(path):
    db = sqlite3.connect(path, timeout=20, isolation_level=None)
    db.execute("PRAGMA synchronous=FULL")
    return db


def open_db(path, genesis):
    with connect(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE state (id INTEGER PRIMARY KEY CHECK(id=1), value BLOB NOT NULL)")
        db.execute("CREATE TABLE journal (sequence INTEGER PRIMARY KEY, envelope BLOB NOT NULL, head TEXT NOT NULL)")
        db.execute("INSERT INTO state VALUES (1,?)", (enc(genesis),))


def read(db):
    return json.loads(db.execute("SELECT value FROM state WHERE id=1").fetchone()[0])


def head(path, trusted=None):
    with connect(path) as db:
        value = read(db)
    validate(value)
    if trusted is not None:
        need(pin(value) == trusted, "stale recovered registry")
    return value


def commit(path, public, envelope, trusted, crash=False):
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            before = read(db); need(pin(before) == trusted, "stale recovered registry")
            after, roles = apply(before, envelope["command"])
            verify(public, envelope, roles)
            db.execute("UPDATE state SET value=? WHERE id=1", (enc(after),))
            db.execute("INSERT INTO journal VALUES (?,?,?)", (after["sequence"], enc(envelope), pin(after)))
            if crash:
                os._exit(81)  # actual abrupt process termination before COMMIT
            db.execute("COMMIT")
            return pin(after)
        except BaseException:
            db.execute("ROLLBACK"); raise


def refuses(action):
    try:
        action()
    except ValueError:
        return 1
    raise AssertionError("negative control accepted")


def reference(genesis, entries, public):
    # Independent sparse per-ID balance/nonce oracle and range/epoch table.
    state = genesis; population = int(genesis["population"]); values = {}
    domains = {"r": (0, population, 1, "parent")}; epoch = 2; checks = 0
    for envelope, expected in entries:
        c = envelope["command"]; b = c["body"]; op = c["op"]
        if op == "transfer":
            lo, hi, e, role = domains[b["domain"]]; a, z, amount, nonce = map(int, [b["src"], b["dst"], b["amount"], b["nonce"]])
            bal, n = values.get(a, (1,0)); credit, nn = values.get(z, (1,0))
            need(lo <= a < hi and lo <= z < hi and a != z and 0 < amount <= bal and n == nonce and e == b["epoch"], "oracle transfer mismatch")
            values[a] = (bal-amount,n+1); values[z] = (credit+amount,nn)
        elif op == "split":
            ident = b["domain"]; lo, hi, old, _ = domains.pop(ident); middle = (lo+hi)//2
            need(old == b["epoch"], "oracle split epoch")
            domains[ident+"0"] = (lo,middle,epoch,b["left_role"]); domains[ident+"1"] = (middle,hi,epoch+1,b["right_role"]); epoch += 2
        elif op == "merge":
            ident = b["parent"]; lo, mid, le, _ = domains.pop(ident+"0"); mid2, hi, re, _ = domains.pop(ident+"1")
            need(mid == mid2 and (le,re) == (b["left_epoch"],b["right_epoch"]), "oracle merge epoch")
            domains[ident] = (lo,hi,epoch,b["role"]); epoch += 1
        else:
            raise ValueError("oracle unknown op")
        state, roles = apply(state, c); verify(public, envelope, roles)
        need(pin(state) == expected and set(domains) == set(state["active"]), "replay root or directory mismatch")
        for ident,(lo,hi,e,role) in domains.items():
            rebuilt = ar.uniform(lo,hi)
            for holder, value in sorted(values.items()):
                if lo <= holder < hi: rebuilt = ar.update(rebuilt,holder,value)
            need(state["active"][ident] == record(rebuilt,e,role), "oracle state differs")
            checks += 1
        need(population + sum(v[0]-1 for v in values.values()) == population, "oracle conservation")
    return state, checks


def campaign(population, scratch):
    keydir = scratch / "keys"; keydir.mkdir(mode=0o700); public = keys(keydir)
    genesis = initial(population, public); dbpath = scratch / "registry.sqlite"; open_db(dbpath, genesis)
    negatives = 0; trusted = pin(genesis)
    def make(op, roles, **body): return signed(keydir, command(head(dbpath,trusted),op,**body), roles)
    def tx(domain, epoch, src, dst): return {"domain":domain,"epoch":epoch,"src":str(src),"dst":str(dst),"amount":"1","nonce":"0"}
    def spend(domain, epoch, src, dst, role): return make("transfer",[role],**tx(domain,epoch,src,dst))
    def submit(e):
        nonlocal trusted
        result = commit(dbpath,public,e,trusted); trusted = result
        return result
    first = spend("r",1,0,1,"parent"); submit(first)
    oldpath = scratch / "stale.sqlite"
    with connect(dbpath) as db, connect(oldpath) as stale: db.backup(stale)
    split = make("split",["governor","parent","left","right"],domain="r",epoch=1,left_role="left",right_role="right")
    # A genuinely concurrent double submission must give exactly one commit.
    def attempt(_):
        try: submit(split); return True
        except ValueError: return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt,range(2)))
    need(outcomes.count(True)==1 and outcomes.count(False)==1,"split race not exclusive")
    negatives += refuses(lambda:submit(first))
    negatives += refuses(lambda:submit(spend("r",1,2,3,"parent")))
    cut = head(dbpath,trusted); negatives += refuses(lambda:head(oldpath,trusted))
    negatives += refuses(lambda:commit(oldpath,public,split,trusted))
    # A stale copy AND stale trust anchor can admit the old operation. The lab
    # cannot supply an independently durable current anchor by itself.
    stale_pin = pin(head(oldpath)); need(commit(oldpath,public,split,stale_pin)==trusted,"expected rollback control did not reproduce split")
    mid = population//2
    negatives += refuses(lambda:submit(spend("r0",2,2,mid,"left")))
    wrong = spend("r0",2,2,3,"right"); negatives += refuses(lambda:submit(wrong))
    missing = spend("r0",2,2,3,"left"); del missing["signatures"]["left"][SUITES[0]]
    negatives += refuses(lambda:submit(missing))
    modified = spend("r0",2,2,3,"left"); modified["command"]["body"]["dst"]="4"
    negatives += refuses(lambda:submit(modified))
    submit(spend("r0",2,2,3,"left"))
    planned = spend("r1",3,mid,mid+1,"right"); before = trusted
    child = mp.get_context("fork").Process(target=commit,args=(dbpath,public,planned,trusted,True)); child.start(); child.join(30)
    if child.is_alive(): child.kill(); child.join(); raise ValueError("crash trial timeout")
    need(child.exitcode==81 and pin(head(dbpath,trusted))==before,"uncommitted crash changed state")
    submit(planned)
    submit(make("merge",["governor","left","right","successor"],parent="r",left_epoch=2,right_epoch=3,role="successor"))
    negatives += refuses(lambda:submit(spend("r0",2,4,5,"left")))
    negatives += refuses(lambda:submit(spend("r",1,4,5,"parent")))
    negatives += refuses(lambda:submit(spend("r",4,4,5,"parent")))
    submit(spend("r",4,4,5,"successor"))
    final = head(dbpath,trusted)
    with connect(dbpath) as db:
        entries = [(json.loads(e), h) for e,h in db.execute("SELECT envelope,head FROM journal ORDER BY sequence")]
    replay, checks = reference(genesis,entries,public)
    need(replay==final and final["sequence"]==6 and list(final["active"])==["r"],"cold replay mismatch")
    bundle = {"genesis":genesis,"public":public,"events":entries,"final_pin":pin(final)}
    need(len(enc(bundle))<=BUDGET,"public receipt budget exceeded")
    return {"population":str(population),"signed_committed_lab_events":len(entries),"replayed_role_signatures":sum(len(e["signatures"])*2 for e,_ in entries),"refusals":negatives,"oracle_domain_comparisons":checks,"concurrent_split_commits":1,"abrupt_exit_rollback":True,"stale_restore_refused":True,"stale_anchor_negative_control_replays":True,"final_epoch":final["active"]["r"]["epoch"],"conserved_toy_units":str(node(final["active"]["r"]).head.total),"public_bundle_bytes":len(enc(bundle)),"final_checkpoint_bytes":len(enc(final["active"]["r"]["packet"]))}, bundle


def main():
    if len(sys.argv)==5 and sys.argv[1]=="--verify":
        path=Path(sys.argv[2]); need(path.stat().st_size<=BUDGET,"receipt budget exceeded")
        bundle=json.loads(path.read_bytes()); genesis=bundle["genesis"]; public=bundle["public"]
        need(pin(genesis)==sys.argv[3] and bundle["final_pin"]==sys.argv[4],"external pin mismatch")
        need(genesis==initial(int(genesis["population"]),public),"genesis enrollment mismatch")
        final,checks=reference(genesis,bundle["events"],public)
        need(pin(final)==sys.argv[4],"terminal replay mismatch")
        print(json.dumps({"status":"PASS_SIGNED_LAB_REPLAY_ONLY","population":genesis["population"],"events":len(bundle["events"]),"domain_comparisons":checks,"final_pin":pin(final)},indent=2)); return
    with tempfile.TemporaryDirectory(prefix="sovereign-authority-") as temp:
        results=[]; bundles=[]
        for n in (10**14,10**20):
            scratch=Path(temp)/str(n); scratch.mkdir(); report,bundle=campaign(n,scratch); results.append(report); bundles.append(bundle)
        report={"schema":"sovereign.adaptive-authority-lab.v1","status":"PASS_SINGLE_FENCE_LAB_ONLY","scope":"Actual dual-PQ signatures, SQLite atomic fence, toy sparse state; no distributed consensus, individual wallet authority, native SOV or throughput claim.","openssl":openssl("version").stdout.decode().strip(),"results":results}
        if len(sys.argv)==3 and sys.argv[1]=="--public":
            dest=Path(sys.argv[2]); dest.mkdir();
            for row,b in zip(results,bundles,strict=True): (dest/(row["population"]+".json")).write_bytes(enc(b))
            (dest/"report.json").write_text(json.dumps(report,indent=2)+"\n")
        elif len(sys.argv)!=1: raise ValueError("usage: adaptive_authority.py [--public NEW_DIRECTORY | --verify RECEIPT GENESIS_PIN FINAL_PIN]")
        print(json.dumps(report,indent=2))


if __name__=="__main__": main()
