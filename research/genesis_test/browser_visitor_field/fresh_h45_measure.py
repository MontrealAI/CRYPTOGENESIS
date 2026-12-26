"""Stage inert browser bytes before validator preview. No listener or signing.
The controller uses a second pinned SSH process for every observation. TLS,
provider, transport approval and native floor checks remain separate.
"""
import hashlib,json,os,re,shlex,stat,subprocess,sys,time
from pathlib import Path


def need(ok):
    if not ok:raise ValueError('gateway preview held')


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(raw,assets):
    files=json.loads(raw)['files']
    need(0<len(raw)<=16384 and len(files)==22 and set(files)==set(assets)
         and {'index.html','fr.html','verify.js','wallet.mjs','entrance.mjs'}<=files.keys())
    parts=[raw]
    for name in sorted(files):
        data=assets[name]
        need(type(data) is bytes and 0<len(data)<=12<<20 and h(data)==files[name])
        parts.append(data)
    need(sum(map(len,parts))<=40<<20)
    return b''.join(len(x).to_bytes(4,'big')+x for x in parts)


def inspect_bytes(wire,stop):
    index=0
    def take(limit):
        nonlocal index
        n=int.from_bytes(wire[index:index+4],'big')
        index+=4
        need(0<n<=limit and index+n<=len(wire))
        index+=n
        return wire[index-n:index]
    raw=take(16384)
    doc=json.loads(raw)
    need(len(doc['files'])==22 and doc['guidedEndsAt']==stop)
    assets={k:take(12<<20) for k in sorted(doc['files'])}
    need(index==len(wire) and frame(raw,assets)==wire)
    return h(raw)


def guest(mode,run,deadline,challenge):
    stop=int(deadline)
    need(os.geteuid()==0 and mode in ('stage','read') and
         all(re.fullmatch('[0-9a-f]{64}',x) for x in (run,challenge))
         and time.time()<stop<=time.time()+1200)
    root=Path('/run/omega-00001-visitor')/run
    for p in (root.parent,root):
        s=p.lstat()
        need(p.resolve(strict=True)==p and stat.S_ISDIR(s.st_mode)
             and s.st_uid==0 and not s.st_mode&0o022)
    target=root/'preview.bin'
    need(not os.path.lexists(root/'STOP'))
    if mode=='stage':
        wire=sys.stdin.buffer.read((41<<20)+1)
        need(len(wire)<=41<<20)
        inspect_bytes(wire,stop)
        with target.open('xb') as f:
            os.fchmod(f.fileno(),0o400)
            need(f.write(wire)==len(wire))
            f.flush()
            os.fsync(f.fileno())
    s=target.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid==0 and stat.S_IMODE(s.st_mode)==0o400
         and s.st_nlink==1 and 0<s.st_size<=41<<20)
    data=target.read_bytes()
    result=inspect_bytes(data,stop)
    need(time.time()<stop and not os.path.lexists(root/'STOP'))
    import ssl
    cert=root/'tls/fullchain.pem'
    need(cert.resolve(strict=True)==cert and cert.stat().st_uid==0 and not cert.stat().st_mode&0o022)
    pem=cert.read_text().split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----'
    leaf=h(ssl.PEM_cert_to_DER_cert(pem))
    # The inactive image must have no serving wallet or active TLS listener.
    need(not any(os.path.lexists(root/n) for n in ('mailbox','public','runtime.json')))
    for table in ('tcp','tcp6'):
        for line in Path('/proc/net',table).read_text().splitlines()[1:]:
            fields=line.split()
            need(fields[3]!='0A' or int(fields[1].split(':')[1],16) not in (80,443))
    print(challenge,result,h(data),leaf)


def measure(cfg,cfg_pin,plan,page,source,source_pin,confirm,challenge,*,leaf,stage=False):
    from fresh_h45_gateway_connection import transport
    from fresh_h45_relay import encode
    from fresh_h45_settlement_page import assets
    stop=plan['stop']['at']
    script=Path(source).read_bytes()
    need(re.fullmatch('[a-f0-9]{64}',leaf) and h(script)==source_pin and h(page.raw)==plan['gateway_build']
         and re.fullmatch('[0-9a-f]{64}',challenge))
    wire=frame(page.raw,assets(page.output/'initial',page.raw))
    build=inspect_bytes(wire,stop)
    for mode in (('stage','read') if stage else ('read',)):
        need(confirm() is True and h(encode(cfg))==cfg_pin)
        cmd=shlex.join(['sudo','-n','--','/usr/bin/python3','-ISB','-c',script.decode(),
                        mode,plan['run'],str(stop),challenge])
        argv=transport(cfg,plan,cmd,stop-int(time.time()))
        from fresh_h45_instance_connect import refresh
        refresh(cfg,plan)
        left=stop-time.time()
        need(left>0)
        answer=subprocess.run(argv,input=wire if mode=='stage' else b'',timeout=left,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True)
        need(answer.stdout==f'{challenge} {build} {h(wire)} {leaf}\n'.encode()
             and confirm() is True and time.time()<stop)
    return build


if __name__=='__main__':guest(*sys.argv[1:])
