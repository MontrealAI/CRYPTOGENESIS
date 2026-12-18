"""Build a private, offline TEST receipt verifier from the exact #233 inventory."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reader_trial import bundle, materialize

# Never resolve a URL on the network. Supply the exact in-memory bytes to
# Pyodide and the historical verifier, including the original nine proofs.
RUNTIME = r"""
const root='https://offline.invalid/'
const nativeImport=self.importScripts.bind(self)
function asset(path) {
  const url=new URL(path,root)
  if(url.origin!=='https://offline.invalid'||!Object.hasOwn(files,url.pathname))
    throw Error('Unknown local file '+url.pathname)
  return files[url.pathname]
}
self.fetch=async function(path) {
  const b=asset(typeof path==='string'?path:path.url||path.href)
  return new Response(b,{headers:{'content-type': String(path).endsWith('.wasm')?
    'application/wasm':'application/octet-stream','content-length':String(b.byteLength)}})
}
self.importScripts=function(...paths){
  for(const path of paths){
    const url=URL.createObjectURL(new Blob([asset(path)],{type:'text/javascript'}))
    try{nativeImport(url)}finally{URL.revokeObjectURL(url)}
  }
}
"""
LAUNCH = r"""
async function unpack() {
 const packed=Uint8Array.from(atob(document.getElementById('payload').textContent),c=>c.charCodeAt(0))
 const reader=new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))
 const data=new Uint8Array(await new Response(reader).arrayBuffer())
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
   b=>b.toString(16).padStart(2,'0')).join('')
 if(hash!=='HASH')throw Error('Package changed')
 const n=new DataView(data.buffer).getUint32(0)
 const index=JSON.parse(new TextDecoder().decode(data.subarray(4,4+n)))
 const files=Object.create(null)
 let pos=4+n
 for(const [name,size] of index){files[name]=data.subarray(pos,pos+size);pos+=size}
 if(pos!==data.length)throw Error('Length')
 const url=URL.createObjectURL(new Blob([files['/verify.js']],{type:'text/javascript'}))
 try{
   const w=new Worker(url)
   w.postMessage(files,[data.buffer])
   return w
 }finally{URL.revokeObjectURL(url)}
}
"""


def build(archive, assets):
    with tempfile.TemporaryDirectory() as tmp:
        public = Path(tmp) / 'public'
        public.mkdir()
        pins = Path(tmp) / 'pins'
        keys = materialize(archive, public, pins)
        files = bundle(assets, public, pins, keys, 'https://offline.invalid')
        assert len(keys) == 9
        for key in keys:
            files['ipfs/' + key] = (public / key).read_bytes()
    worker = files['verify.js'].decode()
    assert worker.count("new URL('py/',location.href)") == 1
    worker = worker.replace("new URL('py/',location.href)", "new URL('py/',root)")
    wrapper = "let files; self.onmessage=async function(event){files=event.data;try{\n"
    # Load the same verifier in a dedicated worker, then trigger one replay.
    files['verify.js'] = (wrapper + RUNTIME + worker +
        "\nself.runStrict=runStrict;await self.onmessage()}catch(e){console.error(String(e));postMessage({failed:true})}}").encode()
    page = files.pop('index.html').decode()
    entries = sorted(files.items())
    index = json.dumps([['/'+k, len(v)] for k,v in entries], separators=(',', ':')).encode()
    raw = len(index).to_bytes(4,'big') + index + b''.join(v for k,v in entries)
    payload = base64.b64encode(gzip.compress(raw, compresslevel=6, mtime=0)).decode()
    launch = LAUNCH.replace('HASH', hashlib.sha256(raw).hexdigest())
    policy = ("default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; "
              "worker-src blob:; style-src 'unsafe-inline'; connect-src 'none'; "
              "base-uri 'none'; form-action 'none'")
    page = page.replace('<title>', '<meta http-equiv="Content-Security-Policy" content="'+policy+'"><title>')
    page = page.replace('<script>', '<script id="payload" type="application/octet-stream">'+payload+
                        '</script><script>'+launch)
    page = page.replace("el('#verify').onclick=()=>", "el('#verify').onclick=async()=>")
    page = page.replace("new Worker('verify.js')", "await unpack()").replace('worker.postMessage(null)', '')
    page = page.replace('PRIVATE TEST · HISTORY', 'OFFLINE · PRIVATE TEST').replace(
        'ESSAI PRIVÉ · HISTORIQUE', 'HORS LIGNE · ESSAI PRIVÉ')
    page = page[:page.index('<style>')+7] + (HERE/'pocket.css').read_text() + page[page.index('</style>'):]
    page = page.replace('</main>', '''</main><p id="offline">Open in a browser with JavaScript enabled. Unverified until you run the check.<br>Ouvrir dans un navigateur avec JavaScript activé. Reçu à vérifier.</p>''')
    page = page.replace('function show(){',"""function show(){
 el('#offline').textContent=t('Private copy · Unsigned · No network required',
 'Copie privée · Non signée · Sans connexion')""")
    assert 'await unpack()' in page and 'worker.postMessage' not in page
    return page.encode()


if __name__ == '__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    archive, assets, out = map(Path, sys.argv[1:])
    data = build(archive, assets)
    with out.open('xb') as f:
        f.write(data)
    print(hashlib.sha256(data).hexdigest(), len(data), out.name)
