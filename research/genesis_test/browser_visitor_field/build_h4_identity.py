"""Build local-only HTML from the private render archive and H3 proof. No wallet input."""
from pathlib import Path
from zipfile import ZipFile
import hashlib, json, re, sys, base64


def require(ok):
    if not ok:
        raise ValueError("Input authentication failed")


def checked(data, pin):
    require(hashlib.sha256(data).hexdigest() == pin)
    return data.decode()


def build(render, proof):
    import io
    raw = Path(proof).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == "db44b05db2df7235024bf9441205a0c665ad12c1faf183d1e6a24090a9bfafe8")
    with ZipFile(io.BytesIO(raw)) as p, ZipFile(render) as z:
        seal = p.read("seal-3.json")
        chain = json.loads(p.read("public-profile.json"))["chain"]
        require(re.fullmatch("[a-f0-9]{96}:[a-f0-9]{96}", chain))
        require(json.loads(seal)["native_block"]["body"]["chain_id"] == chain)
        account, = set(re.findall(r"wallet-[a-f0-9]{40}", seal.decode()))
        grant = z.read("return-projection/retained-request-projection.json").decode()
        require(account in grant and chain in grant)
        wallet = checked(z.read("modules/wallet.mjs"), "f67d5e3fc070f584d31e4501e23b825fc4525e517a2c1e957b2cc31017352e47")
        pq = checked(z.read("closed/runtime/pq.js"), "be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f")
    return page(pq, wallet, chain, account)


def page(pq, wallet, chain, account):
    derivation = wallet[:wallet.index("  function sign(")].replace("export function", "function")
    worker = pq + "\n" + derivation + """
  return account
}
onmessage=async e=>{
 try {postMessage(await derive(e.data,CHAIN)===TARGET ? 'MATCH' : 'NO MATCH')}
 catch {postMessage('CHECK FAILED')}
 finally {close()}
}
""".replace("CHAIN", json.dumps(chain)).replace("TARGET", json.dumps(account))
    script = """
const el=id=>document.getElementById(id), field=el('code'), statusNode=el('result')
if(location.protocol==='file:' && isSecureContext && crypto.subtle){
 field.disabled=false
 el('check').disabled=false
 el('check').onclick=()=>{
  let s=field.value.trim()
  field.value=''
  if(!/^[a-fA-F0-9]{64}$/.test(s)){statusNode.textContent='Expected 64 hexadecimal characters';return}
  const b=Uint8Array.from(s.match(/../g),v=>parseInt(v,16))
  s=''
  field.disabled=el('check').disabled=true
  statusNode.textContent='Checking…'
  const url=URL.createObjectURL(new Blob([atob('BUNDLE')],{type:'text/javascript'}))
  const w=new Worker(url)
  const finish=t=>{clearTimeout(timer);w.terminate();URL.revokeObjectURL(url);statusNode.textContent=t}
  const timer=setTimeout(()=>finish('CHECK FAILED'),30000)
  w.onerror=()=>finish('CHECK FAILED')
  w.onmessage=e=>finish(e.data)
  w.postMessage(b,[b.buffer])
 }
}
addEventListener('pagehide',()=>{field.value=''})
""".replace("BUNDLE", base64.b64encode(worker.encode()).decode())
    pin = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return """<!doctype html><meta charset=utf-8>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-PIN'; worker-src blob:; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'; connect-src 'none'">
<title>Community TEST 00001 · Offline</title>
<style>body{font:18px/1.5 system-ui;margin:10vh auto;max-width:34em;padding:1em;background:#101b2b;color:#fafafa}input,button{font:inherit;padding:.65em;border:0;border-radius:.4em}input{width:90%;margin:1em 0}button{background:#9fe6ce}output{display:block;margin-top:1em;color:#9fe6ce;font-weight:bold}</style>
<small>COMMUNITY TEST 00001 · BLOCK 3</small><h1>Offline wallet check</h1>
<p>Disconnect first. Type the code privately. Decline any password-saving prompt. This check cannot authorize a payment.</p>
<label>Original TEST wallet code<input disabled type=password autocomplete=off spellcheck=false id=code></label>
<button disabled id=check>Compare with funded account</button>
<output id=result></output><script>SCRIPT</script>""".replace("PIN", pin).replace("SCRIPT", script)


if __name__ == "__main__":
    render, proof, out = sys.argv[1:]
    with open(out, "x", encoding="utf8") as f:
        f.write(build(render, proof))
