"""Mac-only private route input check. No provider calls or authorization."""
from hashlib import sha256
from ipaddress import IPv4Address
import json,os,stat
from pathlib import Path


def need(ok):
    if not ok:
        raise ValueError("cellular record mismatch")


def load_address(folder,expected_sha,earliest,now):
    """earliest must come from the actual operator observation window."""
    path=Path(folder)
    need(path.is_absolute() and path.resolve(strict=True)==path and
         type(earliest) is type(now) is int and 0<earliest<=now)
    d=os.open(path,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(d)
        need(st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700)
        fd=os.open("cellular.json",os.O_NOFOLLOW|os.O_RDONLY|os.O_NONBLOCK,dir_fd=d)
        with os.fdopen(fd,"rb") as f:
            before=os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_uid==os.getuid()
                 and stat.S_IMODE(before.st_mode)==0o600 and before.st_nlink==1
                 and 0<before.st_size<=256)
            raw=f.read(257)
            after=os.stat("cellular.json",dir_fd=d,follow_symlinks=False)
            need(os.path.samestat(before,after) and before.st_ctime_ns==after.st_ctime_ns
                 and len(raw)==before.st_size)
    finally:
        os.close(d)
    row=json.loads(raw)
    need(type(row) is dict and set(row)=={"observed_at","source","port"}
         and json.dumps(row,sort_keys=True,separators=(",",":")).encode()==raw
         and type(row["observed_at"]) is int and earliest<=row["observed_at"]<=now
         and type(row["port"]) is int and row["port"]==443)
    ip=IPv4Address(row["source"])
    need(str(ip)==row["source"] and ip.is_global and not ip.is_multicast
         and sha256(str(ip).encode()).hexdigest()==expected_sha)
    return str(ip)


def route_pin(folder,expected_sha,earliest,now,run,mac):
    from fresh_h45_provider import digest,pin
    ip=load_address(folder,expected_sha,earliest,now)
    need(pin(run) and str(IPv4Address(mac))==mac and ip!=mac)
    return digest(dict(run=run,source=ip+"/32",port=443))
