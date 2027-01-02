"""Use unchanged guarded Driver.block/campaign orchestration with local transport only.
Each role operation runs the exact field_worker in a separate child interpreter,
with its own private role root and extracted exact installed wheel. No AWS.
"""
import argparse,hashlib,importlib.util,json,os,shutil,subprocess,sys,time,uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def parallel(fn,items,n=7):
    with ThreadPoolExecutor(max_workers=n) as ex:return list(ex.map(fn,items))
def main():
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=("fallback","early"),required=True);p.add_argument("--kit",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--python",required=True);p.add_argument("--resume",action="store_true")
    a=p.parse_args();kit=a.kit.resolve();base=a.out.resolve()
    os.umask(0o077);base.mkdir(mode=0o700,parents=True,exist_ok=a.resume)
    cfg=base/"local-run.json"
    if a.resume:run=json.loads(cfg.read_text())["run"]
    else:run=uuid.uuid4().hex;cfg.write_text(json.dumps(dict(run=run,mode=a.mode)))
    assert json.loads(cfg.read_text())==dict(run=run,mode=a.mode)
    spec=importlib.util.spec_from_file_location("guarded_driver",kit/"drive_combined_field.py");d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
    m=json.loads((kit/"source-manifest.json").read_bytes())
    args=SimpleNamespace(run=run,workspace=str(base/"controller"),resume=a.resume,kit=str(kit),mode=a.mode,commit=m["source"],
        wheel_sha=m["wheel_sha256"],manifest_sha=sha((kit/"source-manifest.json").read_bytes()),worker_sha=sha((kit/"field_worker.py").read_bytes()),
        python=a.python,source_object=None,source_zip_sha=None,batch=1,round_wait=1800)
    class LocalDriver(d.Driver):
        def __init__(self):
            super().__init__(args);self.roles={n:base/"roles"/n for n in d.HOSTS};self.coldroot=base/"roles"/"keyless"
            self.logs=base/"operation-logs";self.logs.mkdir(mode=0o700,exist_ok=True);self.pid_count=0
        def scope(self):assert m["source"]=="28dfd9c3105380e664f02aea4174e08075b7a060"
        def local_path(self,n,rel):
            assert d.allowed(rel),rel
            root=self.roles[n];p=root/rel
            assert p.resolve()==p and p.is_relative_to(root)
            return p
        def write(self,n,rel,raw,mutable=False):
            p=self.local_path(n,rel);p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            if p.exists() and not mutable:assert p.read_bytes()==raw,(n,rel);return
            if mutable:
                assert rel.endswith("/inbox.json")
                version=p.with_name(p.name+".version-"+sha(raw))
                if not version.exists():version.write_bytes(raw)
                else:assert version.read_bytes()==raw
            t=p.with_name(p.name+".local-tmp")
            t.write_bytes(raw);t.replace(p)
        def broadcast(self,names,rel,raw):
            # Verify exact byte round trip through the same zlib transport representation;
            # no network/AWS access. Immutable role artifacts use exact byte checks.
            import zlib
            packed=zlib.compress(raw,6);chunks=[packed[i:i+d.CHUNK] for i in range(0,len(packed),d.CHUNK)]
            received=zlib.decompress(b"".join(chunks));assert sha(received)==sha(raw)
            for n in names:self.write(n,rel,received)
        def replace_public(self,names,rel,raw):
            assert rel.endswith("/inbox.json")
            for n in names:self.write(n,rel,raw,mutable=True)
        def receive(self,n,rel):
            p=self.local_path(n,rel);assert p.is_file() and not p.is_symlink()
            raw=p.read_bytes();self.log(dict(local_host=n,file=rel,sha256=sha(raw),bytes=len(raw)));return raw
        def exists(self,n,rel):
            p=self.local_path(n,rel);return p.is_file() and not p.is_symlink()
        def operate(self,names,op,h,probe=False):
            def go(n):
                root=self.coldroot if n=="keyless" else self.roles[n]
                cmd=[args.python,"-IB",str(HERE/"local_role_worker.py"),"--kit",str(kit),"--base",str(base),"--root",str(root),
                    "--host",n,"--run",run,"--mode",a.mode,"--op",op,"--height",str(h),"--wheel-sha",args.wheel_sha,
                    "--manifest-sha",args.manifest_sha,"--worker-sha",args.worker_sha,"--wait",str(args.round_wait)]
                if probe:cmd.append("--probe")
                start=time.monotonic();proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                out,err=proc.communicate(timeout=900)
                row=dict(local_host=n,op=op,height=h,probe=probe,pid=proc.pid,seconds=round(time.monotonic()-start,3),code=proc.returncode)
                name=f"{h:03d}-{op}-{n}-{proc.pid}-{time.time_ns()}.json"
                (self.logs/name).write_text(json.dumps(row|{"stdout":out[:3000],"stderr":err[:3000]},sort_keys=True))
                if proc.returncode:raise RuntimeError(f"{n} {op} H{h}: {err[:1000]}")
                return out
            return dict(zip(names,parallel(go,names),strict=True))
        def prepare(self):
            for n,root in self.roles.items():
                root.mkdir(mode=0o700,parents=True,exist_ok=True)
                for f in (d.WHEEL,"source-manifest.json","field_worker.py"):
                    dest=root/f
                    if not dest.exists():shutil.copyfile(kit/f,dest)
                    else:assert dest.read_bytes()==(kit/f).read_bytes()
            results=self.operate(list(d.HOSTS),"preflight",0)
            assert all(json.loads(v)==dict(source=args.commit,members=m["matched_members"],pq=2) for v in results.values())
            self.operate(list(d.HOSTS),"init",0)
            policies={}
            for n,obj in self.collect(list(d.HOSTS),"policies.json").items():
                assert not set(policies)&set(obj);policies.update(obj)
            self.broadcast([d.CO],"all-policies.json",d.encode(policies));self.operate([d.CO],"draft",0)
            self.broadcast(list(d.HOSTS),"profile.json",self.receive(d.CO,"profile.json"))
        def cold(self,h):
            r=self.coldroot;r.mkdir(mode=0o700,parents=True,exist_ok=True)
            old=self.roles[d.READ]
            for name in [d.WHEEL,"source-manifest.json","field_worker.py","profile.json"]+[f"seals/{i:03d}.json" for i in range(1,h+1)]+[f"stages/{h:03d}/witness-bundle.json"]:
                f=r/name;f.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                if not f.exists():shutil.copyfile(old/name,f)
                else:assert f.read_bytes()==(old/name).read_bytes()
            assert not (r/"private").exists()
            result=json.loads(self.operate(["keyless"],"cold",h)["keyless"])
            (base/"cold-result.json").write_text(json.dumps(result|{"scope_limit":"separate local process and directory; same local administrator, no physical custody"},sort_keys=True,indent=2))
            print("local cold detached",json.dumps(result),flush=True)
    driver=LocalDriver()
    try:driver.campaign()
    except BaseException as e:
        (base/"interrupted.json").write_text(json.dumps(dict(error=str(e),run=run)))
        raise
if __name__=="__main__":main()
