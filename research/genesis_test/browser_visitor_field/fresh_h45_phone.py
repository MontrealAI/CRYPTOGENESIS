"""Attended local entry of one cellular IPv4. No AWS calls or rule changes."""
from getpass import getpass,GetPassWarning
from ipaddress import IPv4Address
from pathlib import Path
import json,os,sys,time,warnings


def capture(root):
    warnings.simplefilter("error",GetPassWarning)
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ValueError
    st=root.lstat()
    if root.resolve(strict=True)!=root or st.st_uid!=os.getuid() or st.st_mode&0o077:
        raise ValueError
    ip=IPv4Address(getpass("iPhone cellular IPv4 (hidden): ").strip())
    if not ip.is_global or ip.is_multicast:
        raise ValueError
    fd=os.open(root/"cellular.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as out:
        json.dump(dict(observed_at=int(time.time()),source=str(ip),port=443),out,
                  sort_keys=True,separators=(",",":"))
        out.flush()
        os.fsync(out.fileno())


if __name__=="__main__":
    try:
        capture(Path(sys.argv[1]))
    except (ValueError,OSError,GetPassWarning,KeyboardInterrupt,EOFError,IndexError):
        sys.exit("HOLD | no route authorized")
    print("PHONE STAGED | NO RULE OPENED")
