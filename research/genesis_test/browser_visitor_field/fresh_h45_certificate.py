"""One temporary IP certificate and a closed readiness listener. No wallet.
The operator verifies protection before each invocation and removes validation
ingress before starting readiness. Credentials are confined to the private pipe.
"""
import os,sys,time,hashlib,ipaddress,re,stat,subprocess,ssl,json,shlex
from pathlib import Path
from hashlib import sha256

ARCHIVE='7cc659e72831edb002a772269b8c23eddb258f620ab2b3406bda52ea3223aa24'
PROBE='bfa3760154d0ee9560ddcd515a7af5b9a9a7663dff59bfc1f525fdd1fcb397f2'

def need(x):
    if not x:raise ValueError('gateway certificate hold')

def checked(p):
    st=p.lstat()
    need(p.resolve(strict=True)==p and st.st_uid==0 and stat.S_ISDIR(st.st_mode)
         and not st.st_mode&0o022)

def issue(root,ip,stop):
    import tarfile,io,tempfile,pwd
    data=sys.stdin.buffer.read(20<<20)
    need(sha256(data).hexdigest()==ARCHIVE)
    group=pwd.getpwnam('sovereign-edge')
    need(group.pw_uid>0 and group.pw_gid>0)
    if not root.parent.exists():
        root.parent.mkdir(mode=0o755)
        root.parent.chmod(0o755)
    checked(root.parent)
    root.mkdir(mode=0o750)
    os.chown(root,0,group.pw_gid)
    root.chmod(0o750)
    tls=root/'tls'
    tls.mkdir(mode=0o750)
    os.chown(tls,0,group.pw_gid)
    tls.chmod(0o750)
    with tempfile.TemporaryDirectory(dir='/run') as work:
        d=Path(work)
        binary=d/'lego'
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
            item,=[m for m in tar if m.isfile() and m.name in ('lego','./lego')]
            need(0<item.size<128<<20)
            with binary.open('xb') as f:f.write(tar.extractfile(item).read())
        binary.chmod(0o700)
        left=min(85,stop-time.time()-560)
        need(left>30)
        cmd=[str(binary),'run','--path',str(d/'acme'),'--account-id','omega-edge-private-trial',
             '--accept-tos','--server','https://acme-v02.api.letsencrypt.org/directory',
             '--domains',ip,'--http','--profile','shortlived']
        result=subprocess.run(cmd,timeout=left,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if result.returncode:
            msg=result.stderr.lower()
            print(next((n for n in ('rate limit','retry-after','connection refused','timeout',
                  'unauthorized','permission denied') if n.encode() in msg),'issuance failed'),flush=True)
            raise SystemExit(1)
        for ext,name in [('crt','fullchain.pem'),('key','key.pem')]:
            dest=tls/name
            with dest.open('xb') as f:f.write((d/'acme/certificates'/(ip+'.'+ext)).read_bytes())
            os.chown(dest,0,group.pw_gid)
            dest.chmod(0o440)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tls/'fullchain.pem',tls/'key.pem')
    check_port(80)
    print('certificate installed',flush=True)

def check_port(port):
    for table in ('tcp','tcp6'):
        for line in Path('/proc/net',table).read_text().splitlines()[1:]:
            f=line.split()
            need(f[3]!='0A' or int(f[1].split(':')[1],16)!=port)

def probe(root,ip,stop):
    import http.server,threading,hmac,select,socket
    checked(root.parent)
    checked(root)
    checked(root/'tls')
    check_port(80)
    check_port(443)
    packet=json.loads(sys.stdin.buffer.readline(65536))
    code=packet['source'].encode()
    need(sha256(code).hexdigest()==PROBE)
    ns={}
    exec(compile(code,'<trusted-observer>','exec'),ns)
    token,ack=packet['token'],packet['ack']
    need(all(re.fullmatch('[0-9a-f]{64}',v) for v in (token,ack)))
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(root/'tls/fullchain.pem',root/'tls/key.pem')
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            passed=self.path=='/ready' and hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+token)
            data=ack.encode() if passed else b''
            self.send_response(200 if passed else 403)
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    class Server(http.server.HTTPServer):
        def get_request(self):
            sock,addr=self.socket.accept()
            sock.settimeout(5)
            return ctx.wrap_socket(sock,server_side=True),addr
    with Server(('0.0.0.0',443),Handler) as server:
        server.timeout=5
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            now=int(time.time())
            result=ns['qualify_private_probe'](ip,'guest-loopback',token,ack.encode(),now,stop)
            need(result['qualified'] is True)
            with socket.create_connection(('127.0.0.1',443),timeout=5) as conn:
                with ssl.create_default_context().wrap_socket(conn,server_hostname=ip) as s:
                    cert=ns['cert_fields'](s.getpeercert(),s.getpeercert(True),ip,now,stop)
            need(cert.pop('fingerprint_sha256')==result['peer_sha256'])
            print(json.dumps(dict(result=result,cert=dict(cert,verified_system_trust=True),
                                  observed_at=int(time.time()))),flush=True)
            need(select.select([sys.stdin],[],[],min(360,max(0,stop-time.time()-120)))[0])
            need(sys.stdin.buffer.readline(10)==b'close\n')
        finally:server.shutdown()
    check_port(80)
    check_port(443)
    print('preview closed',flush=True)

def guest(mode,run,ip,stop):
    os.umask(0o077)
    stop=int(stop)
    need(os.geteuid()==0 and re.fullmatch('[a-f0-9]{64}',run)
         and time.time()<stop<=time.time()+1200 and ipaddress.IPv4Address(ip).is_global)
    root=Path('/run/omega-00001-visitor')/run
    {'issue':issue,'probe':probe}[mode](root,ip,stop)

if __name__=='__main__':guest(*sys.argv[1:])
