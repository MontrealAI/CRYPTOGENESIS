"""New stdio boundary only. Inert mounts and service, no signing."""
import socket,time,threading
from types import SimpleNamespace
from unittest.mock import patch
from pending_remote import Frames
import community_seat_transport as rpc
import community_public_seat as seat
from community_h5_policy import pin

def test_transport():
    stop=int(time.time())+30
    w=SimpleNamespace(run="1"*64,stop=stop,guard=lambda:int(time.time()))
    head=SimpleNamespace(height=5,tip="2"*64,state_commitment=lambda:"3"*64,chain_id="fixture")
    reports={n:dict(seat=n,tip=head.tip,state=head.state_commitment(),height=5,
        runtime=seat.RUNTIME,authority=False,pending=[],active_round=False,mount_read_only=True,
        runtime_inventory_verified=True,approval_sha256="4"*64,binding="5"*64) for n in rpc.SEATS}
    pins={n:pin(row) for n,row in reports.items()}
    barrier=pin(dict(run=w.run,stop=w.stop,tip=head.tip,reports=pins))
    guest,control=[],[]
    class Disk:
        mode="ro"
        def __init__(self,n):
            self.device=pin(n)
        def observe(self):
            return dict(device=self.device,mode=self.mode)
        def lease(self):
            assert self.mode=="rw"
        def open_pending(self,consume_barrier,recheck_ro,open_fixed_stock):
            consume_barrier()
            recheck_ro()
            self.mode="rw"
            return open_fixed_stock()
        def close(self):
            self.mode="closed"
    class Service:
        def call(self,op,*args,remaining):
            assert op=="restore" and remaining>0
            return {"height":5}
        def close(self):
            pass
    def claim(bucket):
        def consume(b,n,d):
            assert b==barrier and d==pins[n] and n not in bucket
            bucket.append(n)
        return consume
    with patch.object(seat,"TIP",pin(head.tip)),patch.object(seat,"validate_head"),patch.object(rpc,"validate_head"),patch.object(rpc,"verify_floor"):
        peers=[]
        for n in rpc.SEATS:
            disk=Disk(n)
            channel=seat.PublicSeat(n,disk,lambda n=n:reports[n],lambda _:Service(),
                device_pin=disk.device,approval_pin="4"*64,approved_binding="5"*64,verify_window=w.guard)
            a,b=socket.socketpair()
            def frames(s):
                return Frames(s.fileno(),s.fileno(),max_frame=65536,stop=stop)
            thread=threading.Thread(target=rpc.serve,args=(frames(a),channel,w,head,{},None,{}, {},
                lambda:pins,claim(guest),None),daemon=True)
            thread.start()
            peer=rpc.RemoteSeat(w,n,disk.device,frames(b),b.close)
            peers.append((peer,thread,a,disk))
            assert peer.inspect_parent(head)==reports[n]
        for p,_,_,_ in peers:
            p.attach(parent=head,floor_tip=head.tip,read_phase=None,report=reports[p.seat],
                cohort_pin=barrier,consume_barrier=claim(control),check_renewal=w.guard,
                stock_restore=[{},dict(retained={},renewed={})])
        for p,_,_,_ in peers:
            assert p.preflight(10)["local_fence_verified"]
        for p,t,a,d in peers:
            assert p.call("restore",{},dict(retained={},renewed={}),remaining=10)=={"height":5}
            try:
                p.call("restore",{},dict(retained={},renewed={}),remaining=10)
            except ValueError:
                pass
            else:
                raise AssertionError("second restore accepted")
            p.close()
            t.join(1)
            a.close()
            assert not t.is_alive() and d.mode=="closed"
        assert sorted(control)==sorted(guest)==sorted(rpc.SEATS)

if __name__=="__main__":
    test_transport()
