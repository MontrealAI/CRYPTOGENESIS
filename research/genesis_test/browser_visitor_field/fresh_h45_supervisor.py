"""Single-use socket activation for the private owner-first guest.
Installed code and run directory must be root-owned and immutable to the edge.
The control socket is provided by the pinned operator conduit.
"""
import os,re,sys,subprocess,time,threading,stat
from pathlib import Path
from hashlib import sha256

ROOT=Path('/run/omega-00001-visitor')


def require(ok):
    if not ok:
        raise ValueError('closed guest')


def trusted(path,directory=False):
    st=path.lstat()
    require(path.resolve(strict=True)==path and st.st_uid==0 and not st.st_mode&0o022
            and (stat.S_ISDIR(st.st_mode) if directory else
                 stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<st.st_size<=2**22))


CHILD="""import os,sys
fd=int(sys.argv[1])
if fd!=3:
    os.dup2(fd,3)
    os.close(fd)
os.set_inheritable(3,True)
os.execve('/usr/bin/python3',['/usr/bin/python3','-ISB',*sys.argv[2:]],
          {'LISTEN_PID':str(os.getpid()),'LISTEN_FDS':'1','PATH':'/usr/bin:/bin'})
"""


class Edge:
    def __init__(self,root,private,pin,window):
        self.root,self.private,self.pin,self.window=root,private,pin,window
        self.lock=threading.Lock()
        self.child=None
        self.closed=False

    def close(self):
        with self.lock:
            self.closed=True
            if self.child is not None and self.child.poll() is None:
                self.child.kill()
                self.child.wait(timeout=2)

    def start(self,listener,build):
        from fresh_h45_cutover import measured
        r=self.root
        from fresh_h45_runtime import wallet_config
        with self.lock:
            require(not self.closed and self.child is None)
        with wallet_config(r,r.name) as config:
            self.launch(listener,build,r,config,measured)

    def launch(self,listener,build,r,config,measured):
        with self.lock:
            require(not self.closed and self.child is None and listener.getsockname()==(self.private,443))
            for path in (r/'gateway.py',r/'runtime.json'):
                trusted(path)
            require(sha256((r/'gateway.py').read_bytes()).hexdigest()==self.pin
                    and measured(r/'public'/'build.json')==build)
            import json
            cfg=json.loads(config.read_bytes())
            require(cfg['build']==str(r/'public') and cfg['buildSha256']==build
                    and cfg['mailbox']==str(r/'mailbox') and cfg['proofs']==str(r/'proofs')
                    and time.time()<cfg['expires']<=self.window.stop)
            self.window.left()
            fd=listener.fileno()
            self.child=subprocess.Popen(['/usr/bin/python3','-ISB','-c',CHILD,str(fd),
                    str(r/'gateway.py'),'serve','--authorized-private-test','--config',str(config),
                    '--bind',self.private,'--port','443','--cert',str(r/'tls/fullchain.pem'),
                    '--key',str(r/'tls/key.pem')],pass_fds=(fd,),env={},stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
        require(self.child.wait(timeout=self.window.left())==0)


def main(run,pin):
    require(os.geteuid()!=0 and all(re.fullmatch('[a-f0-9]{64}',x) for x in (run,pin)))
    root=ROOT/run
    for path in (ROOT,root,root/'tls'):
        trusted(path,True)
    sys.path.insert(0,str(root))
    from fresh_h45_link import Window
    from fresh_h45_relay import local_stream,parse
    from fresh_h45_cutover import gateway
    conf=root/'relay.json'
    trusted(conf)
    raw=conf.read_bytes()
    require(sha256(raw).hexdigest()==pin)
    d=parse(raw)
    require(set(d)==set('run private mac client server channel prior stop expires edge'.split())
            and d['run']==run and time.time()<d['expires']<=d['stop']-8
            and d['stop']<=time.time()+3600)
    window=Window(d['stop'],lambda:time.time()<d['expires'])
    edge=Edge(root,d['private'],d['edge'],window)
    control=local_stream(root/'control.sock',window)
    try:
        gateway(control,d['private'],d['mac'],root/'tls/fullchain.pem',root/'tls/key.pem',
                run,d['client'],d['server'],d['channel'],d['prior'],root/'public/build.json',
                edge.start,edge.close)
    finally:
        edge.close()
        control.close()


if __name__=='__main__':
    main(*sys.argv[1:])
