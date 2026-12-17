"""Pack the verified #215 site and public TEST example only."""
from pathlib import Path
import hashlib,json,base64,lzma,sys,re
here=Path(__file__).resolve().parent
src,hist,dest=map(Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
def pin(b,d):
 if sha(b)!=d: raise ValueError('Input changed')
 return b
inv=json.loads(pin((src/'STATIC.json').read_bytes(),'f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470'))
assets={n:pin((src/'site'/n).read_bytes(),d) for n,d in inv['files'].items()}
def read(n):return assets[n].decode()
def b64(s):return base64.b64encode(s).decode()
embed={n:b64(v) for n,v in assets.items() if n.startswith('py/') or n.endswith(('.zip','.py'))}
worker=(here/'worker-head.js').read_text().replace('ASSETS',json.dumps(embed))+'\n'
worker+=read('worker.js').replace("importScripts('py/pyodide.js','pq.js','journal.js')","importScripts('py/pyodide.js');\n"+read('pq.js')+'\n;'+read('journal.js')+'\n').replace("new URL('py/',location.href).href","'https://assets.invalid/py/'")
def page(name):
 html=read(name+'.html')
 body=html.split('<body>')[1].split('<script')[0]
 js=[]
 for filename in re.findall(r'<script src="(.*?)"',html):
  code=read(filename).replace("new Worker('worker.js')","new Worker(workerURL)").replace("siteRoot+'wallet.html'+t('?en','?fr')","siteRoot+t('?wallet&en','?wallet&fr')").replace("siteRoot+location.search+'#room/'","siteRoot+location.search.replace('wallet&','')+'#room/'")
  if filename=='discovery.js':
   old="const buf=await request(siteRoot+'trust.json',16384)"
   assert code.count(old)==1
   code=code.replace(old,"const buf=binary(pinnedDescriptor);ok(buf.length<=16384)")
  js.append(code)
 return [body,read('phone.css' if name=='wallet' else 'watch.css'),'\n;\n'.join(js)]
payload=pin(lzma.decompress(hist.read_bytes()),'b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391').decode()
doc=(here/'shell.html').read_text()
for k,v in [('PAGES',json.dumps([page('index'),page('wallet')]).replace('<','\\u003c')),('WORKER',json.dumps(worker).replace('<','\\u003c')),('ARCHIVE',payload),('QRCODE',(here/'qr.js').read_text()),('RUNTIME',read('runtime.js').replace("new Worker('worker.js')","new Worker(workerURL)"))]:
 doc=doc.replace('/*'+k+'*/',v)
dest.write_text(doc)
print(dest.stat().st_size,sha(dest.read_bytes()))
