"""Serve one private TEST archive and pinned verification code over loopback."""
import argparse, hashlib, http.server, os, pathlib, webbrowser
from pathlib import Path
HERE=Path(__file__).resolve().parent

def server(web, archive, digest):
    files={'/':(HERE/'viewer.html').read_bytes()}
    for line in (HERE/'viewer.sha256').read_text().splitlines():
        sha,name=line.split()
        data=(web/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=sha:raise ValueError(name)
        files['/'+name]=data
    if archive.stat().st_size>16<<20:raise ValueError("Archive too large")
    files['/archive.json']=archive.read_bytes()
    if hashlib.sha256(files['/archive.json']).hexdigest()!=digest:
        raise ValueError("Archive hash mismatch")
    class Static(http.server.BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def do_GET(self):
            path=self.path.split('?')[0]
            if (path not in files or self.headers.get('Host')!=self.server.authority or
                self.headers.get('Sec-Fetch-Site','none') not in ('none','same-origin')):
                return self.send_error(404)
            data=files[path]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8" if path=='/' else
                {'.js':'text/javascript','.wasm':'application/wasm','.json':'application/json'}.get(
                Path(path).suffix,'application/octet-stream'))
            self.send_header('Cache-Control','no-store')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Static)
    srv.authority='127.0.0.1:'+str(srv.server_port)
    return srv,'http://'+srv.authority+'/#'+digest

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('web',type=Path)
    ap.add_argument('archive',type=Path)
    ap.add_argument('sha256')
    args=ap.parse_args()
    srv,url=server(args.web,args.archive,args.sha256)
    with srv:
        print(url,flush=True)
        webbrowser.open(url)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
