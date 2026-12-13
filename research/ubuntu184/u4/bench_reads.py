"""Installed status file microbenchmark. No validators, custody, network or scale credit."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from time import monotonic_ns,process_time_ns
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contract as c
from polling import Observer
from qualification.committee_rotation_campaign import Peers


def run():
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        roles=[f'validator-{i:04}' for i in range(64)]
        pids=list(range(1000,1064))
        chain=NS(height=125,tip='fixture',_state={'validators':dict.fromkeys(roles[:5])})
        peer=NS(state=path,peers={r:NS(pid=p) for r,p in zip(roles,pids)})
        for r,p in zip(roles,pids):
            (path/r).mkdir()
            c.write(path/r/'status.json',dict(pid=p,height=125,tip='fixture',active=r in roles[:5]))
        def wait(fn,why):
            c.check(fn(),why)
        peer.wait=wait
        out=[]
        for width in (1,8,8,1):
            a=Observer(lambda role:Peers.status(peer,role),roles,pids,width,None)
            try:
                a.snapshot(chain)
                start,cpu=monotonic_ns(),process_time_ns()
                observations=[]
                for k in range(58):
                    with a.event(125,'work',0) as stats:
                        a.wait(peer,125,'poll')
                        observations.append(a.snapshot(chain))
                        c.check(stats['reads']==128,'missed read')
                out.append(dict(width=width,wall_ns=monotonic_ns()-start,cpu_ns=process_time_ns()-cpu,
                                snapshot=c.pin(observations),reads=128*58))
            finally:
                a.close()
        c.check(len({x['snapshot'] for x in out})==1,'different snapshots')
        return dict(scope='synthetic local read-only files, no validator credit',events=58,roles=64,
                    cpus=sorted(os.sched_getaffinity(0)),rows=out)


if __name__=='__main__':
    print(c.encode(run()).decode())
