"""Private 443 handoff. The controller must supply its authenticated local
stream from a pinned SSH channel and an independently verified browser pin.
No additional network listener. Never gives the edge the owner TLS socket.
"""
import json
import stat
import socket
import threading
from fresh_h45_link import need,fingerprint,Stream

ORDER=("renew","sponsor","registration","payment")


def encode(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def parse(raw):
    value=json.loads(raw)
    need(type(value) is dict and encode(value)==raw)
    return value


def local_stream(path,window):
    """Only a root-owned AF_UNIX endpoint in a non-writable operator directory."""
    import struct
    parent=path.parent.lstat()
    st=path.lstat()
    need(path.resolve(strict=True)==path and parent.st_uid==0 and not parent.st_mode&0o022
         and stat.S_ISSOCK(st.st_mode) and st.st_uid==0 and not st.st_mode&0o007)
    s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    try:
        s.settimeout(window.left())
        s.connect(str(path))
        pid,uid,_=struct.unpack("3i",s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        need(pid>0 and uid==0)
        return Stream(s,window)
    except BaseException:
        s.close()
        raise


def relay_pair(control,peer,index,run,decision,stop):
    request=control.read()
    data=parse(request)
    ctx=data["context"]
    need(set(data)=={"context","ref","payload"} and set(ctx)==
         {"schema","run","decision","stop","index","op","challenge"}
         and ctx["schema"]=="community-00001-owner-h45/1" and ctx["decision"]==decision
         and ctx["run"]==run and ctx["stop"]==stop and type(ctx["index"]) is int
         and ctx["index"]==index and ctx["op"]==ORDER[index])
    peer.write(request)
    response=peer.read()
    reply=parse(response)
    need(set(reply)=={"context","request","result"} and encode(reply["context"])==encode(ctx)
         and reply["request"]==fingerprint(request))
    control.write(response)


def serve(control,peer,run,decision,stop,cutover,edge_start,edge_close,readback=None):
    """Run the H3 renewal with the wallet closed. Never rebind the socket.
    cutover checks a separate approval and measured bytes, then returns the
    final decision digest and browser manifest hash. The edge callable must
    receive only the listening FD and the checked manifest.
    """
    done=threading.Event()
    failure=[]
    def relay():
        try:
            if readback:readback(control,peer,run,build,3)
            for i in range(1,4):
                relay_pair(control,peer,i,run,final,stop)
                if readback and i>=2:readback(control,peer,run,build,i+2)
        except BaseException as e:
            failure.append(type(e).__name__)
            edge_close()
        finally:
            done.set()
    try:
        relay_pair(control,peer,0,run,decision,stop)
        control.window.left()
        final,build=cutover()
        need(decision!=final and all(type(x) is str and len(x)==64
             and set(x)<=set("0123456789abcdef") for x in (final,build)))
        control.window.left()
        worker=threading.Thread(target=relay,daemon=True)
        worker.start()
        edge_start(build)
        worker.join(timeout=min(1,control.window.left()))
        need(done.is_set() and not failure)
    finally:
        try:
            edge_close()
        finally:
            peer.close()
            control.close()
