"""Fixed-order duplex bridge for an already authenticated SSH stdio stream.
No provider actions, credential handling, new TCP listener or command parser.
"""
import os,pwd,select,socket,struct
from fresh_h45_link import Stream,MAX,need


class Pipe:
    def __init__(self,reader,writer,window):
        self.reader,self.writer,self.window=reader,writer,window
        for f in (reader,writer):
            os.set_blocking(f.fileno(),False)

    def take(self,size):
        fd=self.reader.fileno()
        buf=bytearray()
        while len(buf)<size:
            need(select.select([fd],[],[],self.window.left())[0])
            try:
                chunk=os.read(fd,min(65536,size-len(buf)))
            except BlockingIOError:
                continue
            need(chunk)
            buf.extend(chunk)
        self.window.left()
        return bytes(buf)

    def read(self,cap=MAX):
        n=int.from_bytes(self.take(4),'big')
        need(0<n<=cap<=MAX)
        return self.take(n)

    def write(self,raw):
        need(type(raw) is bytes and 0<len(raw)<=MAX)
        pending=memoryview(len(raw).to_bytes(4,'big')+raw)
        fd=self.writer.fileno()
        while pending:
            need(select.select([],[fd],[],self.window.left())[1])
            try:
                n=os.write(fd,pending[:65536])
            except BlockingIOError:
                continue
            need(n>0)
            pending=pending[n:]
        self.window.left()

    def close(self):
        self.reader.close()
        self.writer.close()


def forward(ssh,service):
    need(ssh.window.stop==service.window.stop)
    import fresh_h45_frames as frames
    frames.send(service,frames.read(ssh))
    ssh.write(service.read(512))
    # Renewal, compare/open, H3 readback, sponsor, registration,
    # H4 readback, payment and H5 readback.
    for cap in (MAX,1024,160000,MAX,MAX,160000,MAX,160000):
        service.write(ssh.read(cap))
        ssh.write(service.read(64 if cap==160000 else cap))
        if cap==1024:
            service.write(ssh.read(1024))


def connect_once(root,ssh):
    from fresh_h45_supervisor import trusted,ROOT
    import re
    need(os.geteuid()==0 and root.parent==ROOT and re.fullmatch('[a-f0-9]{64}',root.name))
    trusted(ROOT,True)
    trusted(root,True)
    edge=pwd.getpwnam('sovereign-edge')
    need(edge.pw_uid>0 and edge.pw_gid>0)
    path=root/'control.sock'
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as listener:
        listener.bind(str(path))
        try:
            os.chown(path,0,edge.pw_gid)
            os.chmod(path,0o660)
            listener.listen(1)
            import subprocess
            unit='omega-h45-'+root.name
            def ctl(*args):
                subprocess.run(['/usr/bin/systemctl',*args],check=True,timeout=min(12,ssh.window.left()),
                               stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            ctl('is-active','--quiet',unit+'-close.timer')
            ctl('start',unit+'.socket')
            ctl('is-active','--quiet',unit+'.socket')
            ctl('is-active','--quiet',unit+'-close.timer')
            ssh.write(('listening:'+root.name).encode())
            listener.settimeout(ssh.window.left())
            conn,_=listener.accept()
            with conn:
                pid,uid,gid=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                need(pid>0 and uid==edge.pw_uid and gid==edge.pw_gid)
                forward(ssh,Stream(conn,ssh.window))
        finally:
            path.unlink()
