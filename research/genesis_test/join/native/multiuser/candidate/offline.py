"""Offline native control. Local fixture roles only. No listeners or live input."""
from port import *
import port, tempfile, os, sys
from pathlib import Path
here = Path(__file__).resolve().parent
dispatch = port.command
exec(compile((here/'extension.py').read_bytes(), 'extension.py','exec'))
def check_history(archive_value):
    from sovereign_compute import native_jobs
    d=archive_value["history"]
    ch,_,rows=replay(d,False,recover=True)
    states=archive_value["states"]
    ensure(ch.height==11 and len(states)==12,"wrong height")
    b=StandardNativeLedger(d["genesis"],c)
    ensure(b.compute_config() is None, "active at launch")
    covered = []
    for i,(r,seal) in enumerate(zip(rows,d["seals"],strict=True),1):
        b=verify_certified(b,seal)
        ensure(b.tip==states[i]["tip"] and b.state_commitment()==r["receipt"]["state_root"],"parent")
        job=b.state.get("compute",{}).get("jobs",{}).get(WORK)
        ensure(job==states[i]["job"],"job state")
        escrow=job["escrow"] if job else 0
        ensure(sum(v[0] for v in r["accounts"].values())+escrow==sum(FUNDS.values()),"conservation")
        ensure(escrow==(40 if 3<=i<=8 else 0),"unexpected obligation")
        body=seal["native_block"]["body"]["transactions"][0]["body"]
        required=["compute","commerce"][:int(i>=2)+int(i>=6)]
        ensure(states[i]["stages"]==required and bool(b.compute_config())==(i>=2),"invalid admission")
        ensure(len(r["certificate"])>=3 and all(set(v)==set(PREFIX) for v in seal["native_block"]["certificate"].values()),"dual quorum")
        covered.append(dict(height=i,kind=body["payload"].get("action",body["kind"]),fees=r["fees"],
                   status=job and job["status"],escrow=escrow,transaction=r["ids"][0],
                   settlement=r["settlements"][0],state=r["receipt"]["state_root"],votes=len(r["certificate"])))
    ensure(sum(v["kind"]=="job_settle" for v in covered)==1,"multiple settlements")
    ensure(all(len(v)==2 for v in archive_value["checks"]) and len(archive_value["checks"])==5,"refusals")
    ensure(rows[8]["accounts"]["alice"][0]-rows[7]["accounts"]["alice"][0]==40-rows[8]["fees"],"worker credit")
    ensure(rows[8]["accounts"]["alice"][1]-rows[7]["accounts"]["alice"][1]==1,"worker nonce")
    ensure(rows[4]["validators"]==sorted(SEATS[:3]+["seat-e"]) and rows[9]["validators"]==sorted(SEATS[:2]+["seat-e","seat-f"]),"roster")
    ensure(rows[9]["governance_nonce"]==4 and rows[9]["accounts"]==rows[8]["accounts"],"successor action")
    ensure(ch.state["compute"]["jobs"][WORK]["status"]=="settled","unresolved")
    # A new attempt against the current nonce must also fail, independent of expiry.
    original=ch.state_commitment()
    fresh=ch.transaction("compute","alice",dict(action="job_settle",input=dict(job=WORK)),valid_for=1)
    try:
        native_sdk.simulate(ch,fresh)
    except ledger.LedgerError as err:
        ensure("already resolved" in str(err),"unexpected duplicate refusal")
    else:
        raise ValueError("second settlement preview accepted")
    ensure(ch.state_commitment()==original,"simulation changed history")
    return dict(chain=ch.chain_id,genesis=digest(d["genesis"]),pin=d["pin"],checkpoint1=digest(d["checkpoints"][0]),
                tip=ch.tip,covered=covered,final=rows[-1]["accounts"],refusals=archive_value["checks"],
                work=archive_value["work"],native_only=True)
def exercise(source):
    roster=SEATS+["seat-e","seat-f"]
    nodes={s:Seat(s) for s in roster}
    wallets={s:Party(s) for s in sorted(PARTIES)}
    gov=Council({n:policy(s.keys) for n,s in nodes.items()},{n:policy(w.keys) for n,w in wallets.items()})
    active=[nodes[s] for s in SEATS]
    history_value=gov.profile()
    states=[gov.status()]
    checks=[]
    for v in active:v.bind(history_value)
    for w in wallets.values():w.install(history_value)
    for name in ("sponsor","alice","bob"):
        wallets[name].assignment=assess(source)
    reviewed=wallets["alice"].assignment
    ensure(reviewed==wallets["sponsor"].assignment==wallets["bob"].assignment,"review")
    def block(item):
        for v in active:v.start(item)
        if item["body"]["payload"].get("stage")=="commerce":
            for v in active:v.reopen()
        frames=[]
        time.sleep(.82)
        for _ in range(120):
            outcomes=[v.step([f for k,f in enumerate(frames) if k!=j]) for j,v in enumerate(active)]
            frames=[r["frame"] for r in outcomes]
            seal=next((r["seal"] for r in outcomes if r["seal"]),None)
            if seal:
                cp=gov.advance(seal)
                tips=[v.finish(seal) for v in active]+[w.receive(seal) for w in wallets.values()]
                ensure(all(t==gov.current.tip for t in tips),"different tips")
                history_value["seals"].append(seal)
                history_value["checkpoints"].append(cp)
                states.append(gov.status())
                print(gov.current.height,item["body"]["kind"],flush=True)
                return
            time.sleep(.15)
        raise ValueError("no decision")
    def stage(name):
        item=gov.stage(name,dict(scope="offline-staged-test",state=states[-1],work=reviewed))
        checks.append(gov.reject(dict(item,proof={})))
        block(item)
        checks.append(gov.reject(item))
    def turnover(i,target):
        new=nodes[target]
        motion=gov.motion(target,active[i].identity,policy(new.keys))
        block(gov.approve(motion,new.prove(motion)))
        new.bind(history_value)
        active[i]=new
    def job(name):
        item=wallets[STEPS[name]].operation(name)
        block(item)
        return item
    block(wallets["sponsor"].payment("alice",7))
    stage("compute")
    job("job_commission")
    job("job_submit")
    turnover(3,"seat-e")
    stage("commerce")
    job("job_review")
    job("job_accept")
    checks.append(gov.reject(job("job_settle")))
    turnover(2,"seat-f")
    block(wallets["alice"].payment("bob",5))
    return dict(history=history_value,states=states,checks=checks,work=reviewed)
if __name__=="__main__":
    dest=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="verify":
        print(json.dumps(check_history(json.loads(dest.read_bytes())),indent=2))
    else:
        source=json.loads(Path(sys.argv[1]).read_bytes())
        with tempfile.TemporaryDirectory() as box:
            os.chdir(box)
            result=exercise(source)
            with dest.open("x") as f: json.dump(result,f,separators=(",",":"))
