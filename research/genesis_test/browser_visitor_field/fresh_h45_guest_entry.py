"""Measured one-window stdio entry. No AWS or signing interface.
Invoke through the approved pinned guest delivery with -ISB after checking
this file's own digest. The two connections have distinct fixed purposes.
"""
import os,sys,stat,time,re,json,hashlib
from pathlib import Path

BASE=Path('/run/omega-00001-visitor')
MODULES=('link','relay','conduit','supervisor','frames','install_page','reconstruct','publication')


def require(ok):
    if not ok:raise ValueError('settlement guest held')


def trusted(path,directory=False):
    s=path.lstat()
    require(path.resolve(strict=True)==path and s.st_uid==0 and not s.st_mode&0o022)
    if directory:require(stat.S_ISDIR(s.st_mode))
    else:require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<s.st_size<=2**20)


def manifest(root):
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (root/('fresh_h45_'+n+'.py') for n in MODULES)}


def digest(m):
    return hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def launch(mode,run,modules,relay_pin,initial):
    require(mode in ('control','publication') and all(re.fullmatch('[0-9a-f]{64}',v)
            for v in (run,modules,relay_pin,initial)))
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.geteuid()==0)
    root=BASE/run
    require(Path(__file__).resolve()==root/'fresh_h45_guest_entry.py')
    trusted(BASE,True)
    trusted(root,True)
    for n in MODULES:
        trusted(root/('fresh_h45_'+n+'.py'))
    require(digest(manifest(root))==modules)
    config=root/'relay.json'
    trusted(config)
    raw=config.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==relay_pin)
    c=json.loads(raw)
    require(c['run']==run and time.time()<c['expires']<=c['stop']-8 and c['stop']<=time.time()+1200)
    # Claim only once, even if the stream disconnects before the first frame.
    (root/('.claimed-'+mode)).mkdir(mode=0o700)
    sys.path.append(str(root))
    from fresh_h45_conduit import Pipe,connect_once
    from fresh_h45_link import Window
    from fresh_h45_install_page import guest
    window=Window(c['stop'],lambda:time.time()<c['expires'] and not os.path.lexists(root/'STOP'))
    stream=Pipe(sys.stdin.buffer,sys.stdout.buffer,window)
    if mode=='publication':
        stream.write(('publication:'+run).encode())
        guest(stream,root,initial)
    else:
        connect_once(root,stream)


if __name__=='__main__':
    launch(*sys.argv[1:])
