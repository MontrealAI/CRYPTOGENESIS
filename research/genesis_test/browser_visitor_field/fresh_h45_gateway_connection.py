"""Controller end of the two fixed gateway channels. No shell input from peers.
The caller owns gateway installation, independent pins, and outer STOP.
"""
import os,stat,subprocess,shlex,re,time,base64
from pathlib import Path
from fresh_h45_conduit import Pipe
from fresh_h45_link import Window,need,fingerprint
from fresh_h45_relay import parse,encode
from fresh_h45_publication import pin
from fresh_h45_guest_entry import BASE
from fresh_h45_private_units import render


def command(mode,run,entry,modules,relay,initial):
    need(mode in ('control','publication') and all(pin(x) for x in (run,entry,modules,relay,initial)))
    path=BASE/run/'fresh_h45_guest_entry.py'
    check="""import os,sys,stat,hashlib,pathlib
p=pathlib.Path(sys.argv[1])
for d in (p.parent.parent,p.parent,p):
 s=d.lstat()
 if d.resolve(strict=True)!=d or s.st_uid!=0 or s.st_mode&0o022:raise SystemExit(1)
if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or not 0<s.st_size<=65536:raise SystemExit(1)
b=p.read_bytes()
if hashlib.sha256(b).hexdigest()!=sys.argv[2]:raise SystemExit(1)
sys.argv=[str(p),*sys.argv[3:]]
exec(compile(b,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})"""
    return shlex.join(['sudo','-n','--','/usr/bin/python3','-ISB','-c',check,
                       str(path),entry,mode,run,modules,relay,initial])


def transport(cfg,plan,cmd,remaining):
    need(0<remaining<=3600 and re.fullmatch('i-[0-9a-f]{17}',cfg['instance'])
         and re.fullmatch('eice-[0-9a-f]{17}',cfg['endpoint'])
         and fingerprint(encode(dict(host=cfg['instance'])))==plan['gateway']['host'])
    known=Path(cfg['known_hosts'])
    for path in (known,Path(cfg['identity'])):
        s=path.lstat()
        need(path.is_absolute() and path.resolve(strict=True)==path and stat.S_ISREG(s.st_mode)
             and s.st_uid==os.geteuid() and s.st_nlink==1 and not s.st_mode&0o022)
    need(not s.st_mode&0o077)
    raw=known.read_bytes()
    need(fingerprint(raw)==cfg['known_hosts_sha'])
    alias,kind,encoded=raw.decode('ascii').split()
    need(re.fullmatch(r'[A-Za-z0-9.\[\]:_-]+',alias) and kind=='ssh-ed25519')
    key=base64.b64decode(encoded,validate=True)
    need(len(key)==51 and key.startswith(b'\0\0\0\x0bssh-ed25519\0\0\0\x20')
         and fingerprint(key)==plan['gateway']['fingerprint'])
    need(cfg['aws'] in ('/usr/local/bin/aws','/usr/bin/aws'))
    proxy=shlex.join([cfg['aws'],'--no-cli-pager','--region','us-east-2',
        'ec2-instance-connect','open-tunnel','--instance-id',cfg['instance'],
        '--instance-connect-endpoint-id',cfg['endpoint'],'--remote-port','22',
        '--max-tunnel-duration',str(remaining)])
    options=['BatchMode=yes','StrictHostKeyChecking=yes','HostKeyAlgorithms=ssh-ed25519',
             'GlobalKnownHostsFile=/dev/null','UpdateHostKeys=no','IdentitiesOnly=yes',
             'IdentityAgent=none','ClearAllForwardings=yes','ControlMaster=no','ControlPath=none',
             'HostKeyAlias='+alias,'UserKnownHostsFile='+str(known),'ProxyCommand='+proxy]
    return ['/usr/bin/ssh','-F','/dev/null','-T',*[v for o in options for v in ('-o',o)],
            '-i',cfg['identity'],'ubuntu@dummy',cmd]


