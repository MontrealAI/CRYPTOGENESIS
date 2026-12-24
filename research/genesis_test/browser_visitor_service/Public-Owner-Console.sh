#!/bin/bash
# Measured Ubuntu owner console for the first H5 public window.
set -euo pipefail
export PATH=/usr/bin:/bin
unset PYTHONPATH PYTHONHOME LD_PRELOAD LD_LIBRARY_PATH
umask 077
ulimit -c 0
test "$#" = 1 && test -t 0 && test -t 1 || exit 1
kit=$(mktemp -d)
trap 'rm -rf -- "$kit"' EXIT
cd -- "$1"
test ! -e STOP && test ! -L STOP || exit 1
S="$PWD/SOVEREIGN-Validator-TEST"
test ! -L "$S" && test "$(stat -c '%u:%a' .)" = "$(id -u):700" || exit 1
/usr/bin/python3 -ISB - "$S" <<'PY'
import sys,json,hashlib
from pathlib import Path
s=Path(sys.argv[1])
def check(ok):
    if not ok:raise SystemExit('Unverified runtime')
def digest(p):
    check(p.resolve(strict=True)==p and p.is_file())
    return hashlib.sha256(p.read_bytes()).hexdigest()
m=s/'MANIFEST.json'
check(digest(m)=='37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626')
check(not any(p.is_symlink() for p in s.rglob('*')))
check({str(p.relative_to(s)):digest(p) for p in s.rglob('*') if p.is_file() and p!=m}==json.loads(m.read_bytes())['files'])
PY
/usr/bin/python3 -ISB - "$kit" <<'PY'
from pathlib import Path
import sys,hashlib,subprocess
base="https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2fff632ab8285651b07803c7ee37fee37e22c1f8/research/genesis_test/"
for name,h in {"community_ubuntu.py":"2f1b36cd1be5b75869cd6fec1fc7e2ab6abb602c79f84d78a5b318c3fc59a0f4","community_watch.py":"df28033397bdfae3e0d60f9f44c6fd537b290fb293e82998b3a40d894f74574f","community_window.py":"687548990d12d7cd4fe0f0b3fc04df755ab30704d104a787e14d8ca822f88dde","community_owner_pipe.py":"71c50bef397a43d1aeacac6baa0023433b6d6d16a07943ed919a52f82aa8ec80","community_persistence.py":"c4ea3c5a86c5832624ed4a1e89e4f1bf49e1836e99d8b24ec65e45e506ab93ea","community_h5_policy.py":"68ca414595843ae411e1d388fcc283a9a7ba9b26de7213dd844d64abd1b49a69","community_bootstrap.py":"5b8ff4cd5e1d6091e9f149ef155b7d16f9999fc4ecbf1b2f0e30f3a4af723342","community_grant_gate.py":"f0198867222f7afb1074a7fab811b70c5185e707ec835ae8cf8de0aa6df0b62a","public_visitor_admission.py":"2d98fa60a661b58d9d154cadc7b06d6e00ceae27db2ff51fc948a1a26bc40487","adapter.py":"3cfeb55aa5f440eea100220ff81a9098744660a48187cdf8c5b19076c533f272","recover_h5.py":"1605f304838b38a636600a0abe2ab2bbf202c3001d61c67be57c558f295e62d5","guarded_h2_round.py":"f42b0c75ada63520d1dceb081572bee06e983c37632fd568c26b3932412057e3","fresh_h45_terminal.py":"db686e64a24b922ffb4917ab559102be568b937b69b1d210a136cd1f3f39a21e","fresh_h45_link.py":"0c0d91d110a4b308dbff096f004a5d55248f90f22d8f1efc33a26030ff2742ad"}.items():
    folder="browser_visitor_field/" if name.startswith("fresh_") or name in ("recover_h5.py","guarded_h2_round.py") else "browser_visitor_service/"
    data=subprocess.check_output(["/usr/bin/curl","-qfsS","--proto","=https",base+folder+name])
    if hashlib.sha256(data).hexdigest()!=h:raise SystemExit("Source hold: "+name)
    with (Path(sys.argv[1])/name).open("xb") as f:f.write(data)
PY
systemd-run --user --scope --quiet -p MemorySwapMax=0 /usr/bin/env -i PATH=/usr/bin:/bin HOME="$PWD" TERM="${TERM:-xterm}" LD_LIBRARY_PATH="$S/candidate/lib" CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$S/candidate/lib/libcrypto.so.3" CRYPTOGENESIS_LIBSODIUM="$S/candidate/lib/libsodium.so.23" "$S/python/bin/python3.12" -ISB -c '
import sys,os,hashlib,json,pwd,stat,warnings,getpass,time
from pathlib import Path
def require(ok):
    if not ok:raise SystemExit("PUBLIC HOLD | preserve journals")
