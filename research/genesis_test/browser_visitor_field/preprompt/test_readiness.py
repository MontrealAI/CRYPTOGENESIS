import sys,subprocess,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readiness import *
from copy import deepcopy
now=int(time.time())
r="1"*64
tip="a"*96+":"+"b"*96
ids={n:"i-"+str(i)*17 for i,n in enumerate(SEATS,1)}
gw="i-"+"5"*17
origin="https://test.example:8443"
ev=dict(schema="community-00001-preprompt-readiness/1",run_id=r,before=now-2,stop_at=now+1200,
gateway=gw,validators=ids,expected_origin=origin,expected_app_sha256="4"*64,checkpoint_tip=tip,
source_pins={n:"3"*64 for n in NAMES})
base={"artifact_sha256":"3"*64,"run_id":r,"seen":now-1}
ev["observations"]={k:{**base,**v} for k,v in {
"stock-image":dict(runtime=RUNTIME,modules=770,inventory=1448,authenticated=True,disabled_check=True,prebuilt=True),
"history":dict(height=2,tip=tip,independent_replay=True,staged=True),
"guest-dependencies":dict(staged=True,manifest_verified=True,renewal_pending=True,seats=list(SEATS)),
"owner-helper":dict(inert=True,transport_verified=True,owner_start_marker_absent=True),
"gateway":dict(origin=origin,peer_verified=True,https_status=200,app_sha256="4"*64,read_only=True),
"controls":dict(independent_readback=True,cash_increment_zero=True,edge_aws_stop=now+1200,
                temporary_cleanup_enabled=True,validator_aws_stop=now+1100,covered=[gw,*ids.values()]),
"channel":dict(known_hosts_verified=True,actual_socket_path_verified=True,
               socket_paths={n:f"/tmp/z/{n}.socket" for n in SEATS})
}.items()}
assert check(ev,now)["height"]==2
cp=dict(schema="cryptogenesis.checkpoint-bundle.v1",statement=dict(block_id=tip,height=2,issued_at=now-1,valid_until=now+900),approvals={})
assert cutoff(ev,cp,now)["guest_stop"]==now+899
cp["statement"]["valid_until"]=now+1400
assert cutoff(ev,cp,now)["guest_stop"]==now+1070
for name,key,val in [
 ("stock-image","prebuilt",False),("history","height",1),("guest-dependencies","staged",False),
 ("owner-helper","inert",False),("gateway","peer_verified",False),("gateway","read_only",False),
 ("gateway","app_sha256","f"*64),("controls","covered",[gw]),("controls","independent_readback",False),
 ("channel","actual_socket_path_verified",False),("channel","socket_paths",{n:"/tmp/"+"x"*200+f"/{n}.socket" for n in SEATS})]:
 bad=deepcopy(ev);bad["observations"][name][key]=val
 try: check(bad,now)
 except ValueError: continue
 raise AssertionError((name,key))
cp["statement"]["valid_until"]=now-1
try: cutoff(ev,cp,now)
except ValueError: pass
else: raise AssertionError("expired witness accepted")
with tempfile.TemporaryDirectory() as d:
 path=Path(d)/"evidence.json"
 os.umask(0o077)
 path.write_text(json.dumps(ev))
 h=sha256(path.read_bytes()).hexdigest()
 script=Path(__file__).with_name("readiness.py")
 result=subprocess.run([sys.executable,"-ISB",str(script),"preprompt",str(path),h],capture_output=True,text=True)
 assert result.returncode==0 and json.loads(result.stdout)["evidence_only"] is True
 result=subprocess.run([sys.executable,"-ISB",str(script),"preprompt",str(path),"0"*64],capture_output=True,text=True)
 assert result.returncode!=0 and not result.stdout
print("PASS synthetic readiness, both actual cutoff sources, 11 prerequisite refusals, expired witness, CLI pin")
