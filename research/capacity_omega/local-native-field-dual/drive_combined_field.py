"""Public local-only extraction of the previously exercised guarded Driver.
Cloud inventory/SSM operations deliberately absent; LocalDriver overrides transport.
Exact orchestration method bodies retained. No real infrastructure identifiers.
"""
import concurrent.futures as cf,hashlib,json,os,re,time
from pathlib import Path
HOSTS=("v1","v2","v3","v4","checkpoint1","checkpoint2","checkpoint3")
CO="checkpoint3";READ="checkpoint1";WHEEL="cryptogenesis_omega-3.3.3-py3-none-any.whl"
TOP={"field_worker.py","source-manifest.json",WHEEL,"policies.json","all-policies.json","profile.json"}
STAGE={"request.json","signatures.json","all-signatures.json","transaction.json","probe-result.json","inbox.json","round-packets.json","status.json","compact-seal.json","installed.json","witness-statement.json","witness-fragment.json","witness-fragments.json","witness-bundle.json","reader-result.json","summary.json"}
CHUNK=12000
def need(x,m):
    if not x:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(v):return json.dumps(v,sort_keys=True,separators=(",",":")).encode()
def allowed(p):
    parts=Path(p).parts
    return (p in TOP or len(parts)==3 and parts[0]=="stages" and re.fullmatch(r"0(?:0[1-9]|1[0-3])(?:-probe)?",parts[1]) and parts[2] in STAGE)
def parallel(fn,things,n=7):
    with cf.ThreadPoolExecutor(max_workers=n) as ex:return list(ex.map(fn,things))
