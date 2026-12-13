"""TEST sensitivity only. Give cold verification two cores of scheduling room
on a four-core fixture until the h500 status is visible. Never touch an
incumbent or a validator. Only children created by this specific probe move.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import early_seal as early

load=early.fast_load
need=early.fm.need
gap=early.gap


@contextmanager
def share():
    full=sorted(os.sched_getaffinity(0))
    need(len(full)==4,"four-core sensitivity only")
    background=full[-2:]
    spawn=load.Popen
    read=load.ticks
    owned=set()
    snapshots={}
    restored=set()

    def start(*args,**kwargs):
        process=spawn(*args,**kwargs)
        owned.add(process)
        return process

    def sample(process):
        need(process in owned and process.poll() is None and len(owned)==3,"unknown reader")
        if process not in snapshots:
            need(sorted(os.sched_getaffinity(process.pid))==full,"reader already restricted")
            os.sched_setaffinity(process.pid,background)
            snapshots[process]=sorted(os.sched_getaffinity(process.pid))
            need(snapshots[process]==background,"wrong temporary CPU set")
            return read(process)
        value=read(process)
        need(sorted(os.sched_getaffinity(process.pid))==background,"reader placement changed")
        os.sched_setaffinity(process.pid,full)
        need(sorted(os.sched_getaffinity(process.pid))==full,"restore failed")
        restored.add(process)
        return value

    with patch.object(load,"Popen",start),patch.object(load,"ticks",sample):
        yield dict(allowed=full,temporary_reader_affinity=background,source=gap.digest(Path(__file__)))
    need(restored==owned and len(owned)==3 and sorted(os.sched_getaffinity(0))==full,
         "incomplete placement evidence")


if __name__=="__main__":
    need(sys.flags.isolated and __debug__ and len(sys.argv)==2,"isolated TEST only")
    with share() as placement:
        out=early.run(Path(sys.argv[1]).resolve(),"competing")
    out["placement"]=dict(**placement,restored=3)
    print(json.dumps(out,indent=2,sort_keys=True))
