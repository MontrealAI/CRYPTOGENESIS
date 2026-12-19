"""Private TEST static files only. Bind loopback, no account or wallet APIs."""
import hashlib
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def serve():
    assets = {}
    for line in (ROOT/'site.sha256').read_text().splitlines():
        digest, name = line.split('  ',1)
        data = (ROOT/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('Changed asset')
        assets['/'+name.removeprefix('site/')] = data

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            key = '/index.html' if self.path=='/' else self.path
            if self.headers.get('Host')!=address or key not in assets:
                return self.send_error(404)
            data = assets[key]
            self.send_response(200)
            self.send_header('Content-Type','application/wasm' if key.endswith('.wasm') else mimetypes.guess_type(key)[0] or 'application/octet-stream')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self' 'unsafe-eval'; connect-src 'self'; worker-src 'self' blob:; style-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        address='127.0.0.1:'+str(server.server_port)
        timer=threading.Timer(1800,server.shutdown)
        timer.daemon=True
        timer.start()
        print('http://'+address+'/',flush=True)
        try: server.serve_forever()
        finally: timer.cancel()

if __name__=='__main__':
    serve()
