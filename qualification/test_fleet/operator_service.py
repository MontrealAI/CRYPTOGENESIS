"""One network per container. Supervises a separately authenticated, self-contained TEST runner."""
import fcntl, hashlib, hmac, json, os, re, signal, subprocess, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LIGHT = "community-00001"
CONSTITUTIONAL = "constitutional-v333"
CHAIN = "0c8e751c2e9bd79be58962cca8a7248a8397a2a3e5f3fd33331df40a583de566"
TIP = "063a989b7442b83786aed3106572842b2a8250d82513b46b974bb442f3153e07"
STOP = 1798565100
def check(x):
    if not x:
        raise ValueError("policy")
def sha(data):
    return hashlib.sha256(data).hexdigest()
def digest(x):
    return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) and x!="0"*64

def verify(raw, expected, network, runner, now):
    check(digest(expected) and hmac.compare_digest(sha(raw),expected))
    m=json.loads(raw)
    check(set(m)=={"network","chain","supply","runner","authority","peer_authority","floor","stop","cost_until","governance","restore","mode"})
    check(network in (LIGHT,CONSTITUTIONAL) and m["network"]==network and m["mode"]=="TEST")
    for key in ("chain","runner","authority","peer_authority","floor","governance","restore"):
        check(digest(m[key]))
    check(m["authority"]!=m["peer_authority"])
    check(type(m["supply"]) is int and m["supply"]==(10000 if network==LIGHT else 1000000000))
    check(type(m["stop"]) is int and type(m["cost_until"]) is int and now<m["stop"]<=m["cost_until"])
    if network==LIGHT:
        check(m["chain"]==CHAIN and m["floor"]==TIP and m["stop"]==STOP)
    else:
        check(m["chain"]!=CHAIN and m["floor"]!=TIP)
    check(runner.is_file() and not runner.is_symlink() and sha(runner.read_bytes())==m["runner"])
    return m

