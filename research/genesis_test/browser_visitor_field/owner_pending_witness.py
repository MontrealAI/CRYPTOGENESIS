"""Ubuntu witness-only extension, deliberately no grant/sponsor/H4 methods.

Call from the existing independently authorized, locally unlocked no-swap
owner process. Native private witnesses stay there and are never emitted.
"""
from pathlib import Path
import argparse,os,signal,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__=="__main__":
    from pinned_stock_bootstrap import attach_stock_baseline
    try: attach_stock_baseline()
    except Exception: sys.exit("HOLD: exact inactive native stock could not be loaded.")
from pending_eice_operator import ACTION,digest,durable_claim,inspect_plan,need,pin
from pending_recovery_guest import regular,decode
from pending_courier_io import h

WITNESSES=("witness-1","witness-2")
def bind_witnesses_only(local,unlocked):
    local.window.need()
    need(unlocked["schema"]=="community-00001-ubuntu-wallets/1","wrong-local-owner-vault-shape")
    keys={}
    for n in WITNESSES:
        k=local.a["wallet"].validate_wallet(unlocked["wallets"]["witnesses"][n],local.crypto)
        p=local.a["ledger"].make_policy(k.values())
        need({x:p[x] for x in ("keys","threshold")}==local.cfg["policy"]["witnesses"][n],
             "local-witness-identity-not-authorized")
        keys[n]=k
    local.keys=keys

def witness_pending_exact(local,plan,authority):
    """Reuse qualified Owner.witness(), never Owner.bind/grant/advance()."""
    inspect_plan(plan)
    need(set(authority)=={"plan_sha","approval","not_before","expires","decision"}
         and authority["plan_sha"]==digest(plan) and digest(authority["approval"])==digest(ACTION)
         and authority["not_before"]==plan["not_before"] and authority["expires"]==plan["latest_stop"]
         and pin(authority["decision"]) and local.s["run_id"]==plan["run"] and local.head.tip==plan["parent"]
         and local.head.height==2 and set(local.keys)==set(WITNESSES)
         and local.s["stop"]==plan["latest_stop"],"owner-pending-scope-disagrees")
    local.window.need()
    local.witness()
    local.window.wait("witness-3-request.json")
    local.window.need()
    r=decode(regular(Path(local.root)/"witness-3-request.json",8192))
    keys={"run_id","height","before_tip","seal_sha256","txid","request_id"}
    need(set(r)==keys and r["run_id"]==plan["run"] and r["before_tip"]==plan["parent"] and r["height"]==3
         and r["txid"]==plan["pending"] and pin(r["seal_sha256"]) and pin(r["request_id"])
         and r["request_id"]==h(local.a["canonical"]({k:v for k,v in r.items() if k!="request_id"})),
         "owner-H3-request-not-exact")
    raw=regular(Path(local.root)/"seal-3.json",local.head.round_envelope_budget+1)
    need(h(raw)==r["seal_sha256"],"owner-H3-seal-bytes-changed")
    seal=decode(raw)
    canonical=local.a["canonical"](seal,max_bytes=local.head.round_envelope_budget)
    need(raw==canonical+b"\n","owner-H3-seal-not-exact-canonical-wire")
    block=seal["native_block"];txs=block["body"]["transactions"]
    need(len(block["certificate"])==3 and len(txs)==1 and local.a["transaction_id"](txs[0])==plan["pending"]
         and txs[0]["body"]["kind"]=="sponsor_account" and txs[0]["body"]["actor"]=="sponsor",
         "owner-H3-is-not-the-prior-pending-native-grant")
    after=local.a["verify_certified"](local.head,seal)
    need(after.height==3 and after.chain_id==local.head.chain_id
         and sum(v["balance"] for v in after.state["accounts"].values())==10000
         and not os.path.lexists(Path(local.root)/"witnessed-3.json"),"owner-H3-native-replay-or-one-use")
    local.window.need()
    # Existing scope/run one-use protection is retained, not rewritten.
    durable_claim(local.root,plan["run"],authority["decision"],digest(plan))
    local.head=after;local.tip[3]=after.tip;local.last_seal=seal
    return local.witness(r["txid"],r["request_id"])

def main():
    from pending_recovery_guest import private
    parser=argparse.ArgumentParser()
    for k in ("kit","stage","owner-source","witness-source","checkpoint-source","deps","vault"):
        parser.add_argument("--"+k,type=Path,required=True)
    for k in ("scope","plan","authority"):parser.add_argument("--expected-"+k+"-sha256",required=True)
    opts=parser.parse_args()
    need(sys.stdin.isatty(),"owner-unlock-must-be-local-TTY")
    cg=next(x.split(":",2)[2] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0:"))
    need((Path("/sys/fs/cgroup")/cg.lstrip("/")/"memory.swap.max").read_text().strip()=="0",
         "owner-unlock-requires-existing-no-swap-cgroup")
    root=private(opts.stage)
    def pinned(name,sha):
        raw=regular(root/name,65536)
        need(pin(sha) and h(raw)==sha,"owner-independent-file-pin-not-exact")
        return decode(raw)
    scope=pinned("scope.json",opts.expected_scope_sha256)
    plan=pinned("pending-plan.json",opts.expected_plan_sha256)
    authority=pinned("pending-authority.json",opts.expected_authority_sha256)
    inspect_plan(plan)
    need(set(authority)=={"plan_sha","approval","not_before","expires","decision"}
         and authority["plan_sha"]==digest(plan) and digest(authority["approval"])==digest(ACTION)
         and authority["not_before"]==plan["not_before"]==scope["not_before"]
         and authority["expires"]==plan["latest_stop"]==scope["stop"] and pin(authority["decision"])
         and scope["run_id"]==plan["run"] and scope["h2_tip"]==plan["parent"],"owner-plan-scope-approval-mismatch")
    code=opts.owner_source.read_bytes()
    need(h(code)=="0bb97f207f2f9ad0ce6cdbeeecc744fbc52d3b3e9f8d17d3fc381e99d183e9ab",
         "unmeasured-existing-owner-source")
    ns={"__file__":str(opts.owner_source),"__name__":"pinned_owner_primitives"}
    exec(compile(code,str(opts.owner_source),"exec"),ns)
    w,checkpoint=ns["parts"](opts.witness_source,opts.checkpoint_source)
    native=ns["native"](opts.kit)
    local=ns["Owner"](native,w,checkpoint,ns["deps"](opts.deps),root,scope)
    local.window.need()
    os.umask(0o077)
    local.write("owner-unlock-claimed.json",{"run_id":plan["run"],"stop":plan["latest_stop"]})
    gpg=root/"gpg";gpg.mkdir(mode=0o700)
    vp=opts.vault
    need(vp.is_absolute() and vp.resolve()==vp and vp.lstat().st_uid==os.geteuid()
         and not vp.lstat().st_mode&0o077,"unsafe-owner-local-vault")
    signal.signal(signal.SIGALRM,lambda *_:local.window.need())
    signal.setitimer(signal.ITIMER_REAL,.25,.25)
    try:
        bind_witnesses_only(local,w["unlock"](w["raw"](vp,524288),gpg))
        witness_pending_exact(local,plan,authority)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)

if __name__=="__main__":
    if sys.argv[1:]==["--verify-stock-only"]:
        from pinned_stock_bootstrap import verify_stock_only
        verify_stock_only()
        sys.exit(0)
    main()
