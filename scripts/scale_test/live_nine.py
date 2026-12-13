"""One fresh local nine-process TEST integration. No hosted registration."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic_ns,sleep
from unittest.mock import patch
import shutil

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from qualification import committee_rotation_campaign as campaign
from exact_ladder import require
import return_worker
import rotation_readback

SOURCE="37aacc80373b0c25c6bc535ddb18cdfa29a60dcf"
TREE="72d335c4881c4d0fd45ead3b1b33136519346fef"


def usage():
    lines=[s.split() for s in Path("/proc/stat").read_text().splitlines() if s.startswith("cpu")][1:]
    return [(sum(map(int,line[1:9])),int(line[4])) for line in lines]


def write(path,row):
    with path.open("x") as f:
        json.dump(row,f,sort_keys=True,indent=2)
        f.write("\n")


def run(root,public):
    require(sys.flags.isolated and __debug__ and sys.version_info[:2]==(3,12),"isolated TEST only")
    require(campaign.source_identity()==(SOURCE,TREE),"wrong application")
    rotation_readback.install(public)
    root.mkdir(mode=0o700)
    require(root.parent==Path("/dev/shm"),"use local memory-backed scratch")
    mem=next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines()
             if s.startswith("MemAvailable:"))
    disk=shutil.disk_usage(root).free
    require(min(mem,disk)>2**31,"insufficient scratch or RAM for isolated nine")
    allowed=os.sched_getaffinity(0)
    # This is a small, standalone diagnostic. Use only a currently idle
    # subset and defer to incumbents. Never modify a host or service limit.
    nice=os.nice(8)
    for _ in range(60):
        first=usage()
        sleep(4)
        last=usage()
        idle={i:round((last[i][1]-first[i][1])/max(1,last[i][0]-first[i][0]),4) for i in allowed}
        chosen=sorted(allowed,key=lambda i:(-idle[i],i))[:4]
        while chosen and sum(idle[i] for i in chosen)<.75*len(chosen):
            chosen.pop()
        print(json.dumps(dict(idle=idle,chosen=chosen)),flush=True)
        if chosen:
            break
    require(chosen,"wait for idle cores")
    mem=next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines()
             if s.startswith("MemAvailable:"))
    disk=shutil.disk_usage(root).free
    require(min(mem,disk)>2**31,"insufficient scratch or RAM for isolated nine")
    os.sched_setaffinity(0,chosen)
    provider=Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    settings=dict(operators=9,paged_contacts=9,incremental_payees=True,bounded_follower_sync=True,
                  share_runtime_code=True,shared_public_proofs=True,duty_epochs=8,
                  public_proof_reservation=min(mem,disk)//3,founding_size=4,committee_size=5,
                  duty_committee_size=5,disjoint=True,coverage_first=True,parked_fault=True)
    write(root/"plan.json",dict(application=SOURCE,tree=TREE,settings=settings,
          runner=sha256(Path(__file__).read_bytes()).hexdigest(),provider=sha256(provider.read_bytes()).hexdigest(),
          free=disk,available=mem,cpu_idle=idle,cpus=chosen,nice=nice,hosted_credit=False,dispatch=False))
    start=monotonic_ns()
    try:
        with patch.object(campaign,"OperatorPool",return_worker.pool_type(campaign)):
            campaign.run(root/"native",provider,**settings)
    finally:
        selfcpu=resource.getrusage(resource.RUSAGE_SELF)
        peers=resource.getrusage(resource.RUSAGE_CHILDREN)
        write(root/"cost.json",dict(elapsed_ns=monotonic_ns()-start,child_cpu=peers.ru_utime+peers.ru_stime,
              driver_cpu=selfcpu.ru_utime+selfcpu.ru_stime,peak_single_child_kib=peers.ru_maxrss,
              final_free=shutil.disk_usage(root).free,hosted_credit=False))


if __name__=="__main__":
    run(*(Path(s).resolve() for s in sys.argv[1:]))
