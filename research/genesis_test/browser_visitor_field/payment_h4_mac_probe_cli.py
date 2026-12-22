#!/usr/bin/env python3
"""Run only the approved Mac HTTPS readiness probe from owner-private files.

No bearer, IP, local file location, AWS identifier or response body is written
to the public transcript. A caller may export the redacted, pinned verdict
only after confirming it matches the same authenticated field appointment.
"""
import argparse
import json
import os
import stat
import time
from pathlib import Path

from payment_h4_mac_route import check_mac_route


def need(ok, why):
    if not ok: raise ValueError(why)


def read_private(path, cap):
    q=Path(path)
    need(q.is_absolute() and q.resolve(strict=True)==q,"input must be an exact absolute regular file")
    parent=q.parent.stat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid==os.geteuid()
         and stat.S_IMODE(parent.st_mode)==0o700,"owner-only input directory required")
    fd=os.open(q,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_uid==os.geteuid()
             and stat.S_IMODE(before.st_mode)==0o600 and before.st_nlink==1
             and 0<before.st_size<=cap,"owner-only bounded input required")
        buf=f.read(cap+1)
        after=os.fstat(f.fileno())
        fields=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
        need(fields(before)==fields(after)==fields(q.lstat()) and len(buf)==before.st_size,
             "private input changed during read")
    return buf


def attempt(args):
    auth=read_private(args.placement,8192)
    witness=read_private(args.readback,8192)
    token=read_private(args.challenge,128).decode("ascii").strip()
    acknowledgement=read_private(args.acknowledgement,128)
    now=int(time.time())
    result=check_mac_route(auth,args.placement_pin,witness,args.readback_pin,token,acknowledgement,
                           args.readback_earliest,now)
    return {"schema":"community-00001-private-mac-route-verdict/1",
            "placement":args.placement_pin,"readback":args.readback_pin,
            "observed_at":now,"result":result}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--placement",required=True,type=Path)
    a.add_argument("--placement-pin",required=True)
    a.add_argument("--readback",required=True,type=Path)
    a.add_argument("--readback-pin",required=True)
    a.add_argument("--readback-earliest",required=True,type=int)
    a.add_argument("--challenge",required=True,type=Path)
    a.add_argument("--acknowledgement",required=True,type=Path)
    try:
        verdict=attempt(a.parse_args())
    except (KeyError,TypeError,ValueError,OSError):
        raise SystemExit("HOLD: Mac route inputs or live check did not verify")
    print(json.dumps(verdict,sort_keys=True,separators=(",",":")),flush=True)
    if verdict["result"]["qualified"] is not True:raise SystemExit(2)


if __name__=="__main__":
    main()
