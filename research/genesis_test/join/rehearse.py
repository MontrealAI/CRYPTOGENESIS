"""Single host. The driver passes public enrollments and presses browser buttons only."""
from pathlib import Path
import json, os, shutil, base64, secrets, sys, subprocess, time
from playwright.sync_api import sync_playwright

out=Path(sys.argv[1]).resolve()
out.mkdir()
def run(*args):
    return subprocess.check_output(["node","provider.mjs",*map(str,args)],text=True).strip()
def service(name,port):
    d=out/name
    proc=subprocess.Popen(["node","provider.mjs","serve",str(d),str(port)],stdout=(out/(name+".log")).open("a"))
    for _ in range(120):
        time.sleep(.05)
        if proc.poll()!=None:raise RuntimeError(name)
        if (out/(name+".log")).read_text().count('"ready":true')>=starts.get(name,0)+1:
            starts[name]=starts.get(name,0)+1
            return proc
    raise RuntimeError("provider")
def stop(proc):
    proc.terminate();proc.wait(timeout=8)
def wait(x,expr):
    try:x.wait_for_function(expr,timeout=10000)
    except Exception:
        print(x.evaluate("({state,active,proposed,metrics,error:document.querySelector('#error').textContent,votes:[...votes.keys()]})"))
        raise
def tap(x,k):
    x.locator("#"+k).click(timeout=3000)
    x.evaluate("()=>queue")
    err=x.locator("#error").text_content()
    if err:raise RuntimeError(k+" "+err)
def new(mobile=False):
    ctx=browser.new_context(viewport=dict(width=390 if mobile else 1024,height=844),is_mobile=mobile,has_touch=mobile,
                            locale="fr-CA" if mobile else "en-CA")
    x=ctx.new_page()
    x.on("pageerror",lambda e:print("ERROR",str(e)))
    return x
def candidate(origin):
    x=new()
    x.goto(origin)
    tap(x,"admin summary")
    tap(x,"prepare")
    return x
def link(anchor=None):
    config=dict(g=g,relays=[u.replace("http","ws")+"/mesh" for u in paths],gateways=paths,anchor=anchor)
    return paths[-1]+"/#"+base64.b64encode(json.dumps(config).encode()).decode()
def join(x,anchor=None,primary=False):
    st=time.perf_counter()
    x.goto(link(anchor).replace(paths[-1]+"/#",paths[0]+"/#") if primary else link(anchor))
    tap(x,"go")
    wait(x,"state!==undefined")
    metrics=x.evaluate("metrics")
    metrics["fromNavigationMs"]=round(1000*(time.perf_counter()-st))
    metrics["appBody"]=x.evaluate("performance.getEntriesByType('navigation')[0].decodedBodySize")
    return metrics
def bind(x):
    x.locator("#link").fill(link());tap(x,"bind")
def height(x,h):
    wait(x,f"state?.h==={h}")
def runseat(x):
    tap(x,"run");wait(x,"active")
def pay(amount,y,h=None,hold=False):
    payer.fill("#to",y.inner_text("#address"));payer.fill("#amount",str(amount))
    tap(payer,"hold" if hold else "pay")
    if h:height(payer,h)
def motion(a,h):
    signers=[x for x in vals if x]
    for x in signers:height(x,h-1)
    l=vals[(h-1)%4]
    l.fill("#motion",json.dumps(a));tap(l,"propose")
    for x in signers[:3]:
        wait(x,"document.querySelector('#gov').textContent.length>0")
        tap(x,"approve")
    height(payer,h)
    print("motion",h,a["kind"])
def replacement(slot,h):
    x=candidate(paths[-1]);bind(x);height(x,h)
    x.fill("#slot",str(slot));tap(x,"enroll")
    return x,json.loads(x.inner_text("#joinProof"))
def archive(x,h,names):
    height(x,h)
    with x.expect_download() as d:tap(x,"save")
    export=out/f"h{h}.export"
    d.value.save_as(export)
    manifest=json.loads(run("pack",out,export))
    c=json.loads(export.read_text())["data"][0]
    for name in names:
        dest=out/name/f"h{h}.car"
        shutil.copy(out/f"h{h}.car",out/name/"incoming.tmp")
        (out/name/"incoming.tmp").rename(dest)
        for _ in range(100):
            if dest.with_suffix(".car.saved").exists():break
            time.sleep(.05)
        else:raise RuntimeError("pin")
    return dict(h=h,tip=c["tip"],cid=manifest["checkpoint"])
def check(x,script):
    if not x.evaluate(script):raise ValueError(script)