class Gateway:
    def __init__(self,cfg,cfg_pin,unit_args,entry,modules,install,confirm,announce):
        need(fingerprint(encode(cfg))==cfg_pin)
        self.cfg,self.pin,self.args=cfg,cfg_pin,unit_args
        self.entry,self.modules=entry,modules
        self.install,self.confirm,self.announce=install,confirm,announce
        self.procs=[]
        self.used=False

    def close(self):
        while self.procs:
            p=self.procs.pop()
            for f in (p.stdin,p.stdout,p.stderr):f.close()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.terminate()
                try:p.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=1)

    def status(self):
        for mode,p in zip(('publication','control'),self.procs):
            rc=p.poll()
            if rc is None:continue
            # Never expose raw SSH output, arguments, addresses or private material.
            os.set_blocking(p.stderr.fileno(),False)
            tail=p.stderr.read(16384) or b''
            safe=('Permission denied','Host key verification failed','Connection refused',
                  'Connection closed','Connection reset','AccessDenied','TimeoutError',
                  'FileNotFoundError','ValueError','RuntimeError','ModuleNotFoundError',
                  'BrokenPipeError','No space left','CalledProcessError','OSError')
            kinds=[label for label in safe if label.encode() in tail]
            frames=re.findall(rb'fresh_h45_([a-z_]+)\.py", line ([0-9]+)',tail)
            raise RuntimeError('gateway %s exit %s %r %r'%(mode,rc,kinds,frames[-3:]))

    def __call__(self,plan,authority,packet):
        need(not self.used and pin(authority) and pin(packet))
        self.used=True
        run,stop=plan['run'],plan['stop']['at']
        need(self.args['run']==run and self.args['stop']==stop
             and self.args['channel']==plan['owner_channel'] and self.args['expires']<=stop-8)
        window=Window(stop,self.confirm)
        window.left()
        units,conf=render(**dict(self.args,now=int(time.time()),prior=authority))
        relay=fingerprint(conf)
        need(self.install(units,conf,plan)==relay)
        try:
            streams=[]
            for mode in ('publication','control'):
                window.left()
                need(fingerprint(encode(self.cfg))==self.pin)
                cmd=command(mode,run,self.entry,self.modules,relay,plan['gateway_build'])
                argv=transport(self.cfg,plan,cmd,stop-int(time.time()))
                from fresh_h45_instance_connect import refresh
                refresh(self.cfg,plan)
                window.left()
                p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE,bufsize=0,start_new_session=True)
                self.procs.append(p)
                streams.append(Pipe(p.stdout,p.stdin,window))
                label='publication:' if mode=='publication' else 'listening:'
                try:
                    need(streams[-1].read(80)==(label+run).encode())
                except BaseException:
                    try:p.wait(timeout=1)
                    except subprocess.TimeoutExpired:pass
                    self.status()
                    raise
                window.left()
                self.status()
            self.announce(run,authority,packet,stop)
            return streams[1],streams[0],self.close
        except BaseException:
            self.close()
            raise


def bundle(units,conf,plan,source,pins,page,edge,access):
    from fresh_h45_gateway_install import MODULES,inventory
    from fresh_h45_settlement_page import assets
    cfg=parse(conf)
    need(pin(access) and cfg['run']==plan['run'] and cfg['stop']==plan['stop']['at']
         and cfg['edge']==fingerprint(edge) and fingerprint(page.raw)==plan['gateway_build'])
    files={'units/'+name:value for name,value in units.items()}
    files.update({'initial/'+n:v for n,v in assets(page.output/'initial',page.raw).items()})
    files.update({'initial/build.json':page.raw,'gateway.py':edge,'relay.json':conf})
    for m in MODULES:
        name='fresh_h45_'+m+'.py'
        data=(source/name).read_bytes()
        need(fingerprint(data)==pins[name])
        files[name]=data
    doc=dict(run=cfg['run'],stop=cfg['stop'],expires=cfg['expires'],edge=cfg['edge'],
             server=cfg['server'],initial=plan['gateway_build'],relay=fingerprint(conf),
             accessDigest=access,files={k:fingerprint(v) for k,v in files.items()})
    inventory(cfg['run'],doc,page.raw)
    header=encode(doc)+b'\n'
    need(len(header)<=32768 and sum(map(len,files.values()))<=40<<20)
    return header+b''.join(len(v).to_bytes(4,'big')+v for k,v in sorted(files.items())),fingerprint(header)


class Install:
    def __init__(self,cfg,cfg_pin,source,pins,page,edge,access,confirm):
        self.cfg,self.cfg_pin,self.source,self.pins=cfg,cfg_pin,source,dict(pins)
        self.page,self.edge,self.access,self.confirm=page,edge,access,confirm
        self.used=False

    def __call__(self,units,conf,plan):
        need(not self.used and fingerprint(encode(self.cfg))==self.cfg_pin)
        self.used=True
        wire,header=bundle(units,conf,plan,self.source,self.pins,self.page,self.edge,self.access)
        filename='fresh_h45_gateway_install.py'
        raw=(self.source/filename).read_bytes()
        need(fingerprint(raw)==self.pins[filename])
        command=shlex.join(['sudo','-n','--','/usr/bin/python3','-ISB','-c',raw.decode(),
                            plan['run'],header])
        stop=plan['stop']['at']
        need(self.confirm() is True)
        argv=transport(self.cfg,plan,command,stop-int(time.time()))
        from fresh_h45_instance_connect import refresh
        refresh(self.cfg,plan)
        left=parse(conf)['expires']-time.time()
        need(left>0)
        result=subprocess.run(argv,input=wire,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              timeout=left,check=True)
        need(result.stdout==(fingerprint(conf)+'\n').encode() and self.confirm() is True)
        return fingerprint(conf)
