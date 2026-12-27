from pathlib import Path
from fresh_h45_guest_build import build,sha256
import sys,tempfile,os
base,overlay,target=map(Path,sys.argv[1:])
os.umask(0o077)
h=lambda b:sha256(b).hexdigest()
def measured(folder,manifest,pin):
 raw=(folder/manifest).read_bytes()
 if h(raw)!=pin: raise ValueError("source inventory changed")
 result={}
 for line in raw.decode().splitlines():
  digest,name=line.split("  ")
  data=(folder/name).read_bytes()
  if h(data)!=digest or name in result or Path(name).name!=name:raise ValueError("invalid source")
  result[name]=data
 return result
files=measured(base,"SHA256SUMS","a84960f60de7f2156c7837c1129e3b17ef35ce7df6dd81031a6cec0b182c021a")
extra=measured(overlay,"SHA256SUMS","94324bc83ae25faf8b292c4650e0b60cfaebc437050132838f6018f0d67585af")
patch=build(files["payment_guest_assembly.py"],(base/"payment_guest_bootstrap.py").read_bytes())
files["payment_guest_assembly.py"]=patch["payment_guest_assembly.py"]
for n in ("fresh_h45_seat","fresh_h45_binding","fresh_h45_provider","fresh_h45_receipts","payment_h4_report_barrier"):
 files[n+".py"]=extra[n+".py"]
files["payment_provider_gate.py"]=(base/"payment_provider_gate.py").read_bytes()
if h(files["payment_provider_gate.py"])!="e713f146f51ca29af90817c9574403aeffddf447ac67792827cb11d17ccaf2c1": raise ValueError("provider dependency changed")
p=Path(tempfile.mkdtemp(prefix="h45-guest-inactive-",dir=target))
root=p/"sources"
root.mkdir(mode=0o700)
for n,b in files.items():
 (root/n).write_bytes(b)
m="".join(h(b)+"  "+n+"\n" for n,b in sorted(files.items())).encode()
(root/"SHA256SUMS").write_bytes(m)
boot=patch["payment_guest_bootstrap.py"]
(p/"payment_guest_bootstrap.py").write_bytes(boot)
print("FRESH SOURCES",p.name,len(files),h(m),h(boot))