def scenario():
    global g,payer,vals,b
    vals=[candidate(paths[i%2]) for i in range(4)]
    g=dict(network="JOIN-1/TEST",tag=secrets.token_hex(32),supply=100000,seats=[x.inner_text("#candidate") for x in vals])
    (out/"genesis.json").write_text(json.dumps(g,sort_keys=True,separators=(",",":")))
    for x in vals:bind(x);runseat(x)
    payer=new(True);receiver=new()
    report["first"]=join(payer,primary=True)
    join(receiver)
    wait(payer,"routes.every(r=>r.readyState===1)")
    tap(payer,"grant");height(payer,1)
    pay(7,receiver,2);height(receiver,2)
    first=payer.evaluate("Object.keys(state.done)[1]")
    pay(5,receiver,3,True)
    held=payer.evaluate("Object.keys(state.held)[0]")
    a3=archive(payer,3,["A","B"])
    print("first",a3)
    # Remove origin A, its discovery route and the next non-leading signer.
    stop(a);vals[2].context.close();vals[2]=None
    newcomer=new();report["hostLoss"]=join(newcomer,a3)
    height(newcomer,3)
    pay(3,newcomer,4);height(newcomer,4)
    # Simulate partition of one more browser, preserving its local signer.
    paused=vals[1]
    paused.context.set_offline(True)
    paused.evaluate("routes.forEach(r=>r.close())")
    payer.wait_for_timeout(300)
    pay(4,newcomer)
    wait(payer,"outstanding && Object.keys(votes.values().next().value||{}).length===2")
    tx=payer.evaluate("outstanding.id")
    payer.wait_for_timeout(2700)
    check(payer,"state.h===4 && !state.done[outstanding.id]")
    report["pending"]=dict(h=4,id=tx,observedMs=2700,votes=2)
    tap(payer,"retry")
    check(payer,f"outstanding.id==='{tx}' && state.h===4")
    report["pending"]["explicitRetry"]=True
    paused.context.set_offline(False)
    wait(paused,"routes.some(r=>r.readyState===1)")
    # The leader retransmits the exact pending proposal on its next heartbeat.
    height(payer,5)
    check(payer,f"state.done['{tx}']===5")
    print("retry",tx)
    nxt,proof=replacement(2,5)
    motion(dict(kind="rotate",joins=[proof]),6)
    vals[2]=nxt;height(nxt,6);runseat(nxt)
    motion(dict(kind="upgrade",version=2),7)
    check(payer,f"state.held['{held}'].amount===5")
    payer.locator("#holds button").click();height(payer,8)
    check(payer,f"state.done['{held}']===8")
    standby=[replacement(i,8) for i in range(4)]
    motion(dict(kind="rotate",joins=[j for x,j in standby]),9)
    for x,j in standby:height(x,9);check(x,"!active")
    for x in vals:x.context.close()
    vals=[x for x,j in standby]
    a9=archive(payer,9,["B"])
    # Reopen B from its durable Helia pin store with all previous validators closed.
    stop(b);b=service("B",18792)
    late=new(True)
    report["allClosed"]=join(late,a9)
    check(late,f"state.done['{first}']===2 && !active && !freshAt")
    late.screenshot(path=out/"paused.png",full_page=True)
    print("pause",a9)
    for x in vals:
        wait(x,"routes.some(r=>r.readyState===1)")
        runseat(x)
    wait(payer,"routes.some(r=>r.readyState===1)")
    pay(2,late,10);height(late,10)
    motion(dict(kind="upgrade",version=3),11)
    pay(1,late,12);height(late,12)
    check(late,"state.bal[wallet.pub]===3 && state.v===3 && !Object.keys(state.held).length")
    check(payer,"state.bal[wallet.pub]===78")
    check(receiver,"state.bal[wallet.pub]===12")
    check(newcomer,"state.bal[wallet.pub]===7")
    report["final"]=archive(payer,12,["B"])
    report["payer"]=payer.evaluate("metrics")
    report["clients"]=[x.evaluate("({address:wallet.pub,height:state.h,tip:state.tip,metrics})") for x in [payer,receiver,newcomer,late,*vals]]
    report["finalBalances"]=[x.evaluate("state.bal[wallet.pub]") for x in (payer,receiver,newcomer,late)]
    report["firstReceipt"]=first;report["held"]=held
    report["state"]=payer.evaluate("state")
    late.screenshot(path=out/"live.png",full_page=True)
    stop(b)
    late.wait_for_timeout(6300)
    check(late,"routes.every(r=>r.readyState!==1) && state.h===12 && Date.now()-freshAt>=6000")
    report["bothRelaysOff"]="old receipts verified, no fresh heartbeat quorum"
    b=service("B",18792)
    # A duplicated URL starts without signing rights. Reload also destroys the key.
    twin=vals[0].context.new_page();twin.goto(link());tap(twin,"go")
    check(twin,"state.h===12 && !active && !seat")
    vals[0].reload();check(vals[0],"!active && !seat")
    # Erase only the disposable local record. A vote must now stop the signer.
    check(vals[1],"""async()=>{await new Promise((ok,no)=>{const tx=db.transaction("entries","readwrite")
      tx.objectStore("entries").delete(state.chain+"/"+seat.pub)
      tx.oncomplete=ok;tx.onabort=no})
      try{await locked("vote",[13,state.tip]);return false}catch{return !active&&!seat}}""")
    report["lostJournalRefused"]=True
    viewer=new(True);viewer.goto((out/"h12.html").as_uri());tap(viewer,"go");height(viewer,12)
    check(viewer,"offline && !active && !wallet && routes.length===0")
    viewer.screenshot(path=out/"offline.png",full_page=True)
    print("PASS",report["final"])
    (out/"report.json").write_text(json.dumps(report,indent=2))
starts={}
paths=["http://127.0.0.1:18791","http://127.0.0.1:18792"]
a=service("A",18791);b=service("B",18792)
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ["CHROMIUM"],args=["--disable-gpu"])
        report=dict(browser=browser.version,scope="local automated contexts only",app=run("build",out))
        scenario()
finally:
    for proc in (a,b):
        if proc.poll() is None:stop(proc)
