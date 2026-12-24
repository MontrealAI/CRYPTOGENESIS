"""Three bounded logical streams on the authenticated gateway transport."""
import os,socket,select,threading,time
from fresh_h45_link import Stream,Window,need

def channels(reader,writer,stop,enabled):
    sockets=[socket.socketpair() for _ in range(3)]
    failed=threading.Event()
    clock=Window(stop,lambda:not failed.is_set() and enabled() is True)
    local=[a for a,b in sockets]
    remote=[b for a,b in sockets]
    r,w=reader.fileno(),writer.fileno()
    os.set_blocking(r,False)
    os.set_blocking(w,False)
    def worker(fn):
        try:fn()
        except (OSError,ValueError,TimeoutError):pass
        finally:
            failed.set()
            for sock in remote:
                try:sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                sock.close()
    def take(n):
        out=bytearray()
        while len(out)<n:
            need(select.select([r],[],[],clock.left())[0])
            raw=os.read(r,n-len(out))
            need(raw)
            out.extend(raw)
        return bytes(out)
    def receive():
        while True:
            h=take(3)
            ix,n=h[0],int.from_bytes(h[1:],"big")
            need(ix<3 and 0<n<=32768)
            data=take(n)
            remote[ix].settimeout(clock.left())
            remote[ix].sendall(data)
    def send():
        while True:
            ready=select.select(remote,[],[],clock.left())[0]
            need(ready)
            for s in ready:
                data=s.recv(32768)
                need(data)
                pending=memoryview(bytes([remote.index(s)])+len(data).to_bytes(2,"big")+data)
                while pending:
                    need(select.select([],[w],[],clock.left())[1])
                    n=os.write(w,pending)
                    need(n>0)
                    pending=pending[n:]
    for fn in (send,receive):
        threading.Thread(target=worker,args=(fn,),daemon=True).start()
    return tuple(Stream(s,clock) for s in local)
