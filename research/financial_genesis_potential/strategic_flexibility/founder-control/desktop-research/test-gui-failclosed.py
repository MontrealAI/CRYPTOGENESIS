"""Real TTY startup with deliberately absent display: must HOLD without vault prompt."""
import importlib.util,os,pty,select,sys
from pathlib import Path
base=Path(__file__).resolve().parent
for name in ("strategic_control_review","strategic_control_sign","strategic_control_desktop"):
    spec=importlib.util.spec_from_file_location("qualification."+name,base/"qualification"/(name+".py"))
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
pid,fd=pty.fork()
if pid==0:
    os.environ.pop("DISPLAY",None);os.environ.pop("WAYLAND_DISPLAY",None)
    try:os._exit(mod.main(["--interactive","--lang","en"]))
    except BaseException:os._exit(2)
data=b""
try:
    while True:
        ready,_,_=select.select([fd],[],[],10)
        assert ready,"native GUI fail-closed timeout"
        try:b=os.read(fd,4096)
        except OSError:break
        if not b:break
        data+=b
finally:os.close(fd)
_,status=os.waitpid(pid,0)
assert os.WIFEXITED(status) and os.WEXITSTATUS(status)==2
assert b"HOLD" in data and b"passphrase" not in data
print("PASS: actual protected interactive TTY launch with absent GUI display refused safely; no vault prompt, signature, output or submission.")
