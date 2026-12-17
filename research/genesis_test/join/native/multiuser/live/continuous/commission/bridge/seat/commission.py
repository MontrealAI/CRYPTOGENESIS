"""One-time baseline enrollment in a new disposable directory only."""
import json, os, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'single_host'))
from trial import prepare,load
from private_service import enroll
from edge import require

def guard():
    require(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.geteuid()!=0 and
            not any(Path(p).exists() for p in ('/var/lib/join-test','/var/lib/join-room','/opt/join-test')),
            'Separate unprivileged Debian TEST lab only')
    os.umask(0o077)

if __name__=='__main__':
    guard()
    kit,run=map(Path,sys.argv[1:])
    require(kit.resolve()==kit and run.resolve()==run and not run.exists(),'Fresh lab only')
    prepare(run,kit)
    (run/'fresh-baseline').touch(exist_ok=False)
