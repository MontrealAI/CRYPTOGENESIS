import sys,pathlib,json,hashlib,base64,time
s,stage,stock,src,root,w=map(pathlib.Path,sys.argv[1:7])
sys.path[:0]=list(map(str,(s,stage,stock,src)))
from fresh_h45_provider import digest,SEATS
from fresh_h45_link import fingerprint as h,binding
from payment_h4_controller import trusted_host_keys
if not __debug__ or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
 raise ValueError("isolated controller required")
cfg=json.loads((root/"verified-cloud.json").read_bytes())
folder=root/"approved-config"
prev=json.loads((folder/"aws_private.json").read_bytes())
known=pathlib.Path(prev["known_hosts"]).read_bytes()
keys={l.split()[0].removeprefix("community-00001-"):l.split()[2] for l in known.decode().splitlines()}
index=json.loads(next(root.rglob("seat-index.json")).read_bytes())["seats"]
seats={}
hosts={}
for seat in SEATS:
 a=prev["seats"][seat]
 b=json.loads((folder/(seat+"-install.json")).read_bytes())["case"]
 i=a["instance"]
 dev=cfg["hosts"][i]["devices"]
 assert b["volume"]==dev["/dev/sdf"]==a["volume"] and b["root_volume"]==dev["/dev/sda1"]
 hosts[seat]=dict(instance=i,volume=b["volume"],root_volume=b["root_volume"],node=b["node"])
 seats[seat]=dict(host=digest(dict(host=i)),volume=digest(dict(volume=b["volume"])),fingerprint=h(base64.b64decode(keys[seat])),binding=index[seat]["binding"],approval=index[seat]["expected_existing_approval_sha256"])
trusted_host_keys(known,seats)
transport=dict(account=cfg["account"],operator=cfg["operator"],endpoint=cfg["endpoint"],aws="/usr/local/bin/aws",known_hosts=prev["known_hosts"],identity=str(w/"ro-transport"),known_hosts_sha=h(known),seats=hosts)

import sys,pathlib,zipfile,io,json,hashlib
from fresh_h45_expected import original,digest,SEATS
from h3_payment_readback import certified_funded_floor
from cryptogenesis.crypto import OpenSSLCrypto
root=pathlib.Path(sys.argv[5])
z=zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(pathlib.Path.home()/"b4-inactive-private-stage.zip").read("return-browser-inputs.zip")))
get=lambda n:z.read("native-keyfree/"+n)
pins=get("proof-pins.json")
h=lambda b:hashlib.sha256(b).hexdigest()
assert h(pins.strip())=="c7612ab13cc96ca72b7f1eac4ef283f886ed94958b76d7767dd1ab56ee4d5565"
funded=certified_funded_floor(get("public-profile.json"),[get("seal-%d.json"%i) for i in (1,2,3)],get("witnessed-3.json"),json.loads(pins),OpenSSLCrypto())
t=json.loads(next(root.rglob("controller-preflight-targets.json")).read_bytes())
rows,tag=original(funded,next(root.rglob("seat-index.json")).read_bytes(),"fc57f47d19bffc0fb217196ad21b574f19bb63789bd8515066a60a3066d95712",get("review.zip"),{n:digest(dict(volume=t[n]["volume"])) for n in SEATS})

import re,shlex,subprocess,os
from cryptogenesis.codec import canonical
from fresh_h45_provider import H3
from payment_h4_controller import _pinned_ssh
from payment_h4_report_barrier import bind_reports
from fresh_h45_delivery import SOURCE,BOOT
guest=pathlib.Path(__file__).with_name("fresh_h45_read_guest.py").read_text()
def need(ok):
 if not ok:raise ValueError("read-only controller hold")
guard=(stage/"pending_boot_installer.py").read_bytes()
need(h(guard)=="4ae07bc59b7f6ac053e6439c2d7b7cbaa3a15ae2b6886f16e7a0ba80186c4bbd")
files={"payment_guest_bootstrap.py":(src.parent/"payment_guest_bootstrap.py").read_bytes(),"sources/SHA256SUMS":(src/"SHA256SUMS").read_bytes()}
need(h(files["payment_guest_bootstrap.py"])==BOOT and h(files["sources/SHA256SUMS"])==SOURCE)
for line in files["sources/SHA256SUMS"].decode().splitlines():
 pin,n=line.split("  ")
 b=(src/n).read_bytes()
 need(h(b)==pin)
 files["sources/"+n]=b
for n in ("public-profile.json","seal-1.json","seal-2.json","seal-3.json","witnessed-3.json","review.zip"):files["data/"+n]=get(n)
files["data/wal.py"]=files["sources/wal.py"]
p=json.loads(pins)
for seat in SEATS:
 need(rows[seat]["binding"]==seats[seat]["binding"] and rows[seat]["device"]==seats[seat]["volume"])
 need(h(canonical(dict(schema="community-00001-h3-readback/1",seat=seat,binding=rows[seat]["binding"],pins=p))+b"\n")==index[seat]["readback_plan_sha256"])
need(set(hosts[n]["instance"] for n in SEATS)==set(cfg["hosts"])-{cfg["gateway"]})
need(len(files)==41)
if len(sys.argv)==7:
 print("READY FOR READ-ONLY SERIAL RESOLUTION",len(hosts),len(files));sys.exit()
run,start,end=sys.argv[7:10];start,end=int(start),int(end)
need(re.fullmatch("[0-9a-f]{64}",run) and start<=time.time()<end-90 and end-start<=3600)
def aws(*args):
 return json.loads(subprocess.check_output([transport["aws"],"--region","us-east-2","--no-cli-pager","--output","json",*args],timeout=20))
