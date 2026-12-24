"""Operator-side public-window dispatch. SDK remains in CloudShell."""
import base64,json,os,re,socket,subprocess,sys,time,threading,shlex,select
from pathlib import Path
from secrets import token_hex
from community_host_delivery import root,pack,sha,pin,check,KIT
from fresh_h45_cloud import collect,public_status
from fresh_h45_gateway_connection import transport
from fresh_h45_link import Window,Stream
from community_provider import Provider

def remaining(stop):
    left=stop-int(time.time())
    check(0<left<=3600)
    return left

def ssh(cfg,command,stop):
    known=Path(cfg["known_hosts"])
    check(not known.is_symlink() and sha(known.read_bytes())==cfg["known_hosts_sha"])
    parts=known.read_text().split()
    check(len(parts)==3)
    plan={"gateway":dict(host=pin(dict(host=cfg["instance"])),fingerprint=sha(base64.b64decode(parts[2],validate=True)))}
    return transport(cfg,plan,command,remaining(stop))

def seat_ssh(cfg,seat,command,stop):
    known=Path(cfg["known_hosts"])
    check(not known.is_symlink() and sha(known.read_bytes())==cfg["known_hosts_sha"])
    alias="community-00001-"+seat
    check(len(known.read_text().splitlines())==4 and
          sum(l.startswith(alias+" ssh-ed25519 ") for l in known.read_text().splitlines())==1)
    key=Path(cfg["identity"])
    check(key.resolve(strict=True)==key and key.stat().st_uid==os.getuid() and not key.stat().st_mode&0o077)
    check(cfg["aws"] in ("/usr/local/bin/aws","/usr/bin/aws"))
    proxy=shlex.join([cfg["aws"],"--no-cli-pager","--region","us-east-2","ec2-instance-connect",
        "open-tunnel","--instance-id",cfg["seats"][seat]["instance"],"--instance-connect-endpoint-id",
        cfg["endpoint"],"--remote-port","22","--max-tunnel-duration",str(remaining(stop))])
    opts=["BatchMode=yes","StrictHostKeyChecking=yes","HostKeyAlgorithms=ssh-ed25519",
          "GlobalKnownHostsFile=/dev/null","UpdateHostKeys=no","IdentitiesOnly=yes","IdentityAgent=none",
          "ClearAllForwardings=yes","ControlMaster=no","ControlPath=none","HostKeyAlias="+alias,
          "UserKnownHostsFile="+str(known),"ProxyCommand="+proxy]
    return ["/usr/bin/ssh","-F","/dev/null","-T",*[x for o in opts for x in ("-o",o)],
            "-i",str(key),"ubuntu@dummy",command]

def command(src,args,mode):
    cmd=["sudo","-n","--"]
    if mode=="seat":cmd+=["/usr/bin/unshare","--mount","--propagation","private","--"]
    cmd+=["/usr/bin/env","-i","PATH=/usr/bin:/bin","LC_ALL=C"]
    if mode in ("seat","deposit"):
        lib=str(KIT/"candidate/lib")
        cmd+=["LD_LIBRARY_PATH="+lib,"CRYPTOGENESIS_BUNDLED_LIBCRYPTO="+lib+"/libcrypto.so.3",
              "CRYPTOGENESIS_LIBSODIUM="+lib+"/libsodium.so.23",str(KIT/"python/bin/python3.12")]
    else:cmd+=["/usr/bin/python3"]
    return shlex.join(cmd+["-ISB","-c",src,*args])

def wire(cfg,payload,mode,src):
    header=json.dumps(cfg,sort_keys=True,separators=(",",":")).encode()
    data=len(header).to_bytes(4,"big")+header+payload
    return command(src,[mode,cfg["run"],str(cfg["stop"]),pin(cfg),sha(data),str(len(data))],mode),data

def opened(argv,data,stop):
    p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    os.set_blocking(p.stdin.fileno(),False)
    pending=memoryview(data)
    while pending:
        check(select.select([],[p.stdin],[],remaining(stop))[1])
        try:n=os.write(p.stdin.fileno(),pending[:65536])
        except BlockingIOError:continue
        check(n>0)
        pending=pending[n:]
    return p

def renew_connection(cfg,stop,seat=None):
    from fresh_h45_instance_connect import refresh
    target=cfg if seat is None else cfg["seats"][seat]
    host=pin(dict(host=target["instance"]))
    plan=dict(stop=dict(at=stop),approved_from=stop-3600)
    if seat is None:plan["gateway"]=dict(host=host)
    else:plan["seats"]={seat:dict(host=host,volume=pin(dict(volume=target["volume"])))}
    refresh(cfg,plan,seat)