class Driver:
    def __init__(self,a):
        self.a=a;self.run=a.run;self.root="/var/tmp/combined-field-"+a.run;self.comment="Combined TEST "+a.run
        self.local=Path(a.workspace)/a.run;self.local.mkdir(mode=0o700,parents=True,exist_ok=a.resume)
        self.src=Path(a.kit)
        self.mraw=(self.src/"source-manifest.json").read_bytes();self.m=json.loads(self.mraw)
        self.wh=(self.src/WHEEL).read_bytes();self.worker=(self.src/"field_worker.py").read_bytes()
        need(sha(self.wh)==self.m["wheel_sha256"]==a.wheel_sha and sha(self.mraw)==a.manifest_sha and sha(self.worker)==a.worker_sha,"source closure mismatch")
        need(self.m["source"]==a.commit,"source commit mismatch")
    def log(self,o):
        with (self.local/"invocations.jsonl").open("a") as f:f.write(json.dumps(o,sort_keys=True)+"\n");f.flush();os.fsync(f.fileno())
    def collect(self,names,rel):
        return dict(zip(names,parallel(lambda n:json.loads(self.receive(n,rel)),names,n=4),strict=True))
    def st(self,h,f,probe=False):return f"stages/{h:03d}"+("-probe" if probe else "")+"/"+f
    def sign_and_assemble(self,h,probe=False):
        def f(n):return self.st(h,n,probe)
        self.operate([CO],"request",h,probe)
        self.broadcast(list(HOSTS),f("request.json"),self.receive(CO,f("request.json")))
        self.operate(list(HOSTS),"sign",h,probe)
        sig={}
        for n,o in self.collect(list(HOSTS),f("signatures.json")).items():
            need(not set(sig)&set(o),"overlapping signer roles");sig.update(o)
        self.broadcast([CO],f("all-signatures.json"),encode(sig))
        self.operate([CO],"assemble",h,probe)
        if probe:
            print("negative",json.loads(self.receive(CO,f("probe-result.json"))),flush=True)
    def checkpoint(self,h):
        f=lambda n:self.st(h,n)
        self.operate([CO],"statement",h);self.broadcast(list(HOSTS)[4:],f("witness-statement.json"),self.receive(CO,f("witness-statement.json")))
        self.operate(list(HOSTS)[4:],"witness",h)
        fragments=self.collect(list(HOSTS)[4:],f("witness-fragment.json"))
        self.broadcast([CO],f("witness-fragments.json"),encode(list(fragments.values())))
        self.operate([CO],"witness-bundle",h)
        self.broadcast([READ],f("witness-bundle.json"),self.receive(CO,f("witness-bundle.json")))
    def block(self,h):
        f=lambda n:self.st(h,n)
        if not self.exists(CO,f("compact-seal.json")):
            if self.a.mode=="fallback" and h==9 and not self.exists(CO,self.st(h,"probe-result.json",True)):self.sign_and_assemble(h,True)
            if not self.exists(CO,f("transaction.json")):self.sign_and_assemble(h)
            leader=(h-1)%4;active=[f"v{i+1}" for i in ((leader+j)%4 for j in range(3))]
            self.broadcast(active,f("transaction.json"),self.receive(CO,f("transaction.json")))
            corpus={}
            if self.exists(CO,f("inbox.json")):
                for q0 in json.loads(self.receive(CO,f("inbox.json"))):corpus[encode(q0)]=q0
            if h==1 and not corpus:
                self.operate(active[:1],"phase",h)
                s=json.loads(self.receive(active[0],f("status.json")));need(s["height"]==0 and not s["completed"],"subquorum finalized")
            deadline=time.monotonic()+self.a.round_wait
            while time.monotonic()<deadline:
                if corpus:self.replace_public(active,f("inbox.json"),encode(list(corpus.values())))
                self.operate(active,"phase",h)
                packets=self.collect(active,f("round-packets.json"))
                before=len(corpus)
                for arr in packets.values():
                    for x in arr:corpus[encode(x)]=x
                # Keep coordinator corpus durable; each new phase is public.
                # Mutable inbox is versioned by content hash and replaced only
                # via a separate exact atomic relay helper below.
                self.replace_public([CO],f("inbox.json"),encode(list(corpus.values())))
                states=self.collect(active,f("status.json"))
                print("native field",h,[(n,s["height"],s["proof_count"]) for n,s in states.items()],flush=True)
                if all(s["completed"] for s in states.values()):break
                need(len(corpus)>=before,"corpus decreased")
            else:raise RuntimeError("native round deadline")
            self.operate([CO],"seal",h)
        self.broadcast(list(HOSTS),f("compact-seal.json"),self.receive(CO,f("compact-seal.json")))
        self.operate(list(HOSTS),"install",h)
        heads=self.collect(list(HOSTS),f("installed.json"))
        need(all(x["head"]==heads[CO]["head"] for x in heads.values()),"seven role tip divergence")
        if h==1:self.checkpoint(h)
        self.operate([READ],"reader",h)
        result=json.loads(self.receive(READ,f("reader-result.json")))
        need(result["head"]==heads[CO]["head"],"keyless native readback mismatch")
        if h==1 or h in (9,12,13):print("field head",h,result["supply"],flush=True)
    def campaign(self):
        self.scope();self.prepare()
        total=13 if self.a.mode=="fallback" else 12
        # Replay completed stages idempotently from public artifacts and native
        # retained heads; no mutation during an ambiguous outstanding command.
        statuses=self.operate(list(HOSTS),"status",0)
        heights={n:json.loads(v)["installed_height"] for n,v in statuses.items()}
        low=min(heights.values());high=max(heights.values());need(high-low<=1,"inconsistent partial history; preserve")
        for h in range(max(1,low),total+1):
            f=lambda n:self.st(h,n)
            if all(v>=h for v in heights.values()) and self.exists(READ,f("reader-result.json")):continue
            self.block(h)
        self.checkpoint(total)
        self.cold(total)
        self.operate([CO],"summary",total)
        summary=json.loads(self.receive(CO,self.st(total,"summary.json")))
        print(json.dumps(summary,sort_keys=True),flush=True)