def live():
 need(start<=time.time()<end-60)
 item=aws("scheduler","get-schedule","--group-name",cfg["schedule_group"],"--name","h45-"+run[:12]+"-stop")
 target=item["Target"]
 need(item["State"]=="ENABLED" and item["ScheduleExpression"]==time.strftime("at(%Y-%m-%dT%H:%M:%S)",time.gmtime(end)) and item["ScheduleExpressionTimezone"]=="UTC" and item["FlexibleTimeWindow"]["Mode"]=="OFF" and target["Arn"]=="arn:aws:scheduler:::aws-sdk:ec2:stopInstances" and json.loads(target["Input"])==dict(InstanceIds=sorted(cfg["hosts"])) and target["RoleArn"]=="arn:aws:iam::"+cfg["account"]+":role/"+cfg["schedule_group"]+"-stop")
 return digest(item["Target"])
who=aws("sts","get-caller-identity")
need(who["Account"]==cfg["account"] and digest({"operator":who["Arn"]})==transport["operator"])
stop_pin=live()
decision=digest(dict(action="read-only-original-h3",run=run,stop=stop_pin,expected=tag,transport=digest(transport)))
scope=dict(run=run,stop=end,devices={n:rows[n]["device"] for n in SEATS},h3_tip=H3,decision=decision)
out=w/(run+"-readonly");out.mkdir(mode=0o700)
answers={};nodes={}
for n in SEATS:
 need(live()==stop_pin and pathlib.Path(transport["known_hosts"]).read_bytes()==known)
 row=rows[n]
 data=canonical(dict(schema="community-00001-h3-readback/1",seat=n,binding=row["binding"],pins=p))+b"\n"
 receipt=dict(decision=decision,scope=digest(scope),seat=n,device=row["device"],stop=end,independent_stop_verified=True)
 files["data/h3-readback.json"]=data
 files["provider/stop-readback.json"]=canonical(receipt)+b"\n"
 base="/run/sovereign-h4/"
 c=dict(seat=n,scope=scope,scope_pin=digest(scope),volume=hosts[n]["volume"],root_volume=hosts[n]["root_volume"],node=None,mount=base+"original-state",kit="/opt/sovereign/pending-kit",control=base+"data",lock_root=base+"device-locks",claim_root=base+"unused-claims",readback_plan_pin=h(data),approval_pin=row["approval_sha256"],binding=row["binding"],retained_pin=row["stored_floor"],frame_bytes=0xffffffff,not_before=start)
 enc=lambda b:base64.b64encode(b).decode()
 wire=json.dumps(dict(mode="diagnostic-only",guard=enc(guard),cfg=c,proofs=p,files={k:enc(v) for k,v in files.items()}),separators=(",",":")).encode()
 cmd=shlex.join(["sudo","-n","--","/usr/bin/unshare","--mount","--propagation","private","--","/usr/bin/python3","-ISB","-c",guest,h(wire)])
 argv=_pinned_ssh(transport,dict(stop=dict(at=end)),n,cmd,int(time.time()))
 need(live()==stop_pin)
 az=aws("ec2","describe-instances","--instance-ids",hosts[n]["instance"])["Reservations"][0]["Instances"][0]
 need(az["State"]["Name"]=="running" and {m["DeviceName"]:m["Ebs"]["VolumeId"] for m in az["BlockDeviceMappings"] if m["Ebs"]["Status"]=="attached"}==cfg["hosts"][hosts[n]["instance"]]["devices"])
 need(aws("ec2-instance-connect","send-ssh-public-key","--instance-id",hosts[n]["instance"],"--availability-zone",az["Placement"]["AvailabilityZone"],"--instance-os-user","ubuntu","--ssh-public-key","file://"+transport["identity"]+".pub")["Success"] is True)
 print("READING",n,flush=True)
 proc=subprocess.run(argv,input=wire,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(end-time.time()-20,180))
 if proc.returncode:
  print("HOLD",n,re.findall(rb"(?m)^DIAG [A-Za-z0-9_.: <>-]{1,240}$",proc.stderr),proc.returncode,[x for x in ("Permission denied","AccessDenied","Host key verification failed","Connection refused","timed out","bootstrap refused","No such file","Unable to locate credentials","mismatch","missing-or-duplicate","not-proven","not-found","not-confirmed") if x.encode() in proc.stderr],re.findall(r'File "<string>", line ([0-9]+)',proc.stderr.decode(errors="ignore"))[-3:]);sys.exit(1)
 result=json.loads(proc.stdout)
 need(result["run"]==run and re.fullmatch("/dev/nvme[0-9]+n[0-9]+",result["node"]) and live()==stop_pin)
 nodes[n]=result["node"]
 answers[n]=result["report"].encode()
 with (out/(n+".json")).open("xb") as f:f.write(proc.stdout);f.flush();os.fsync(f.fileno())
 print("READ CLOSED",n,flush=True)
evidence,record=bind_reports(scope,digest(scope),answers,rows,now=int(time.time()))
need(live()==stop_pin)
with (out/"verified.json").open("xb") as f:f.write(canonical(dict(scope=scope,nodes=nodes,evidence=evidence,record=json.loads(record))));f.flush();os.fsync(f.fileno())
print("AUTHENTICATED READ ONLY",len(answers),"HEIGHT 3 PENDING 0 ORIGINAL GRANT 100 TOTAL 10000",h(record))
