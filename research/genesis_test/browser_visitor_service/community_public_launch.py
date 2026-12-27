"""First public window only. Default mode verifies static inputs without activation."""
import os,sys,time,json,socket,threading,subprocess,re
from pathlib import Path
from secrets import token_hex
from community_host_delivery import pin,sha,check
from community_hosts import Hosts,ssh,seat_ssh
from community_provider import Provider
from community_public_guard import live
from fresh_h45_sdk_pipe import supervise
from fresh_h45_cloud import collect,public_status
from fresh_h45_link import Stream,Window

def dispatch(aws,hosts,plan,inputs,out,client,paths):
    stop=plan["stop"]
    def launch(fd):
        parent,child=socket.socketpair()
        pipe=Stream(parent,Window(stop,lambda:time.time()<stop))
        worker=threading.Thread(target=hosts.deposit,args=(pipe,stop),daemon=True)
        fds={s:[p.stdout.fileno(),p.stdin.fileno()] for s,p in hosts.children.items()}
        doc=dict(plan=plan,pin=pin(plan),client=client,server=hosts.server,deposit=child.fileno(),sdk=fd,
                 fds=fds,archive=str(inputs/"seat/Community-00001-H5-Proof.tgz"),
                 review=str(inputs/"seat/review.zip"),directory=str(out))
        stock=os.environ["STOCK"]
        abi=os.environ["ABI"]
        args=[abi+"/ld-linux-x86-64.so.2","--library-path",abi+":"+stock+"/candidate/lib:"+stock+"/python/lib",
            stock+"/python/bin/python3.12","-ISB","-c",
            'import sys;sys.path[:0]=sys.argv[1:];import community_native_session as n;n.main(n.json.load(sys.stdin))',
            stock+"/candidate/baseline",*paths]
        proc=subprocess.Popen(args,env=dict(PATH="/usr/bin:/bin",CRYPTOGENESIS_BUNDLED_LIBCRYPTO=stock+
            "/candidate/lib/libcrypto.so.3",CRYPTOGENESIS_LIBSODIUM=stock+"/candidate/lib/libsodium.so.23"),
            pass_fds=(fd,child.fileno(),*[x for pair in fds.values() for x in pair]),stdin=subprocess.PIPE)
        child.close()
        worker.start()
        proc.stdin.write(json.dumps(doc).encode())
        proc.stdin.close()
        return proc
    supervise(aws,{pin(plan["cloud"]):plan["cloud"]},stop,launch)

def start(aws,inputs,out,paths,auth,activate=False):
    raw=(inputs/"operator.json").read_bytes()
    check(sha(raw)==auth["operator"])
    op=json.loads(raw)
    hosts=Hosts(op,inputs,out)
    check(sha(hosts.cert.encode())==auth["certificate"])
    source,=set(x for x in re.findall(rb"\b(?:\d+\.){3}\d+\b",(inputs/"route.json").read_bytes())
                if sha(x)==auth["route"])
    now=int(time.time())
    stop=((now+3600)//60)*60
    cfg=dict(op["cfg"],expires=stop+360,schedules=[])
    check(hosts.g["instance"]==cfg["gateway"] and len(hosts.t["seats"])==4 and
          {p["instance"] for p in hosts.t["seats"].values()}==set(cfg["hosts"])-{cfg["gateway"]})
    for t in (hosts.g,hosts.t):
        check(all(t[k]==cfg[k] for k in ("account","operator","endpoint")))
    ssh(hosts.g,"/usr/bin/true",stop)
    for s,p in hosts.t["seats"].items():
        seat_ssh(hosts.t,s,"/usr/bin/true",stop)
        check(cfg["hosts"][p["instance"]]["devices"]=={"/dev/sdf":p["volume"],"/dev/sda1":p["root_volume"]})
    challenge=token_hex(32)
    raw=collect(aws,cfg,pin(cfg),challenge)
    states=public_status(raw,cfg,pin(cfg),challenge,now,int(time.time()))
    check(set(states.values())=={"stopped"} and pin(raw["rules"])==auth["baseline"])
    plan=dict(cloud=cfg,start=now,stop=stop,run=token_hex(32),seats=hosts.t["seats"],
              role="arn:aws:iam::"+cfg["account"]+":role/"+cfg["schedule_group"]+"-stop",
              baseline=raw["rules"],baseline_pin=auth["baseline"])
    provider=Provider(aws,plan,pin(plan),hosts.record)
    print("BOUND | Free Plan active | 5 stopped | 9 encrypted volumes | original firewall | no schedules",flush=True)
    if not activate:return
    check(activate is True)
    final,evidence=provider.start(hosts.issue,hosts.probe)
    check(len(final["cloud"]["schedules"])==7)
    live(aws,final,pin(final))
    print("SEVEN VERIFIED | STOP",stop,flush=True)
    hosts.attach(final,source.decode(),auth["client"])
    live(aws,final,pin(final))
    dispatch(aws,hosts,final,inputs,out,auth["client"],paths)
