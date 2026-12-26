import sys,os,pathlib,base64,json,hashlib,time,stat,shutil,subprocess,types
P=pathlib.Path
def check(ok):
 if not ok:raise ValueError("RO hold")
def sha(b):return hashlib.sha256(b).hexdigest()
raw=sys.stdin.buffer.read((8<<20)+1)
check(len(raw)<=8<<20 and sha(raw)==sys.argv[1] and os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino)
d=json.loads(raw)
cfg=d["cfg"]
end=cfg["scope"]["stop"]
check(cfg["not_before"]<=time.time()<end and d["mode"]=="diagnostic-only")
fence=base64.b64decode(d["guard"],validate=True)
check(sha(fence)=="4ae07bc59b7f6ac053e6439c2d7b7cbaa3a15ae2b6886f16e7a0ba80186c4bbd")
g=types.ModuleType("measured")
exec(compile(fence,"<boot-fence>","exec"),g.__dict__)
kit=P("/opt/sovereign/pending-kit")
guard=g.BootFence(cfg,installed_kit=kit)
guard.check()
cfg["node"]=guard.resolved_node()
guard.check()
guard.owns(kit,"boot")
g.verify_stock(kit)
root=P("/run/sovereign-h4")
def mounts():return g.fs_readback(P("/proc/self/mountinfo").read_text())
check([r["fs"] for r in mounts() if r["target"]=="/run"]==["tmpfs"])
os.umask(0o077)
root.mkdir(mode=0o700)
born=root.lstat()
try:
 for name in ("data","provider","operator","original-state","device-locks","unused-claims","sources"):
  (root/name).mkdir(mode=0o700)
 files={k:base64.b64decode(v,validate=True) for k,v in d["files"].items()}
 check(sha(files["payment_guest_bootstrap.py"])=="2d4c076f8032ce6a06f52a5b9fdf5359bb5ec1225811977c80595af225e9e1d8")
 check(sha(files["sources/SHA256SUMS"])=="7e923d2d4ee54116ff7178149da1d0ef71148144ec2816143fd6b23c95e4fa5a")
 for k,b in files.items():
  check((k=="payment_guest_bootstrap.py" or k.startswith(("sources/","data/","provider/"))) and ".." not in P(k).parts and len(b)<=3<<20)
  with (root/k).open("xb") as f:f.write(b)
 boot=dict(source_dir=str(root/"sources"),source_pin=sha(files["sources/SHA256SUMS"]),guest_config=cfg,guest_config_pin=sha(g.canonical(cfg)),proofs=d["proofs"],provider=sha(files["provider/stop-readback.json"]),renewed_sha256=None)
 b=g.canonical(boot)
 with (root/"bootstrap.json").open("xb") as f:f.write(b)
 guard.check()
 check(time.time()<end-30)
 v=subprocess.run([str(kit/"python/bin/python3.12"),"-ISB","-c","import runpy,sys,json,traceback,pathlib\nclass UniqueStock(list):\n def __setitem__(self,k,v):\n  base=\"/opt/sovereign/pending-kit/candidate/baseline\"\n  if k==slice(None,0,None) and v==[base,\"/run/sovereign-h4/sources\"] and self.count(base)==1:\n   self.remove(base)\n  super().__setitem__(k,v)\nsys.path=UniqueStock(sys.path)\ntry:\n d=runpy.run_path(sys.argv[1])\n result=d[\"bootstrap\"](sys.argv[2],preflight=True)\n print(json.dumps(result,sort_keys=True,separators=(\",\",\":\")))\nexcept Exception as e:\n print(\"DIAG \"+type(e).__name__+\" \"+\" \".join(pathlib.Path(f.filename).name+\":\"+str(f.lineno) for f in traceback.extract_tb(e.__traceback__)[-6:]),file=sys.stderr)\n sys.exit(1)",str(root/"payment_guest_bootstrap.py"),sha(b)],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,check=True)
 guard.check()
 check(time.time()<end and len(v.stdout)<=16384)
finally:
 check(os.path.samestat(born,root.lstat()) and not any(r["target"]==str(root) or r["target"].startswith(str(root)+"/") for r in mounts()))
 shutil.rmtree(root)
print(json.dumps(dict(node=cfg["node"],run=cfg["scope"]["run"],report=v.stdout.decode("ascii")),sort_keys=True,separators=(",",":")))
