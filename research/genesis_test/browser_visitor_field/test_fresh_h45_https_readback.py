"""Loopback-only TLS. No production credentials, controller or chain."""
import ssl,time,threading,tempfile,subprocess,unittest,http.client,os
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from unittest.mock import patch
from fresh_h45_https_readback import request
from fresh_h45_link import Window,fingerprint


class Handler(BaseHTTPRequestHandler):
    def handle(self):
        try:super().handle()
        except BrokenPipeError:pass  # Client rejects leaf before sending HTTP.
    def log_message(self,*a):pass
    def do_POST(self):
        self.server.posts+=1
        self.rfile.read(int(self.headers['Content-Length']))
        self.send_response(200)
        self.send_header('Set-Cookie','omega_private='+'a'*64+'; Secure; HttpOnly; SameSite=Strict; Path=/')
        self.send_header('Content-Length','2')
        self.end_headers()
        self.wfile.write(b'{}')
    def do_GET(self):
        self.send_response(302 if self.path=='/redirect' else 200)
        self.send_header('Content-Length','4')
        self.end_headers()
        self.wfile.write(b'feed')


class TLS(unittest.TestCase):
    def test_bound(self):
        with tempfile.TemporaryDirectory() as d:
            key,cert=Path(d)/'key',Path(d)/'cert'
            subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256',
                '-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                '-keyout',key,'-out',cert],check=True,stderr=subprocess.DEVNULL)
            leaf=fingerprint(ssl.PEM_cert_to_DER_cert(cert.read_text()))
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert,key)
            window=Window(int(time.time())+60,lambda:True)
            with HTTPServer(('127.0.0.1',0),Handler) as server:
                server.posts=0
                server.socket=ctx.wrap_socket(server.socket,server_side=True)
                t=threading.Thread(target=server.serve_forever,daemon=True)
                t.start()
                def local(host,port,**kw):
                    self.assertEqual((host,port),('127.0.0.1',443))
                    return http.client.HTTPSConnection(host,server.server_port,**kw)
                try:
                    with patch.dict(os.environ,SSL_CERT_FILE=str(cert)),patch(
                            'fresh_h45_https_readback.HTTPSConnection',local):
                        def get(pin,path,**kw):return request('127.0.0.1',pin,window,path,64,**kw)
                        self.assertRaises(ValueError,get,'0'*64,'/session',login='a'*43)
                        self.assertEqual(server.posts,0)
                        cookie=get(leaf,'/session',login='a'*43)
                        self.assertEqual(get(leaf,'/feed',cookie=cookie),b'feed')
                        self.assertRaises(ValueError,get,leaf,'/redirect',cookie=cookie)
                        self.assertEqual(server.posts,1)
                finally:
                    server.shutdown()
                    t.join()
