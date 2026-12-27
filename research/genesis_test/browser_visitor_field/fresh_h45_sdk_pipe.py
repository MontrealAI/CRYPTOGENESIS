"""Mac controller only. Keep the AWS SDK in its parent Python runtime.
Use a private inherited socketpair. No shell, network listener or SDK imports
on the native side. Requests contain only challenges for a prebound scope.
"""
import socket,threading,time
from fresh_h45_link import Stream,need,Window
from fresh_h45_relay import encode,parse
from fresh_h45_cloud import collect,digest,public_status


class Observer:
    def __init__(self,fd,stop):
        s=socket.socket(fileno=fd)
        s.set_inheritable(False)
        need(s.family==socket.AF_UNIX and s.type==socket.SOCK_STREAM)
        self.stream=Stream(s,Window(stop,lambda:True))

    def read(self,config,pin,challenge,clock):
        start=int(clock())
        need(digest(config)==pin)
        self.stream.write(encode(dict(challenge=challenge,configuration=pin)))
        reply=parse(self.stream.read())
        public_status(reply,config,pin,challenge,start,int(clock()))
        return reply

    def close(self):
        self.stream.close()


def respond(stream,aws,allowed,clock):
    request=parse(stream.read(512))
    need(set(request)=={'challenge','configuration'})
    pin=request['configuration']
    config=allowed[pin]
    need(digest(config)==pin)
    result=collect(aws,config,pin,request['challenge'],clock)
    stream.write(encode(result))


def supervise(aws,allowed,stop,launch):
    """launch(fd) starts the pinned, empty-environment native program.
    Its parent retains authority for external STOP throughout.
    """
    # The read-only parent survives the hour through the 120-second closeout.
    need(0<stop-time.time()<=3600+120 and allowed and
         all(digest(v)==k and v['expires']>=stop for k,v in allowed.items()))
    parent,child=socket.socketpair()
    with parent,child:
        proc=launch(child.fileno())
        child.close()
        stream=Stream(parent,Window(stop,lambda:True))
        errors=[]
        def serve():
            import select
            try:
                while stream.window.left()>0:
                    if not select.select([parent],[],[],min(1,stream.window.left()))[0]:
                        continue
                    if not parent.recv(1,socket.MSG_PEEK):
                        return
                    respond(stream,aws,allowed,time.time)
            except BaseException:
                errors.append(True)
                parent.close()
        worker=threading.Thread(target=serve,daemon=True)
        try:
            worker.start()
            code=proc.wait(timeout=stream.window.left())
            worker.join(timeout=min(3,stream.window.left()))
            need(code==0 and not errors and not worker.is_alive())
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
