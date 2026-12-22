"""Checked H3 guest bootstrap scope and fixed stock stdio adapter; no mount."""
from pathlib import Path
from payment_guest_assembly import FixedStock, startup_context, digest, RUNTIME

def refuses(fn):
    try:fn()
    except (ValueError,RuntimeError):return
    raise AssertionError("guest bootstrap accepted a wrong scope")

def main():
    names=("seat-a","seat-b","seat-c","seat-d")
    volume="vol-original-a"
    device=digest({"volume":volume})
    scope=dict(run="1"*64,stop=110,devices=dict(zip(names,(device,"2"*64,"3"*64,"4"*64))),
               h3_tip="test-h3",decision="a"*64)
    cfg=dict(seat="seat-a",scope=scope,scope_pin=digest(scope),volume=volume,root_volume="vol-root",
       node="/dev/nvme1n1",mount="/run/test/mount",kit="/opt/test",control="/run/test/control",
       lock_root="/run/test/lock",claim_root="/run/test/claim",readback_plan_pin="4"*64,
       approval_pin="5"*64,binding="6"*64,retained_pin="7"*64,frame_bytes=1048576,not_before=99)
    receipt=dict(decision=scope["decision"],scope=cfg["scope_pin"],seat=cfg["seat"],device=device,
                 stop=110,independent_stop_verified=True)
    pin=digest(cfg)
    assert startup_context(cfg,pin,receipt,100)==scope
    for bad in (receipt|{"independent_stop_verified":False},receipt|{"device":"8"*64},receipt|{"stop":109}):
        refuses(lambda:startup_context(cfg,pin,bad,100))
    refuses(lambda:startup_context(cfg,pin,receipt,110))
    refuses(lambda:startup_context(cfg,"9"*64,receipt,100))
    class P:
        def __init__(self,argv,cwd):
            assert argv==["/opt/test/python/bin/python3.12","-ISB","/opt/test/candidate/service.py",
                          RUNTIME,"seat-a","6"*64,"5"*64]
            assert cwd==Path("/run/test/mount/community-00001-live")
            self.p=self
            self.code=None
        def write(self,wire,stop):assert wire==b'["measure"]\n'
        def response(self,stop,limit):return b'{"height":3}\n'
        def close(self):self.code=0
        def poll(self):return self.code
    stock=FixedStock(Path("/opt/test"),Path("/run/test/mount/community-00001-live"),
                     "seat-a",RUNTIME,"6"*64,"5"*64,1048576,pipe_factory=P)
    assert stock.call("measure",remaining=1)=={"height":3}
    stock.close()
    print("PASS: fixed stock argv, original approval pin and clean close; changed device, STOP, expiry or manifest refused")

if __name__=="__main__":
    main()
