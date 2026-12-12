"""Keep diagnostics public without disclosing signer paths or command arguments."""
import json
from pathlib import Path
import re
import sys

trial, public = map(Path, sys.argv[1:])
lines = (trial/"stderr.log").read_text(errors="replace").splitlines()
frames = re.findall(r'File "[^"]*/([\w.-]+\.py)", line (\d+), in (\w+)', "\n".join(lines))
last = lines[-1] if lines else ""
reason = re.match(r"^[\w.]+(?:Error|Exception|Expired|Exit): [\w ,.()'-]{1,180}$", last)
if not reason:
    last = last.split(":",1)[0]
    if not re.fullmatch(r"[\w.]{1,50}", last):
        last = "stopped or detail withheld"
out = {"frames": frames[-15:], "cause": last, "gate_pass": False}
print(json.dumps(out))
(public/"failure.json").write_text(json.dumps(out))
