"""Defensive Worker response CSP/Blob/WebAssembly interoperability on loopback."""
import gi, json, ssl, tempfile, subprocess, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, WebKit2, GLib, Gio
Gtk.init([])
def waitjs(v,q):
    loop=GLib.MainLoop(); out=[]
    def done(obj,result,*x):
        try: out.append(obj.evaluate_javascript_finish(result).to_string())
        except GLib.Error as e: out.append(str(e))
        loop.quit()
    timer=GLib.timeout_add_seconds(20,lambda:(loop.quit(),False)[1])
    v.evaluate_javascript(q,-1,None,None,None,done)
    loop.run()
    if out: GLib.source_remove(timer)
    assert out,"missing result"
    return out[0]
with tempfile.TemporaryDirectory() as d:
    crt=Path(d)/"tls.crt"; key=Path(d)/"tls.key"
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-keyout",key,
                    "-out",crt,"-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1"],check=True,stderr=subprocess.DEVNULL)
    class Server(BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def do_GET(self):
            kind,stage=self.path.strip('/').split('/')
            if kind=="page":
                # HTML meta is deliberately strict. Its worker-src self permits only the Worker entry URL.
                data=b"""<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; worker-src 'self'"><script src="/client/init"></script>"""
                typ="text/html"
            elif kind=="client":
                data=b"""
                const test=(mode,type)=>new Promise(r=>{
                  const w=new Worker('/'+type+'/'+mode,{type})
                  w.onmessage=({data})=>{w.terminate();r(data)}
                  w.onerror=()=>{w.terminate();r({error:'worker'})}
                  setTimeout(()=>{w.terminate();r({error:'timeout'})},10000)
                });
                (async()=>{window.result={}
                  for (const mode of ['none','strict','scoped']) {
                    window.result[mode]=await Promise.all([test(mode,'classic'),test(mode,'module')]);
                  }
                })();"""
                typ="application/javascript"
            else:
                classic=kind=="classic"
                snippet= ("try{const u=URL.createObjectURL(new Blob(['globalThis.probe=42'],{type:'text/javascript'})); importScripts(u); ans.blob=globalThis.probe===42}catch(e){ans.blob=false}"
                 if classic else "try{const u=URL.createObjectURL(new Blob(['export default 42'],{type:'text/javascript'})); ans.blob=(await import(u)).default===42}catch(e){ans.blob=false}")
                data=("const ans={}; (async()=>{"+snippet+
                      ";try{await WebAssembly.instantiate(new Uint8Array([0,97,115,109,1,0,0,0]));ans.wasm=true}"
                      "catch(e){ans.wasm=false}postMessage(ans)})();").encode()
                typ="application/javascript"
            self.send_response(200)
            self.send_header("Content-Type",typ)
            self.send_header("Content-Length",str(len(data)))
            if kind in ("classic","module") and stage=="strict":
                self.send_header("Content-Security-Policy","script-src 'self'")
            if kind in ("classic","module") and stage=="scoped":
                self.send_header("Content-Security-Policy","script-src 'self' blob: 'wasm-unsafe-eval'; connect-src 'self'")
            self.end_headers();self.wfile.write(data)
    server=ThreadingHTTPServer(("127.0.0.1",0),Server)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(crt,key)
    server.socket=tls.wrap_socket(server.socket,server_side=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    ctx=WebKit2.WebContext.new_ephemeral()
    ctx.allow_tls_certificate_for_host(Gio.TlsCertificate.new_from_file(str(crt)),"127.0.0.1")
    v=WebKit2.WebView.new_with_context(ctx)
    w=Gtk.OffscreenWindow();w.add(v);w.show_all()
    loop=GLib.MainLoop()
    def load(_v,event):
        if event==WebKit2.LoadEvent.FINISHED: loop.quit()
    v.connect("load-changed",load)
    v.load_uri("https://127.0.0.1:"+str(server.server_port)+"/page/index")
    GLib.timeout_add_seconds(20,lambda:(loop.quit(),False)[1]);loop.run()
    for i in range(50):
        result=json.loads(waitjs(v,"JSON.stringify(window.result||{})"))
        if set(result)=={"none","strict","scoped"}: break
    print(json.dumps(result,sort_keys=True))
    assert result["none"]==[{"blob":True,"wasm":True}]*2
    assert result["strict"]==[{"blob":False,"wasm":False}]*2
    assert result["scoped"]==[{"blob":True,"wasm":True}]*2
    server.shutdown()
    w.destroy()

