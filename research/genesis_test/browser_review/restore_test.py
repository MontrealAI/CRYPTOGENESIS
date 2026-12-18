"""Disposable TEST only. No secret in launch arguments, files, URLs or output."""
import base64, hashlib, json, secrets, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

bundle = Path("staged.js").read_bytes()
if hashlib.sha256(bundle).hexdigest() != 'be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f':
    raise ValueError("bundle")
derive = Path("derive.js").read_text()
program = """async ({seed,chain,msg,prior})=>{
const unlock=async (data,guard,postMessage)=>{
""" + derive + """
}
let ready=false
const secret=new Uint8Array(seed)
await unlock(['unlock',secret,chain],null,()=>{ready=true})
if(!ready||secret.some(Boolean))throw Error('unlock')
const keys={}, signatures={}
for (const name of ['ml-dsa-65','slh-dsa-sha2-128f']){
 const handle=pq.create(name)
 keys[name]=pq.pub(handle)
 const ctx='CRYPTOGENESIS-v1'
 const sig=pq.sign(name,handle,msg,ctx)
 if(!pq.verify(name,keys[name],msg,sig,ctx)||pq.verify(name,keys[name],btoa('changed'),sig,ctx))throw Error('signature')
 if(prior && (!pq.verify(name,keys[name],prior.msg,prior.signatures[name],ctx) ||
 !pq.verify(name,prior.keys[name],msg,sig,ctx)))throw Error('wrong owner')
 signatures[name]=sig
}
return {keys,signatures,msg}
}"""
def require(ok):
    if not ok: raise ValueError('recovery check')
def address(keys):
    prefix={'ml-dsa-65':'308207b2300b0609608648016503040312038207a100','slh-dsa-sha2-128f':'3030300b0609608648016503040315032100'}
    public={n:base64.b64encode(bytes.fromhex(prefix[n])+base64.b64decode(k)).decode() for n,k in keys.items()}
    data=json.dumps(dict(version=1,threshold=2,keys=public),sort_keys=True,separators=(',',':')).encode()
    return 'guest-'+hashlib.sha256(data).hexdigest()[:20]

with sync_playwright() as pw:
    def visit(seed, chain, prior=None):
        browser=pw.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
        try:
            page=browser.new_page()
            page.route('**/*',lambda r:r.fulfill(status=200,body='<html></html>',content_type='text/html'))
            page.goto('https://'+secrets.token_hex(8)+'.invalid/')
            require(page.evaluate('!localStorage.length && !sessionStorage.length && !document.cookie'))
            page.add_script_tag(content=bundle.decode())
            return page.evaluate(program,dict(seed=list(seed),chain=chain,msg=secrets.token_hex(24),prior=prior))
        finally:
            browser.close()
    seed=secrets.token_bytes(32)
    chain=secrets.token_hex(32)
    first=visit(seed,chain)
    restored=visit(seed,chain,first)
    require(first['keys']==restored['keys'] and first['msg']!=restored['msg'])
    for other in [visit(secrets.token_bytes(32),chain),visit(seed,secrets.token_hex(32))]:
        require(all(other['keys'][k]!=v for k,v in first['keys'].items()))
    print('PASS disposable two-family identity recovery',address(restored['keys']))
    print('Four new browser processes, independent origins, two signatures per challenge, alternate seed and chain differentiated')
