"""Fixed H4 inactive boot envelope for the existing pinned EICE SSH transport.

No AWS calls, new credentials, shell execution, or live chain actions here.
The Mac Studio controller binds the current H4 authority, SSH host identity,
exact five-host STOP and cleanup before selecting this fixed remote command.
"""
import hashlib
import io
import json
import re
import shlex
import tarfile

INSTALLER = '213aaf9dedc132146cafecd55243ea948b19939f2432532a8a7441c449e9fc28'
FENCE = '4ae07bc59b7f6ac053e6439c2d7b7cbaa3a15ae2b6886f16e7a0ba80186c4bbd'
SOURCE = 'a84960f60de7f2156c7837c1129e3b17ef35ce7df6dd81031a6cec0b182c021a'
BOOTSTRAP = 'b09df1b4969fc5e51d5cfa9b52b6654997c841be51cde82c9d1e859a4b680c55'

# The same parser runs in the offline tests and in the fixed remote command.
PARSER = r'''
ARCHIVE_CAP = 4 << 20
FILE_CAP = 1 << 20
SEATS = ("seat-a","seat-b","seat-c","seat-d")
def need(ok):
    if not ok:
        raise ValueError("inactive H4 delivery scope mismatch")
def h(raw):
    return hashlib.sha256(raw).hexdigest()
def pin(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{64}",value) is not None
def decode(raw):
    def pairs(items):
        doc={}
        for k,v in items:
            need(k not in doc)
            doc[k]=v
        return doc
    return json.loads(raw,object_pairs_hook=pairs)
def inspect(raw, wire, case_pin, run, seat, installer, fence, source, bootstrap):
    need(all(pin(v) for v in (wire,case_pin,run,installer,fence,source,bootstrap))
         and seat in SEATS and 0<len(raw)<=ARCHIVE_CAP and len(raw)%512==0 and h(raw)==wire)
    data={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as archive:
        for member in archive:
            name=member.name
            need(member.type==tarfile.REGTYPE and not member.pax_headers and not member.issparse()
                 and 0<member.size<=FILE_CAP and name not in data
                 and re.fullmatch(r"(?:[a-zA-Z0-9_.-]+/){0,2}[a-zA-Z0-9_.-]+",name)
                 and all(p not in (".","..") for p in name.split("/")))
            entry=archive.extractfile(member).read(member.size+1)
            need(len(entry)==member.size)
            data[name]=entry
    pins={"payment_boot_source_stage.py":installer,"pending_boot_installer.py":fence,
          "seat-case.json":case_pin,"bundle/payment_guest_bootstrap.py":bootstrap,
          "bundle/sources/SHA256SUMS":source}
    need(all(name in data and h(data[name])==v for name,v in pins.items()))
    case=decode(data["seat-case.json"])
    need(case["schema"]=="community-00001-h4-inactive-seat-stage/1" and case["run"]==run
         and case["seat"]==seat and pin(case["stop_readback"])
         and "stop-receipt.json" in data and h(data["stop-receipt.json"])==case["stop_readback"])
    names=set()
    for line in data["bundle/sources/SHA256SUMS"].decode("ascii").splitlines():
        digest,short=line.split("  ",1)
        path="bundle/sources/"+short
        need(pin(digest) and re.fullmatch(r"[a-z_][a-z0-9_]*\.(?:py|mjs)",short)
             and path not in names and path in data and h(data[path])==digest)
        names.add(path)
    need(len(names)==26 and set(data)==set(pins)|names|{"stop-receipt.json"})
    return data
'''
# The remote side receives no arbitrary script path or user-selected command.
# Invocation always writes to one fresh root tmpfs directory, then only runs
# the two inactive installer modes. Its own scratch is removed on exit.
REMOTE = r'''
import hashlib,io,json,os,pathlib,re,shutil,stat,subprocess,sys,tarfile,time
''' + PARSER + r'''
wire,case_pin,run,seat,installer,fence,source,bootstrap=sys.argv[1:]
need(os.geteuid()==0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
run_mount=[x for x in pathlib.Path("/proc/self/mountinfo").read_text().splitlines()
           if x.split(" - ",1)[0].split()[4]=="/run"]
need(len(run_mount)==1 and run_mount[0].split(" - ",1)[1].split()[0]=="tmpfs")
data=inspect(sys.stdin.buffer.read(ARCHIVE_CAP+1),wire,case_pin,run,seat,installer,fence,source,bootstrap)
case=decode(data["seat-case.json"])
need(type(case["expires"]) is int and time.time()<case["expires"])
os.umask(0o077)
base=pathlib.Path("/run")/("omega-h4-source-"+run+"-"+seat)
base.mkdir(mode=0o700)
born=base.stat()
try:
    for n,b in data.items():
        dst=base/n
        dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with dst.open("xb") as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
    for mode in ("preview","stage"):
        argv=["/usr/bin/python3","-ISB",str(base/"payment_boot_source_stage.py"),mode,
              "--guard",str(base/"pending_boot_installer.py"),"--case",str(base/"seat-case.json"),
              "--case-sha",case_pin,"--bundle",str(base/"bundle"),
              "--stop-receipt",str(base/"stop-receipt.json")]
        subprocess.run(argv,stdin=subprocess.DEVNULL,check=True)
finally:
    cur=base.lstat()
    need(stat.S_ISDIR(cur.st_mode) and (cur.st_dev,cur.st_ino)==(born.st_dev,born.st_ino))
    shutil.rmtree(base)
'''
exec(compile(PARSER, "<inactive-h4-wire-parser>", "exec"))


def fixed_remote_command(raw, case_pin, run, seat, expected_wire_sha):
    """Return only the fixed inactive remote command; does not invoke it."""
    inspect(raw, expected_wire_sha, case_pin, run, seat, INSTALLER, FENCE, SOURCE, BOOTSTRAP)
    return shlex.join(["sudo","-n","--","/usr/bin/python3","-ISB","-c",REMOTE,
                       expected_wire_sha,case_pin,run,seat,INSTALLER,FENCE,SOURCE,BOOTSTRAP])


def make_archive(files, case_pin, run, seat):
    """Canonical private archive. The independent controller must pin it."""
    need(type(files) is dict and len(files)==32
         and all(type(v) is bytes and 0<len(v)<=FILE_CAP for v in files.values())
         and sum(len(v)+1024 for v in files.values())+10240<=ARCHIVE_CAP)
    output=io.BytesIO()
    with tarfile.open(fileobj=output,mode="w",format=tarfile.USTAR_FORMAT) as t:
        for name,value in sorted(files.items()):
            need(type(value) is bytes and 0<len(value)<=FILE_CAP)
            item=tarfile.TarInfo(name)
            item.size=len(value)
            item.mode=0o600
            t.addfile(item,io.BytesIO(value))
    raw=output.getvalue()
    inspect(raw,h(raw),case_pin,run,seat,INSTALLER,FENCE,SOURCE,BOOTSTRAP)
    return raw