class Hosts:
    def __init__(self,op,inputs,out):
        self.op,self.out=op,out
        self.g=op["gateway"]
        self.t=op["transport"]
        self.src=Path(__file__).with_name("community_host_delivery.py").read_text()
        self.seat=pack(inputs/"seat","seat")
        self.edge=pack(inputs/"edge","edge")
        doc=(inputs/"reports.json").read_bytes()
        check(pin({"reports.json":sha(doc)})=="64ba0aebd9daf20883376468f3577fffc08c9a0f7a7966d33f6632f259577966")
        self.reports=json.loads(doc)
        self.lego=(inputs/"lego.tgz").read_bytes()
        self.probe_src=(inputs/"payment_h4_tls_probe.py").read_bytes()
        self.cert=(inputs/"fresh_h45_certificate.py").read_text()
        check(sha(self.lego)=="7cc659e72831edb002a772269b8c23eddb258f620ab2b3406bda52ea3223aa24")
        check(sha(self.probe_src)=="bfa3760154d0ee9560ddcd515a7af5b9a9a7663dff59bfc1f525fdd1fcb397f2")
        self.tls={}
        exec(compile(self.probe_src,"<measured-observer>","exec"),self.tls)
        self.cfgs={}
        self.children={}
    def record(self,name,record):
        with (self.out/(name+".json")).open("x") as f:
            json.dump(record,f,sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
    def issue(self,ip,run,stop):
        cmd=command(self.cert,["issue",run,ip,str(stop)],"certificate")
        renew_connection(self.g,stop)
        argv=ssh(self.g,cmd,stop)
        # Only retry SSH readiness, never repeat a certificate order.
        while time.time()<stop-3000:
            if subprocess.run(ssh(self.g,"/usr/bin/true",stop),stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:break
            time.sleep(3)
        else:raise ValueError("gateway SSH unavailable")
        renew_connection(self.g,stop)
        result=subprocess.run(argv,input=self.lego,stdout=subprocess.PIPE,timeout=remaining(stop))
        check(result.returncode==0 and result.stdout.strip()==b"certificate installed")
        cmd=command(self.cert,["probe",run,ip,str(stop)],"certificate")
        self.token,self.ack=token_hex(32),token_hex(32)
        packet=json.dumps(dict(source=self.probe_src.decode(),token=self.token,ack=self.ack)).encode()+b"\n"
        renew_connection(self.g,stop)
        p=self.preview=opened(ssh(self.g,cmd,stop),packet,stop)
        check(select.select([p.stdout],[],[],remaining(stop))[0])
        data=json.loads(p.stdout.readline(65536))
        self.loopback=data["result"]
        check(self.loopback["qualified"] is True)
        return self.loopback["peer_sha256"]
    def probe(self,ip,leaf,run,stop):
        result=self.tls["qualify_private_probe"](ip,"external-exact-ip",self.token,self.ack.encode(),int(time.time()),stop)
        verdict=self.tls["compare_private_probes"](self.loopback,result)
        self.record("probe",verdict)
        p=self.preview
        p.stdin.write(b"close\n")
        p.stdin.flush()
        check(p.stdout.readline(256).strip()==b"preview closed" and p.wait(timeout=remaining(stop))==0)
        check(verdict["qualified"] is True and result["peer_sha256"]==leaf)
        self.server=leaf
        return True
    def attach(self,plan,source,client):
        stop,run=plan["stop"],plan["run"]
        home=root(run)
        for seat,row in self.t["seats"].items():
            cfg=dict(row,run=run,stop=stop,seat=seat,report=self.reports[seat],kit=str(KIT),
                     control=str(home),lock_root="/run/community-public-seat-locks",mount=str(home/"state"),
                     device=pin(dict(volume=row["volume"])))
            self.cfgs[seat]=cfg
            cmd,data=wire(cfg,self.seat,"seat",self.src)
            renew_connection(self.t,stop,seat)
            self.children[seat]=opened(seat_ssh(self.t,seat,cmd,stop),data,stop)
        edge=dict(source=source,run=run,stop=stop,server=self.server,client=client,ip=plan["gateway_ip"],
            room=self.op["room"],module_pin="3e852f25e1b4dc37b53bcae18f2a0e7b4b6c363327e1e6a5634d62f1290049ce")
        cmd,data=wire(edge,self.edge,"edge",self.src)
        renew_connection(self.g,stop)
        self.children["edge"]=opened(ssh(self.g,cmd,stop),data,stop)
        check(all(p.poll() is None for p in self.children.values()))
    def deposit(self,stream,stop):
        try:
            while True:
                raw=stream.read(4096)
                d=json.loads(raw)
                seat=d["seat"]
                cfg=self.cfgs[seat]
                check(d["run"]==cfg["run"] and d["stop"]==stop)
                cmd,data=wire(cfg,raw,"deposit",self.src)
                renew_connection(self.t,stop,seat)
                reply=subprocess.run(seat_ssh(self.t,seat,cmd,stop),input=data,stdout=subprocess.PIPE,
                    check=True,timeout=remaining(stop)).stdout.strip()
                check(reply==sha(raw).encode())
                stream.write(reply)
        finally:stream.close()
