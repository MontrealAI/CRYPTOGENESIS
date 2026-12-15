import json,hashlib,base64,pathlib,sys
P=pathlib.Path
def cid(b):return 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(b).digest()).decode().lower().rstrip('=')
def enc(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False).encode()
def rep(s,a,b):
 assert a in s,a
 return s.replace(a,b)
web=P(sys.argv[1]).resolve()
conf=json.load(open(web.parent/'app.json'))
files=conf['files']
assert cid(enc(dict(schema='join-native-app-1',files=files)))==conf['root']=='bafkreibtrx2wyqnrwpsr7vbpkycmn7tl7rswqnbnnppzh7dnxgxvqfab4y'
original={c for f in files.values() for c in f['chunks']}; bundled={}
provider='separate-private-helia'
for name,f in files.items():
 b=(web/name).read_bytes()
 assert hashlib.sha256(b).hexdigest()==f['sha256']
 if name=='network.js':
  s=b.decode().split('class Bus{')[0]+P('src/transport.js').read_text()
  b=s.encode()
 if name=='mesh.js':
  s=b.decode()
  s=rep(s,"credentials:'omit'","credentials:'same-origin'")
  b=s.encode()
 if name=='field.py':
  b+=b'\n'+P('src/wallet.py').read_bytes()
 if name=='worker.js':
  b=rep(b.decode(),'    if(guard)await guard.check()',P('src/derive.js').read_text()+'    if(guard)await guard.check()').encode()
 if name=='pq.js':
  assert f['sha256']=='8890b03cb783a349e86d1eea02dea89fc3ea7370abc3de0515eff055971befc8'
  b=rep(b.decode(),'suites.get(name).keygen()', 'suites.get(name).keygen(globalThis.walletSeeds?.get(name))').encode()
 if name=='mesh.js':
  s=rep(b.decode(),'root.seals.length>16','root.seals.length>40')
  s=rep(s,'async function fetchParts(base,cid,expected){','async function fetchParts(base,cid,expected,memo=new Map()){')
  s=rep(s,'   const controller=new AbortController()', '   if(memo.has(cid))return memo.get(cid)\n   const controller=new AbortController()')
  s=rep(s,'   return new TextDecoder(\'utf-8\',{fatal:true}).decode(raw)', '   const decoded=new TextDecoder(\'utf-8\',{fatal:true}).decode(raw);memo.set(cid,decoded);return decoded')
  b=s.encode()
 if name in ('phone.js','phone.css','index.html'):
  b=P('src',name).read_bytes()
 if len(sys.argv)==3:
  out=P(sys.argv[2]).resolve()/name
  out.parent.mkdir(parents=True,exist_ok=True)
  with out.open('xb') as stream: stream.write(b)
 chunks=[b[i:i+524288] for i in range(0,len(b),524288)]
 for v in chunks:
  if cid(v) not in original:bundled[cid(v)]=v.decode()
 f.update(bytes=len(b),chunks=[cid(v) for v in chunks],sha256=hashlib.sha256(b).hexdigest())
root=enc(dict(schema='join-native-app-1',files=files))
bundled[cid(root)]=root.decode()
expected=json.load(open('app.json'))
assert cid(root)==expected['root'] and files==expected['files']
print('Participant app verified',cid(root))
