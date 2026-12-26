"""Offline package check with staged sources and a synthetic, expired case."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from fresh_h45_delivery import derive, STAGE, WIRE

def verify(base,guest):
    def take(name,pin):
        for p in base.rglob(name):
            if p.is_symlink() or not p.is_file():
                continue
            b=p.read_bytes()
            if sha256(b).hexdigest()==pin:
                return b
        raise ValueError(name)
    stage=take("payment_boot_source_stage.py",STAGE)
    wire=take("payment_boot_delivery.py",WIRE)
    installer,delivery=derive(stage,wire)
    env={}
    exec(delivery,env)
    h=env["h"]
    receipt=b'{"test":true}'
    run=h(b"offline")
    case=dict(schema="community-00001-h45-inactive-seat-stage/1",seat="seat-a",
              run=run,stop_readback=h(receipt),expires=0)
    raw=json.dumps(case,sort_keys=True,separators=(",",":")).encode()+b"\n"
    files={"payment_boot_source_stage.py":installer,"pending_boot_installer.py":
           take("pending_boot_installer.py",env["FENCE"]),"seat-case.json":raw,
           "stop-receipt.json":receipt,"bundle/payment_guest_bootstrap.py":
           (guest/"payment_guest_bootstrap.py").read_bytes()}
    for p in (guest/"sources").iterdir():
        files["bundle/sources/"+p.name]=p.read_bytes()
    args=(h(raw),run,"seat-a")
    archive=env["make_archive"](files,*args)
    env["fixed_remote_command"](archive,*args,h(archive))
    for key in ("payment_boot_source_stage.py","bundle/sources/fresh_h45_seat.py",
                "stop-receipt.json","bundle/payment_guest_bootstrap.py"):
        try:
            env["make_archive"]({**files,key:files[key]+b"x"},*args)
        except ValueError:
            continue
        raise AssertionError(key)
    print("H45 inactive archive verified",len(files),"entries, 4 changes rejected. No SSH.")
if __name__=="__main__":
    verify(*map(Path,sys.argv[1:]))
