"""Local-only separate process entry to unchanged field_worker operations.
The production field CLI restricts /var/tmp; this adapter confines local role
roots to this explicit experiment directory instead. No AWS or network.
"""
import argparse,hashlib,importlib.util,json,os,sys,time
from pathlib import Path
a=argparse.ArgumentParser()
for k in ("kit","base","root","host","run","mode","op","wheel_sha","manifest_sha","worker_sha"):a.add_argument("--"+k.replace("_","-"),required=True)
a.add_argument("--height",type=int,default=0);a.add_argument("--wait",type=int,default=1800);a.add_argument("--probe",action="store_true")
x=a.parse_args();base=Path(x.base).resolve();root=Path(x.root).resolve();kit=Path(x.kit).resolve()
assert root==base/"roles"/x.host and root.is_dir() and not Path(x.root).is_symlink()
assert root.stat().st_mode&0o077==0 and root.is_relative_to(base)
# Scheduling only: pause a competing early campaign before a new height
# request, never during an active native round or after a signing mutation.
if x.mode=="early" and x.op=="request" and (base.parent/"pause-early").is_file():
    print("intentional local scheduling pause at clean height boundary; no operation performed",file=sys.stderr)
    sys.exit(75)
source=kit/"field_worker.py";assert hashlib.sha256(source.read_bytes()).hexdigest()==x.worker_sha
spec=importlib.util.spec_from_file_location("exact_field_worker",source);w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
os.umask(0o077)
m=w.install(root,x.wheel_sha,x.manifest_sha);w.imports(root)
if x.op=="preflight":
    c=w.crypto();k=w.wallet.new_keys(c,w.L.PQ_ONLY_ALGORITHMS);msg=b"local actual backend self-check"
    sig=w.wallet.sign_message(c,k,msg);assert all(c.verify(n,k[n].public_key,s,msg) for n,s in sig.items())
    print(json.dumps(dict(source=m["source"],members=len(m["package_files"]),pq=len(sig))));sys.exit()
if x.op=="init":w.create_role(root,x.host,x.run,x.mode);print(json.dumps(dict(source=m["source"],members=len(m["package_files"]))));sys.exit()
if x.op=="draft":w.draft(root,x.run,x.mode);sys.exit()
p=w.profile(root,x.run,x.mode);h=x.height
ops={"request":lambda:w.request(root,p,x.mode,h,x.probe),"sign":lambda:w.sign_request(root,p,x.mode,h,x.probe),
     "assemble":lambda:w.assemble(root,p,x.mode,h,x.probe),"phase":lambda:w.phase(root,p,x.mode,h,w.ASSIGN[x.host][0],x.wait),
     "seal":lambda:w.seal(root,p,x.mode,h),"install":lambda:w.install_seal(root,p,h,x.host),
     "statement":lambda:w.statement(root,p,h),"witness":lambda:w.witness(root,p,h,w.ASSIGN[x.host][0]),
     "witness-bundle":lambda:w.witness_bundle(root,p,h),"reader":lambda:w.reader(root,p,h),
     "summary":lambda:w.summary(root,p,h,x.mode),"cold":lambda:w.cold(root,p,h)}
if x.op=="status":print(json.dumps(dict(installed_height=w.height(root),source=m["source"])));sys.exit()
assert x.op in ops and 1<=h<=len(w.phases(x.mode))
ops[x.op]()
