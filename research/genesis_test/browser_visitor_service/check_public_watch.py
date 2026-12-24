"""Ephemeral operational keys and simulated controls. No chain authority."""
import time
from cryptogenesis.crypto import OpenSSLCrypto
from community_watch import ControllerWatch,OwnerWatch,pin

def check_watch():
    backend=OpenSSLCrypto()
    stop=int(time.time())+3600
    sample=dict(run="a"*64,plan="b"*64,stop=dict(armed=True,targets=list(range(5)),at=stop),
                cleanup=dict(armed=True,at=stop))
    watch=ControllerWatch(backend,lambda:dict(sample,observed_at=int(time.time())))
    class Loop:
        def write(self,b):
            if len(b)==64:
                self.b=b
                watch.answer(self)
            else:
                self.b=b
        def read(self,n):
            assert len(self.b)<=n
            return self.b
    pipe=Loop()
    owner=OwnerWatch(backend,watch.descriptor,pin(watch.descriptor),pipe)
    assert not owner(sample["run"],stop)
    owner.update()
    assert owner(sample["run"],stop)
    old=pipe.b
    pipe.write=lambda _:None
    try:owner.update()
    except ValueError:pass
    else:raise AssertionError("stale challenge accepted")
    assert not owner(sample["run"],stop)
    sample["cleanup"]["armed"]=False
    try:watch.answer(LoopWithNonce())
    except ValueError:pass
    else:raise AssertionError("cleanup loss accepted")
    print("PASS operational proof | replay and cleanup loss rejected | no chain keys")

class LoopWithNonce:
    def read(self,n):return b"a"*n

if __name__=="__main__":check_watch()
