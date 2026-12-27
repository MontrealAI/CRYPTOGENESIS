"""Check the public relay sequence over actual framed sockets, without AWS or signing."""
from pathlib import Path
from threading import Thread
import socket,time,sys
from tempfile import TemporaryDirectory
from fresh_h45_link import Stream,Window
from community_gateway_bridge import forward_settlement,forward_watch
from community_bootstrap import send_floor,receive_floor
from community_owner_pipe import encode
from community_connect import connect


def check_bridge(path):
    run="a"*64
    stop=int(time.time())+120
    clock=Window(stop,lambda:True)
    clock.run=run
    clock.guard=clock.left
    def pair():return [Stream(s,clock) for s in socket.socketpair()]
    a,b=pair()
    c,d=pair()
    e,f=pair()
    g,h=pair()
    def controller():
        send_floor(a,clock,path)
        a.write(b"four reports")
        for n in range(20):
            a.write(encode(dict(sequence=n)))
            assert a.read()==encode(dict(receipt=n))
        a.write(b"done")
    def relay(fn,*args):
        try:fn(*args)
        except (OSError,ValueError):pass
    workers=[Thread(target=relay,args=(forward_watch,f,g),daemon=True),
             Thread(target=relay,args=(forward_settlement,c,b,run,stop),daemon=True),
             Thread(target=controller,daemon=True)]
    for t in workers:t.start()
    try:
        h.write(b"descriptor")
        assert e.read()==b"descriptor"
        with TemporaryDirectory() as tmp:
            _,rows=receive_floor(d,clock,tmp)
        assert len(rows)==5 and d.read()==b"four reports"
        for n in range(20):
            assert d.read()==encode(dict(sequence=n))
            e.write(b"b"*64)
            assert h.read()==b"b"*64
            h.write(b"proof")
            assert e.read()==b"proof"
            d.write(encode(dict(receipt=n)))
        assert d.read()==b"done"
        print("PASS | pinned H5 relay | 20 interleaved exchanges | no signing")
    finally:
        for s in (a,d,e,h):s.close()
        for t in workers:t.join(2)
        for s in (b,c,f,g):s.close()
        assert not any(t.is_alive() for t in workers)

if __name__=="__main__":check_bridge(Path(sys.argv[1]))
