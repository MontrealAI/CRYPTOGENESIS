"""Build an instrumented r10 copy for local profiling only.

Use python profile_r10.py R10/app.mjs PREPARED/browser OUT.js with the
same prepared browser tree as build.sh. Never serve or install the output.
Signature-family and base64 timers overlap the certificate timer. The UI
timer covers the status text assignment only, excluding layout and paint.
"""
from pathlib import Path
from subprocess import run
import tempfile
import sys
from hashlib import sha256
app,base,out=(Path(x).resolve() for x in sys.argv[1:])
if sha256(app.read_bytes()).hexdigest()!='b8ab0735b7ed104b495961cdf9b5d7498ea4a11ee64be89ba2467d998fba15cc':
    raise ValueError('expected original r10 app.mjs')
if sha256((base/'keys.mjs').read_bytes()).hexdigest()!='62466275863ebc98f4bc079cb2628d7e6d83ebbf3d3a45d65386ec6709475637':
    raise ValueError('wrong browser inputs')
if out.exists():
    raise FileExistsError(out)
src=app.read_text()
def replace(a,b):
    global src
    if a not in src: raise ValueError(a)
    src=src.replace(a,b)
replace('const $ = id', '''window.timings={}
function measure(k,fn){
  let at=performance.now()
  try{return fn()}finally{timings[k]=(timings[k]||0)+performance.now()-at}
}
const $ = id''')
replace("verifyQuorum(prior,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',body))","measure('certificate',()=>verifyQuorum(prior,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',body)))")
replace("parent=digest('block',block.body)","parent=measure('hash',()=>digest('block',block.body))")
replace("copy?.add(block)","measure('export',()=>copy?.add(block))")
replace('cached=await pages.get(end)',"const at=performance.now();cached=await pages.get(end);timings.idb=(timings.idb||0)+performance.now()-at")
replace("validate(parseWire(cached),start,count)","validate(measure('decode',()=>parseWire(cached)),start,count)")
replace("$('state').textContent=t('Rechecking saved block ','Revérification du bloc enregistré ')+start+' / '+head.height","measure('statusDOM',()=>{$('state').textContent=t('Rechecking saved block ','Revérification du bloc enregistré ')+start+' / '+head.height})")
replace("verified.set(height,parent)","verified.set(height,parent);if(height%128n===0n)console.log('PROFILE '+height+' '+JSON.stringify(timings))")
with tempfile.TemporaryDirectory(dir=base) as tmp:
    d=Path(tmp)
    for f in base.glob('*.mjs'):
        code=f.read_text()
        if f.name=='keys.mjs':
            code=code.replace('  const raw = publicBytes(algorithm, publicKey);','  const at=performance.now(); const raw = publicBytes(algorithm, publicKey);').replace('return signer.verify(unbase64(signature, signer.lengths.signature), message, raw, { context });',"""const sig=unbase64(signature,signer.lengths.signature); const t=performance.now()
  timings.b64=(timings.b64||0)+t-at
  const r=signer.verify(sig,message,raw,{context})
  timings[algorithm]=(timings[algorithm]||0)+performance.now()-t
  return r""")
        (d/f.name).write_text(code)
    run([base/'node_modules/.bin/esbuild','--platform=browser','--bundle','--minify','--outfile='+str(out)],input=src.encode(),cwd=d,check=True)
