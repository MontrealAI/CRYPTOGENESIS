"""Optional Linux TEST wallet edge manager. Run only via the dedicated service account."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import ssl
import stat
import sys
import time
from urllib.parse import urlsplit

EDGE = 'bcf7fadfb44f4a719294a2fb88582bf9c2f1eed8001e5f1138e83308a05a5e68'
WORKER = '1ff576dd191f413f5a50e2f74f9d58173ee3856093438343def14b844732d81b'
APP = '5690afdea309f4a4ceb3c4dca3ded4227cbde4e6493f7bcb0806ed3bcfc607d8'
KIT = '6710d6cbd37bb5779bdc10ff3c2de1f315ae39429baa42e1a5436836f403e8eb'
CONFIG = Path('/etc/omega-gateway')
CONTROL = Path('/run/omega-gateway/control')
WORK = Path('/run/omega-wallet/worker')


def check(ok):
    if not ok:
        raise ValueError('gateway refused')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def protected(path):
    info=path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode & 0o022)
    check(info.st_size<=131072)
    return path.read_bytes()


def origin(value):
    u=urlsplit(value)
    check(u.scheme=='https' and u.hostname and re.fullmatch('[a-z0-9.-]+',u.hostname))
    check(value=='https://'+u.hostname+(':'+str(u.port) if u.port else ''))
    return u.hostname


def decision(root):
    # The host administrator installs this attestation out of band after approval.
    # Neither the observer nor the wallet can create or update it.
    d=root.lstat()
    check(stat.S_ISDIR(d.st_mode) and d.st_uid==0 and not d.st_mode & 0o022)
    raw=protected(root/'approval.json')
    a=json.loads(raw)
    check(a['scope']=='TEST-wallet-https-v1' and a['approved'] is True)
    check(all(re.fullmatch('[a-zA-Z0-9._-]{1,100}',a[k]) for k in ('decision','operator','infrastructure')))
    check(type(a['from']) is int and type(a['until']) is int and a['from']<=time.time()<a['until'])
    ids=[a[k] for k in ('observer','edge','worker','validator')]
    check(all(type(i) is int and i>0 for i in ids) and len(set(ids))==4 and a['edge']==os.getuid())
    check(type(a['port']) is int and 1024<=a['port']<=65535)
    wire=protected(root/'binding.json')
    check(sha(wire)==a['binding'])
    b=json.loads(wire)
    check(b['schema']=='community-test-2' and b['edge']==EDGE and b['worker']==WORKER and b['assets']['app.js']==APP)
    check(all(a[k]==b[k] for k in ('gateway','origin','chain','first','profile')))
    origin(b['gateway'])
    origin(b['origin'])
    check(b['gateway']!=b['origin'])
    check(a['role']==('payments' if b.get('payments_only') else 'primary'))
    if a['role']=='payments':
        check(b['issuer'] is None and b['grants_per_day']==0)
    key=(root/"tls.key").lstat()
    check(stat.S_ISREG(key.st_mode) and key.st_uid==a["edge"] and not key.st_mode & 0o077)
    current=sha(protected(root/'fullchain.pem'))
    if current!=a['certificate']:
        # Only the enrolled renewal agent can publish this root-owned handoff.
        # The original approval still pins hostname, authority, operator and expiry.
        check(a.get('managed') is True)
        renewal=json.loads(protected(root/'renewal.json'))
        check(renewal==dict(approval=sha(raw),certificate=current))
    a['loaded_certificate']=current
    return sha(raw),a,b


def authenticated_tls(edge,root,a,ca=None):
    # Complete a TLS handshake against the loaded key in memory before binding TCP.
    # Production uses the OS trust store. The isolated test supplies its disposable CA.
    ctx=edge.tls(root/'fullchain.pem',root/'tls.key')
    client=ssl.create_default_context(cafile=ca)
    client.hostname_checks_common_name=False
    incoming,outgoing=ssl.MemoryBIO(),ssl.MemoryBIO()
    c=client.wrap_bio(incoming,outgoing,server_hostname=origin(a['gateway']))
    s=ctx.wrap_bio(outgoing,incoming,server_side=True)
    for _ in range(10):
        for side in (c,s):
            try:
                side.do_handshake()
            except ssl.SSLWantReadError:
                pass
        if c.version() and s.version():
            try:
                peer=c.getpeercert()
            except ValueError:
                continue
            check(sha(protected(root/'fullchain.pem'))==a['loaded_certificate'])
            return ctx,ssl.cert_time_to_seconds(peer['notAfter'])
    raise ValueError('TLS')


def preflight(edge,worker,a,tip):
    from cryptogenesis import codec, wallet_network
    def get(route):
        code,raw=edge.query(worker,a['worker'],route,b'')
        check(code==200)
        return codec.loads(raw)
    profile=get('/profile')
    check(wallet_network.profile_pin(profile)==a['profile'] and profile['chain_id']==a['chain'])
    check(sha(codec.canonical(get('/anchor')))==a['first'])
    head=get('/head')
    check(sha(codec.canonical(head))==tip and head['statement']['valid_until']>time.time())


class Manager:
    def __init__(self,edge,root,worker,ca=None):
        self.edge,self.root,self.worker,self.ca=edge,root,worker,ca
        self.pid=None

    def stop(self):
        if self.pid:
            try:
                os.kill(self.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(self.pid,0)
            self.pid=None

    def refresh(self):
        if self.pid and os.waitpid(self.pid,os.WNOHANG)[0]:
            self.pid=None
        try:
            pin,a,b=decision(self.root)
            if self.pid and (pin!=self.active or a['loaded_certificate']!=self.cert or time.time()>=self.expiry or time.monotonic()>=self.limit):
                self.stop()
            return pin,a,b
        except Exception:
            self.stop()
            raise

    def command(self,uid,msg):
        pin,a,b=self.refresh()
        check(uid==a['observer'])
        op=msg['action']
        if op=='disable':
            self.stop()
        elif op=='enable':
            check(not self.pid and msg['approval']==pin and msg['chain']==a['chain'] and msg['first']==a['first'])
            preflight(self.edge,self.worker,a,msg['checkpoint'])
            tls,expires=authenticated_tls(self.edge,self.root,a,self.ca)
            same,again,_=self.refresh()
            check(same==pin and again['loaded_certificate']==a['loaded_certificate'])
            self.cert=a['loaded_certificate']
            self.expiry=min(expires,a['until'])
            self.limit=time.monotonic()+self.expiry-time.time()
            self.active=pin
            parent=os.getpid()
            with socket.create_server(('127.0.0.1',a['port']),backlog=32) as listener:
                self.pid=os.fork()
                if not self.pid:
                    try:
                        check(ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent)
                        signal.setitimer(signal.ITIMER_REAL,max(0.001,self.limit-time.monotonic()))
                        # Keep only the approved loopback listener. Drop control descriptors.
                        for name in os.listdir('/proc/self/fd'):
                            fd=int(name)
                            if fd>2 and fd!=listener.fileno():
                                try:
                                    os.close(fd)
                                except OSError:
                                    pass
                        self.edge.Ingress(listener,b,tls,self.worker,a['worker']).serve_forever()
                    finally:
                        os._exit(1)
        else:
            check(op=='status')
        return dict(state='listening' if self.pid else 'off',approval=pin,role=a['role'],
                    gateway=a['gateway'],chain=a['chain'],first=a['first'],until=a['until'],
                    managed=a.get('managed') is True,certificate=a['loaded_certificate'],
                    tls_until=int(self.expiry) if self.pid else None)


def serve(root=CONFIG,control=CONTROL,worker=WORK,ca=None):
    check(os.getuid()!=0 and os.geteuid()==os.getuid() and set(os.getgroups())<={os.getgid()})
    kit=Path(sys.executable).parent.parent.parent
    check(sha(protected(kit/'KIT.sha256'))==KIT and sha(protected(kit/'community/edge.py'))==EDGE)
    sys.path.insert(0,str(kit/'community'))
    import edge
    edge.runtime()
    m=Manager(edge,root,worker,ca)
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as service:
        control.unlink(missing_ok=True)
        service.bind(str(control))
        control.chmod(0o660)
        service.listen(4)
        service.settimeout(.4)
        try:
            while True:
                try:
                    m.refresh()
                except Exception:
                    pass
                try:
                    client,_=service.accept()
                except TimeoutError:
                    continue
                with client:
                    client.settimeout(.4)
                    try:
                        raw=client.recv(2049)
                        check(len(raw)<=2048)
                        result=m.command(edge.uid(client),json.loads(raw))
                        client.sendall(json.dumps(result).encode())
                    except Exception as exc:
                        # No bodies, paths, UIDs, account data or hostnames in logs.
                        print('Gateway control refused',type(exc).__name__,file=sys.stderr,flush=True)
                        continue
        finally:
            m.stop()


if __name__=='__main__':
    serve()