stage=Path.cwd()
kit=Path(sys.argv[1])
pins={"community_ubuntu.py":"2f1b36cd1be5b75869cd6fec1fc7e2ab6abb602c79f84d78a5b318c3fc59a0f4","community_watch.py":"df28033397bdfae3e0d60f9f44c6fd537b290fb293e82998b3a40d894f74574f","community_window.py":"687548990d12d7cd4fe0f0b3fc04df755ab30704d104a787e14d8ca822f88dde","community_owner_pipe.py":"71c50bef397a43d1aeacac6baa0023433b6d6d16a07943ed919a52f82aa8ec80","community_persistence.py":"c4ea3c5a86c5832624ed4a1e89e4f1bf49e1836e99d8b24ec65e45e506ab93ea","community_h5_policy.py":"68ca414595843ae411e1d388fcc283a9a7ba9b26de7213dd844d64abd1b49a69","community_bootstrap.py":"5b8ff4cd5e1d6091e9f149ef155b7d16f9999fc4ecbf1b2f0e30f3a4af723342","community_grant_gate.py":"f0198867222f7afb1074a7fab811b70c5185e707ec835ae8cf8de0aa6df0b62a","public_visitor_admission.py":"2d98fa60a661b58d9d154cadc7b06d6e00ceae27db2ff51fc948a1a26bc40487","adapter.py":"3cfeb55aa5f440eea100220ff81a9098744660a48187cdf8c5b19076c533f272","recover_h5.py":"1605f304838b38a636600a0abe2ab2bbf202c3001d61c67be57c558f295e62d5","guarded_h2_round.py":"f42b0c75ada63520d1dceb081572bee06e983c37632fd568c26b3932412057e3","fresh_h45_terminal.py":"db686e64a24b922ffb4917ab559102be568b937b69b1d210a136cd1f3f39a21e","fresh_h45_link.py":"0c0d91d110a4b308dbff096f004a5d55248f90f22d8f1efc33a26030ff2742ad"}
require({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in kit.iterdir()}==pins)
sys.path.insert(0,str(kit))
from fresh_h45_terminal import PINS
def measure(f,h):
    require(f.resolve(strict=True)==f and hashlib.sha256(f.read_bytes()).hexdigest()==h)
measure(stage/"PREPARED.json","805b1d406218a6942cdbed3f0e86bbbe6c89c0ffaefb42a5ecdbacb14071d56d")
measure(stage/"SOURCE.sha256",json.loads((stage/"PREPARED.json").read_bytes())["source"])
inventory=dict(PINS)
for line in (stage/"SOURCE.sha256").read_text().splitlines():
    h,name=line.split("  ")
    inventory[name]=h
for n,h in inventory.items():measure(stage/n,h)
for n in ("source","owner-transport","settlement-verifier-v1"):
    files=list((stage/n).rglob("*"))
    require(not any(p.is_symlink() for p in files))
    require({str(p.relative_to(stage)) for p in files if not p.is_dir()}=={k for k in inventory if k.startswith(n+"/")})
sys.path[:0]=[str(stage/"SOVEREIGN-Validator-TEST/candidate/baseline"),str(kit)]
sys.path.extend(str(stage/n) for n in ("settlement-verifier-v1","source","owner-transport"))
from community_window import Window
from community_ubuntu import launch,local_binding
from community_owner_pipe import parse
from community_h5_policy import pin
from community_grant_gate import GrantGate
from community_persistence import Evidence
from community_bootstrap import initial
from community_watch import bind_owner
from owner_local_h4 import private,read,UNLOCK_SOURCE
from fresh_h45_link import binding
private(stage)
local_binding(stage/"deps")
warnings.simplefilter("error",getpass.GetPassWarning)
home=Path(pwd.getpwuid(os.getuid()).pw_dir)
sources=[]
vaults=[]
for root,dirs,files in os.walk(home,followlinks=False):
    for name in files:
        if name!="community-00001-private-test-vault.gpg" and not name.endswith(".py"):continue
        p=Path(root)/name
        try:
            st=p.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or p.resolve()!=p:continue
            if name.endswith(".py"):
                if 0<st.st_size<=131072 and hashlib.sha256(read(p,131072,private_mode=False)).hexdigest()==UNLOCK_SOURCE:sources.append(p)
            elif st.st_nlink==1 and not st.st_mode&0o077 and 0<st.st_size<=524288:vaults.append(p)
        except (OSError,ValueError):continue
require(len(vaults)==len(sources)==1)
directory=stage/"public-00001"
require(not os.path.lexists(directory) or not any(private(directory).iterdir()))
print("PUBLIC H5 | LOCKED | no signing | leave this terminal open")
expected=input("Independent public descriptor SHA256 > ").strip()
d=parse(input("Public controller descriptor JSON > ").strip().encode())
require(pin(d)==expected and set(d)=={"schema","run","stop","endpoint","identities","protection_pin"}
        and d["schema"]=="community-public-owner-launch/1")
endpoint=d["endpoint"]
measure(stage/"owner-link/local.der",endpoint["client"])
require(binding(d["run"],endpoint["client"],endpoint["server"],d["stop"])==endpoint["binding"])
def protection(run,stop):
    return run==d["run"] and stop==d["stop"] and not os.path.lexists(stage/"STOP")
window=Window(d["run"],d["stop"],protection)
directory.mkdir(mode=0o700,exist_ok=True)
def budget(raw):
    body=parse(raw)["body"]
    return (body["kind"]=="transfer" or (body["kind"]=="sponsor_account" and
            body["actor"]=="sponsor" and 2<=body["nonce"]<102 and body["payload"]["amount"]==25
            and body["payload"]["fee"]==14))
launch(stage=stage,source=sources[0],vault=vaults[0],window=window,endpoint=endpoint,
       directory=directory,identities=d["identities"],abuse_check=budget,protection_pin=d["protection_pin"])
' "$kit"
