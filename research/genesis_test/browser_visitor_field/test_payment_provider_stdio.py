"""Real length-framed stdio transport; disposable provider/mount/stock fixtures."""
import os
import threading
import time

from cryptogenesis.submission import transaction_id
from pending_remote import Frames
from guarded_h2_round import SEATS, RUNTIME, GuardedChannelHalt
from payment_seat_mount import PaymentMount
from payment_provider_stdio import Guest, RemoteCohort, digest

wallet="wallet-"+"8"*40
pay={"body":{"kind":"transfer","actor":wallet,"chain_id":"test","nonce":0,
             "payload":{"to":"alice","amount":7,"fee":9}}}
packet=({},{"retained":{},"renewed":{}})

def refuses(fn):
    try: fn()
    except (ValueError,GuardedChannelHalt):return
    raise AssertionError("invalid event was accepted")

class Mount:
    mode="ro"
    def __init__(self,device,events,seat):
        self.device,self.events,self.seat=device,events,seat
    def observe(self):return dict(device=self.device,mode=self.mode)
    def open_pending(self,*,consume_barrier,recheck_ro,open_fixed_stock):
        consume_barrier();recheck_ro()
        self.mode="rw"
        self.events.append(("mount-rw",self.seat))
        return open_fixed_stock()
    def close(self):
        self.mode="closed"

class Pipe:
    def __init__(self,events,seat):self.events,self.seat=events,seat
    def call(self,op,*args,remaining):
        self.events.append((op,self.seat))
        return {"ok":True}
    def close(self):
        self.events.append(("closed",self.seat))

def case(staged=True):
    scope=dict(run="a"*64,stop=int(time.time())+60,h3_tip="exact-h3",
               devices={n:str(i)*64 for i,n in enumerate(SEATS,1)},decision="b"*64)
    sp=digest(scope)
    independently_staged=[]
    claimed=[]
    reports=[]
    events=[]
    streams={}
    threads=[]
    errors=[]
    def window():
        if time.time()>=scope["stop"]:raise ValueError("trial ended")
    def get_pin():return independently_staged[-1] if independently_staged else None
    def claim(run,seat,cohort,row):
        assert run==scope["run"] and cohort==get_pin() and seat not in claimed
        claimed.append(seat)
    def record(doc):
        assert set(doc["seats"])==set(SEATS)
        expected=digest(doc)
        if staged:independently_staged.append(expected)
        return expected
    def worker(g,channel,r,w):
        try:g.serve(channel)
        except Exception as exc:errors.append(exc)
        finally:os.close(r);os.close(w)
    for n in SEATS:
        device=scope["devices"][n]
        def row(n=n):
            reports.append(n)
            return dict(seat=n,runtime=RUNTIME,height=3,tip=scope["h3_tip"],authority=False,
                        pending=[],active_round=False,mount_read_only=True,runtime_inventory_verified=True,
                        approval_sha256="c"*64,binding="d"*64)
        def opened(pin,n=n):
            assert pin=="c"*64 and n in claimed
            return Pipe(events,n)
        b=PaymentMount(n,Mount(device,events,n),row,opened,device_pin=device,approval_pin="c"*64,
                       approved_binding="d"*64,verify_window=window)
        g=Guest(n,b,scope,sp,independent_pin=get_pin,consume_claim=claim,verify_window=window,attach_inputs=dict(
            check_renewal=window,stock_restore=packet,funded_wallet=wallet,chain="test",
            payment_id_lookup=lambda:transaction_id(pay)))
        sr,cw=os.pipe();cr,sw=os.pipe()
        client,server=Frames(cr,cw,max_frame=131072,stop=scope["stop"]),Frames(sr,sw,max_frame=131072,stop=scope["stop"])
        def disconnect(cr=cr,cw=cw):
            os.close(cr);os.close(cw)
        streams[n]=(client,disconnect)
        th=threading.Thread(target=worker,args=(g,server,sr,sw),daemon=True);th.start();threads.append(th)
    c=RemoteCohort(streams,scope,sp,record,window)
    if staged:
        for n in SEATS:assert c.channels[n].preflight(30)["local_fence_verified"]
        assert events==[] and reports==list(SEATS)
        for n in SEATS:assert c.channels[n].call("restore",*packet,remaining=30)=={"ok":True}
        assert claimed==list(SEATS) and [n for op,n in events if op=="mount-rw"]==list(SEATS)
        for n in SEATS:
            assert c.channels[n].call("admit",pay,remaining=30)=={"ok":True}
        c.close()
        assert not errors and [n for op,n in events if op=="admit"]==list(SEATS)
        assert [n for op,n in events if op=="closed"]==list(SEATS)
    else:
        refuses(lambda:c.attach_all())
        for n in SEATS:c.channels[n].preflight(30)
        refuses(lambda:c.channels["seat-a"].call("restore",*packet,remaining=30))
        assert not claimed and not events
        refuses(lambda:c.channels["seat-a"].rpc("report"))  # no retry after HOLD
        c.close()
        assert len(errors)==1
    for th in threads:
        th.join(timeout=5)
        assert not th.is_alive()

if __name__=="__main__":
    case()
    case(staged=False)
    print("PASS: real framed pipes; four RO reports before any mount, one payment per seat, all closed; missing independent authorization refused")
