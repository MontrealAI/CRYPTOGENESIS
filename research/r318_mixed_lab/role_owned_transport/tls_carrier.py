"""Mutually pinned TLS 1.3 carrier for the disposable role worker.
Loopback lab fixture only. Real host deployment requires separate private endpoints,
host-generated transport keys, pins and fencing; never expose this listener publicly.
"""
import hashlib, os, select, signal, socket, ssl, struct, subprocess, sys, tempfile
from pathlib import Path
from cryptogenesis import codec
from transport_lab import need

def fingerprint(path):
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(path).read_text())).digest()
def exact(s, n):
    b=bytearray()
    while len(b)<n:
        x=s.recv(min(65536,n-len(b)))
        if not x: raise ValueError('TRUNCATED_FRAME')
        b.extend(x)
    return bytes(b)
def read_frame(s):
    n=struct.unpack('!I',exact(s,4))[0];need(0<n<=codec.MAX_BYTES,'FRAME_LIMIT')
    return exact(s,n)
def write_frame(s,b):
    need(0<len(b)<=codec.MAX_BYTES,'FRAME_LIMIT')
    s.sendall(struct.pack('!I',len(b))+b)
def context(server,cert,key,trust):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.verify_mode=ssl.CERT_REQUIRED
    ctx.load_cert_chain(cert,key)
    ctx.load_verify_locations(cafile=str(trust))
    return ctx

def serve(role,home,edition,cert,key,client_cert):
    sslctx=context(True,cert,key,client_cert)
    client_pin=fingerprint(client_cert)
    child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).with_name('remote_role_v2.py')),role,home,edition],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(8)
    print('READY',listener.getsockname()[1],flush=True)
    try:
        while child.poll() is None:
            conn,_=listener.accept()
            conn.settimeout(180)
            try:
                with sslctx.wrap_socket(conn,server_side=True) as peer:
                    need(hashlib.sha256(peer.getpeercert(True)).digest()==client_pin,'CLIENT_PIN')
                    raw=read_frame(peer)
                    req=codec.loads(raw)
                    child.stdin.write(raw+b'\n');child.stdin.flush()
                    need(select.select([child.stdout],[],[],180)[0],'RESPONSE_TIMEOUT')
                    answer=child.stdout.readline(codec.MAX_BYTES+2).rstrip(b'\n')
                    write_frame(peer,answer)
                    if req['op']=='quit':break
            except (ssl.SSLError,ConnectionError,ValueError,OSError) as exc:
                print('REFUSAL',type(exc).__name__,file=sys.stderr,flush=True)
            finally:conn.close()
    finally:
        listener.close()
        if child.poll() is None:child.terminate()
        child.wait(timeout=30)

def pair(home,name):
    cert=home/(name+'.crt');key=home/(name+'.key')
    subprocess.run(['openssl','req','-new','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1','-nodes','-x509','-days','2','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return cert,key

class TLSChannel:
    def __init__(self,name,home,edition):
        self.name=name;self.home=home;self.edition=edition;self.p=None
        self.cert_home=home.parent/('tls-'+name);self.cert_home.mkdir(mode=0o700)
        self.server_cert,self.server_key=pair(self.cert_home,'server')
        self.client_cert,self.client_key=pair(self.cert_home,'client')
        self.client_pin=fingerprint(self.server_cert)
        self.sslctx=context(False,self.client_cert,self.client_key,self.server_cert)
        self.start()
    def start(self):
        need(self.p is None,'DOUBLE_PROCESS')
        self.p=subprocess.Popen([sys.executable,'-B',str(Path(__file__)),self.name,str(self.home),self.edition,str(self.server_cert),str(self.server_key),str(self.client_cert)],stdout=subprocess.PIPE,start_new_session=True)
        need(select.select([self.p.stdout],[],[],180)[0],'TLS_START_TIMEOUT')
        line=self.p.stdout.readline().decode().split();need(len(line)==2 and line[0]=='READY','TLS_READY')
        self.port=int(line[1])
    def call(self,op,**kwargs):
        need(self.p is not None and self.p.poll() is None,'PROCESS_NOT_RUNNING')
        with socket.create_connection(('127.0.0.1',self.port),timeout=180) as conn:
            with self.sslctx.wrap_socket(conn,server_hostname='localhost') as peer:
                need(hashlib.sha256(peer.getpeercert(True)).digest()==self.client_pin,'SERVER_PIN')
                write_frame(peer,codec.canonical(dict(op=op,**kwargs)))
                answer=codec.loads(read_frame(peer))
        need(answer['ok'],answer.get('error','ROLE_REFUSAL'))
        return answer['result']
    def stop(self,crash=False):
        if self.p is None:return
        if crash and self.p.poll() is None:os.killpg(self.p.pid,signal.SIGKILL)
        elif self.p.poll() is None:self.call('quit')
        self.p.wait(timeout=30);self.p.stdout.close();self.p=None

if __name__=='__main__':serve(*sys.argv[1:])
