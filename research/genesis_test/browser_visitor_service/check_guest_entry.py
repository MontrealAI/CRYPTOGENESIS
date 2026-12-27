"""Offline operator deposits, no mount, credentials or signing."""
from community_guest_entry import Operator,SEATS,deposit,pin,read,Path,time
from tempfile import TemporaryDirectory

class Clock:
    run="a"*64
    stop=int(time.time())+300
    def guard(self):
        assert time.time()<self.stop

def refuse(fn):
    try: fn()
    except (FileExistsError,ValueError):return
    raise AssertionError("accepted invalid control")

def exercise():
    with TemporaryDirectory() as t:
        cfg={}
        for s in SEATS:
            path=Path(t).resolve()/s/Clock.run
            (path/"authorizations").mkdir(mode=0o700,parents=True)
            path.chmod(0o700)
            cfg[s]=dict(control=str(path),seat=s,run=Clock.run,stop=Clock.stop)
        def put(s,b,h):
            return deposit(cfg[s],pin(cfg[s]),b,h)
        calls=[]
        def store(s,b,h):
            calls.append((s,b,h))
            return put(s,b,h)
        op=Operator(Clock(),store)
        reports={s:pin(s) for s in SEATS}
        assert op.barrier(Clock.run,pin(reports),reports)
        assert all(read(c,5)["data"]==reports for c in cfg.values())
        refuse(lambda: put(*calls[0]))
        refuse(lambda: put(SEATS[1],*calls[0][1:]))
        refuse(lambda: op.phase(7,"x","b"*64))
        refuse(lambda: op.phase(6,"wrong-tip","b"*64))
        assert op.next is None and len(calls)==4
        print("PASS | 4 deposits | replay, seat mismatch, height gap and wrong parent rejected")
if __name__=="__main__":exercise()