def persist(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)
    fd=os.open(path.parent,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def mark_stop(state):
    """Existence alone signals STOP. Never replace an existing marker."""
    directory=os.open(state,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
    try:
        try: marker=os.open("STOP",os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600,dir_fd=directory)
        except FileExistsError: pass
        else:
            try: os.fsync(marker)
            finally: os.close(marker)
        os.fsync(directory)
    finally:
        os.close(directory)

class Supervisor:
    def __init__(self,network,release,state,expected,*,preview=False):
        check(network in (LIGHT,CONSTITUTIONAL))
        self.n,self.release,self.state,self.expected=network,release,state,expected
        self.preview=preview
        self.intent=state/"intent"
        self.lock=threading.RLock()
        self.owner=None
        self.pid=os.getpid()
        self.child=None
        self.deadline=None
        self.reason="STOPPED"
        self.last=time.time()
        self.draining=False
        self.attempts=0
        self.next_check=0

    def claim(self):
        """Linux, one retained volume. Contenders never rewrite the owner's intent."""
        check(self.pid==os.getpid())
        if self.owner is not None:
            check(os.path.samestat(os.fstat(self.owner),self.state.lstat()))
            return True
        fd=os.open(self.state,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: return False
            check(os.path.samestat(os.fstat(fd),self.state.lstat()))
            self.owner=fd
            return True
        finally:
            if self.owner is None: os.close(fd)

    def release_owner(self):
        if self.owner is not None:
            # Don't LOCK_UN. A surviving runner must retain its inherited lock.
            os.close(self.owner)
            self.owner=None

    def still_owner(self):
        try:
            return (self.owner is not None and self.pid==os.getpid()
                    and os.path.samestat(os.fstat(self.owner), self.state.lstat()))
        except OSError:
            return False

    def stop_requested(self):
        with self.lock:
            return os.path.lexists(self.state/"STOP") or (
                self.intent.is_file() and not self.intent.is_symlink() and self.intent.read_bytes()==b"STOP"
            )

    def policy(self):
        check(not self.preview)
        now=time.time()
        check(now>=self.last)
        self.last=now
        m=verify((self.release/"manifest.json").read_bytes(),self.expected,self.n,self.release/"runner",now)
        if self.deadline is None:
            self.deadline=time.monotonic()+m["stop"]-now
        check(time.monotonic()<self.deadline and not os.path.lexists(self.state/"STOP"))
        return m

    def terminate(self):
        check(self.pid==os.getpid())
        if self.child:
            if self.child.poll() is None:
                self.child.terminate()
                try: self.child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    self.child.wait()
            self.child=None
        self.release_owner()

    def command(self,action):
        with self.lock:
            if action=="stop":
                self.draining=True
                try:
                    if not self.claim() or (self.child and self.child.poll() not in (None,75)) or (
                            os.path.lexists(self.intent) and (
                            self.intent.is_symlink() or not self.intent.is_file() or
                            self.intent.read_bytes() not in (b"STOP", self.expected.encode()))):
                        # Preserve a HOLD or another supervisor's intent. The owner
                        # will see the independent STOP on its next policy check.
                        mark_stop(self.state)
                        self.reason="LOCKED"
                        return
                    persist(self.intent,b"STOP")
                finally: self.terminate()
                self.reason="STOPPED"
                return
            check(action in ("launch","recover") and self.child is None and self.owner is None)
            check(not self.preview and self.claim())
            try:
                self.policy()
                check(not self.intent.is_symlink())
                if action=="recover":
                    check(self.intent.read_bytes()==self.expected.encode())
                else:
                    check(not os.path.lexists(self.intent) or self.intent.read_bytes()==b"STOP")
                persist(self.intent,self.expected.encode())
            except BaseException:
                self.release_owner()
                raise
            self.draining=False
            self.attempts=0
            self.next_check=0
            self.tick()

    def tick(self):
        with self.lock:
            try:
                if self.preview:
                    # Never consume a retained intent or start a runner in the packaged preview.
                    self.terminate()
                    self.reason="LOCKED"
                    return
                if not self.claim():
                    self.reason="BUSY"
                    return
                check(not self.intent.is_symlink())
                if self.draining or not self.intent.exists() or self.intent.read_text()=="STOP":
                    self.terminate()
                    self.reason="STOPPED"
                    return
                check(self.intent.read_text()==self.expected)
                m=self.policy()
                if self.child and self.child.poll() is not None:
                    code=self.child.returncode
                    self.child=None
                    if code!=75:
                        persist(self.intent,b"HOLD")
                        self.reason="HOLD"
                        return
                    self.next_check=time.monotonic()+min(60,2**min(self.attempts,6))
                    self.attempts+=1
                if self.child is None:
                    if self.attempts>5:
                        persist(self.intent,b"HOLD")
                        self.reason="HOLD"
                        return
                    if time.monotonic()<self.next_check:
                        self.reason="RETRY"
                        return
                    # Resume only. Never initialize a ledger, issue funds or supply key material.
                    self.child=subprocess.Popen([str(self.release/"runner"),"resume",
                        "--network",self.n,"--manifest-sha256",self.expected,
                        "--deadline",str(m["stop"])],cwd=self.state,stdin=subprocess.DEVNULL,
                        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"},close_fds=True,
                        pass_fds=(self.owner,))
                self.reason="PROCESS_RUNNING"
            except (OSError,ValueError,KeyError,TypeError):
                self.reason="HOLD"
                if self.still_owner() and not self.draining and not self.intent.is_symlink():
                    try: persist(self.intent,b"HOLD")
                    except OSError: self.draining=True
                self.terminate()
            finally:
                if self.child is None and self.reason!="RETRY":
                    self.release_owner()

    def status(self):
        with self.lock:
            try: self.policy()
            except (OSError,ValueError,KeyError,TypeError): return "LOCKED"
            return self.reason

def bind_volume(state,network,token_hash):
    """Remember the console identity. Never adopt a nonempty, unbound state directory."""
    binding=state/"console.json"
    if not os.path.lexists(binding):
        check(not any(state.iterdir()))
        raw=json.dumps(dict(network=network,operator=token_hash,volume=os.urandom(32).hex())).encode()
        persist(binding,raw)
    check(binding.is_file() and not binding.is_symlink())
    row=json.loads(binding.read_bytes())
    check(row["network"]==network and row["operator"]==token_hash and digest(row["volume"]))
    return row["volume"]

def serve():
    network=os.environ["NETWORK"]
    svc=Supervisor(network,Path("/release"),Path("/state"),"",preview=True)
    root=Path(__file__).parent
    token_hash=Path("/run/operator.sha256").read_text("ascii").strip()
    check(digest(token_hash))
    svc.volume_id=bind_volume(svc.state,network,token_hash)
    origin=os.environ["ORIGIN"]
    check(re.fullmatch(r"http://127\.0\.0\.1:[0-9]{4,5}",origin))
    run_server(make_server(svc,network,token_hash,origin,root),svc)

def make_server(svc,network,token_hash,origin,root,address=("0.0.0.0",8080)):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,code,body,mime="application/json"):
            self.send_response(code)
            self.send_header("Content-Type",mime)
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; form-action 'none'")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if "http://"+self.headers.get("Host","")!=origin: return self.reply(403,b"{}")
            if self.path == "/?lang=fr": self.path="/"
            if self.path in ("/","/app.js","/app.css"):
                name,mime={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript"),"/app.css":("app.css","text/css")}[self.path]
                return self.reply(200,(root/name).read_bytes(),mime)
            if self.path!="/status": return self.reply(404,b"{}")
            with svc.lock:
                data=dict(network=network,status=svc.status(),preview=svc.preview,
                          stop_requested=svc.stop_requested())
            if hasattr(svc,"volume_id"): data["volume"]=svc.volume_id
            self.reply(200,json.dumps(data).encode())
        def do_POST(self):
            if (self.headers.get("Origin")!=origin or "http://"+self.headers.get("Host","")!=origin
                or not self.headers.get("Authorization","").startswith("Bearer ")
                or not hmac.compare_digest(sha(self.headers["Authorization"][7:].encode()),token_hash)):
                return self.reply(403,b"{}")
            try: svc.command(self.path[1:])
            except (ValueError,TypeError,KeyError,OSError): return self.reply(409,b"{}")
            self.reply(200,b"{}")
    return ThreadingHTTPServer(address,Handler)

def run_server(server,svc):
    done=threading.Event()
    signal.signal(signal.SIGTERM,lambda *_:done.set())
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        while not done.is_set():
            svc.tick()
            done.wait(1)
    finally:
        server.shutdown()
        with svc.lock:
            svc.draining=True
            svc.terminate()

if __name__=="__main__": serve()
