"""Offline Chromium replay of retained TEST #130 raw native seals.
Use Python 3.10+, Playwright for Python and an installed Chromium. Supply
--web pointing to the validator distribution's candidate/web folder,
--bundle SOVEREIGN-Consensus-25-Evidence.zip, and --receipt receipt.json from
https://github.com/MontrealAI/CRYPTOGENESIS/blob/06a66c5e1d22a8d1ca4f44501289183e69b30296/docs/evidence/consensus-scale-25/receipt.json
Optionally supply --chromium /path/to/chromium. No keys, networks, chain creation,
witness authentication, live settlement or NODE transport. A separate test worker
imports the original reader and invokes the core in its Pyodide runtime. Exercises the
v2 decoder and seal hash only. The test adds trailing whitespace to one
previously certified JSON representation to reach the exact wire budget.
The decoded value, signature, tip, account root and canonical digest must
match the unmodified archive. This does not establish a 3 MiB canonical
signed history, a witnessed Community 4→5 transition, or live operation.
"""
from playwright.async_api import async_playwright
from pathlib import Path
import argparse, json, asyncio, hashlib, zipfile
from urllib.parse import urlsplit

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--web', type=Path, required=True)
parser.add_argument('--receipt', type=Path, required=True)
parser.add_argument('--bundle', type=Path, required=True)
parser.add_argument('--chromium')
args = parser.parse_args()
sha = lambda data: hashlib.sha256(data).hexdigest()
receipt = args.receipt.read_bytes()
assert sha(receipt)=="94a6111e03e07e7e2e5cc4d7ee61c5becc62f6b79aecfa64daa12ec8b083e8c3", "receipt pin"
pin=json.loads(receipt)
bundle=args.bundle.read_bytes()
assert len(bundle)==pin['bundle']['bytes'] and sha(bundle)==pin['bundle']['sha256'], "proof bundle"
from io import BytesIO
with zipfile.ZipFile(BytesIO(bundle)) as z:
    assert sha(z.read('SHA256SUMS'))==pin['bundle']['manifest_sha256']
    proofs={k:z.read(k) for k in pin['proof_files']}
    assert all(sha(v)==pin['proof_files'][k] for k,v in proofs.items())
assert json.loads(proofs['integration-candidate/checkpoint.json'])==pin['campaign']['checkpoint']
data=dict(genesis=proofs['integration-candidate/genesis.json'].decode(),
          seals=[proofs[k].decode() for k in sorted(proofs) if '/seals/' in k],
          campaign=pin['campaign'])
inventory={
  "core.zip": [
    2577052,
    "4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380"
  ],
  "field.py": [
    3097,
    "7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19"
  ],
  "port.py": [
    15478,
    "d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658"
  ],
  "pq.js": [
    78305,
    "be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f"
  ],
  "py/hashlib-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": [
    11179,
    "4a6971a70bf547ad93f011e121392803ce1595e62e8b3ca719ffa3ec91384722"
  ],
  "py/lzma-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": [
    75355,
    "51b77233960d4353deee46bd23b39ebfd53039835693f7dc2fa8858c88e8eee8"
  ],
  "py/openssl-1.1.1w.zip": [
    2025919,
    "20b92cd9b9adb1a739af9f93772b60c084203aacf63ae1b2353951bd80c97f08"
  ],
  "py/pyodide-lock.json": [
    112205,
    "9c45b916001a750f4102fc287494f3eab215909c7535c626a20db80fd6333e2c"
  ],
  "py/pyodide.asm.js": [
    1255688,
    "6b4c90de5b7172873f04f21884d0e9d2274e305fe32116558fe3e4fbe3618d51"
  ],
  "py/pyodide.asm.wasm": [
    10105545,
    "a50dd1843f805a0b7c45b61037ee0d7b26dfe85efe0e18ef95a34ad24e401f5f"
  ],
  "py/pyodide.js": [
    14913,
    "b4cb23a53aba19c221659b9fb40a2f18281d685691dc06647fb0afd0681baf98"
  ],
  "py/python_stdlib.zip": [
    2360737,
    "16611534726e5d8ac2bd8f926410b2dcb8d6f49aa24913463533b457a2115c16"
  ],
  "py/sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": [
    563076,
    "43061928762b03482676a1e11dcef99a003148e59fe914b6a3e41180c382cfc3"
  ],
  "py/ssl-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": [
    63630,
    "1af0b011a3043331a8a2a358832dcee736deff73a55ad0393222ea533942094a"
  ],
  "worker.js": [
    1288,
    "279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01"
  ]
}
assets={k:(args.web/k).read_bytes() for k in inventory}
for k,(size,digest) in inventory.items():
    assert len(assets[k])==size and sha(assets[k])==digest,k
print("PASS receipt, ZIP, manifest, 8 proof files and 15 browser assets", flush=True)
pre=Path(__file__).with_name("budget.py").read_text()+"\n"+"""
case=json.loads(case)
cp=case['campaign']['checkpoint']
g=loads(case['genesis'])
assert g['validator_capacity']==ledger.EXPANDED_TEST_PROFILE
current=StandardNativeLedger(g,c)
assert browser_access.test_network(current)
assert current.chain_id==cp['chain_id']
assert len(case['seals'])==5
"""
step="""
raw=case['seals'][i]
original=loads(raw)
if i==1:
    raw=raw.ljust(current.round_envelope_budget)
    assert len(raw.encode())==3145728
    refused(lambda:loads(raw))
parts=dict(profile=json.dumps(dict(genesis=g)),seals=[raw],checkpoints=[])
s=decode_parts(parts)['seals'][0]
assert s==original and seal_digest(current,s)==digest(original)
r=case['campaign']['blocks'][i]
prev=current
if i==1:
    altered=deepcopy(s)
    cert=altered['native_block']['certificate']
    first=next(iter(cert.values()))
    sig=first['ml-dsa-65']
    first['ml-dsa-65']=('A' if sig[0]!='A' else 'B')+sig[1:]
    try:
        verify_certified(prev.fork(),altered)
    except ledger.LedgerError:
        pass
    else:
        raise AssertionError('altered certificate accepted')
curr=verify_certified(prev,s)
block=s['native_block']
intent=block['body']['transactions'][0]['body']
receipt=prev.fork().commit(block)
assert curr.state_commitment()==receipt['state_root']
assert curr.tip==r['tip']==receipt['block_hash']
assert curr.chain_id==cp['chain_id']
row=dict(height=curr.height,seats_before=prev.validator_count,seats_after=curr.validator_count,quorum=prev.quorum,epoch=curr.state['epoch'],intent=intent['kind'],balances={n:curr.state['accounts'][n]['balance'] for n in ('alice','bob')})
assert all(r[k]==row[k] for k in row)
if i==0:
    entrant=intent['payload']['incoming']
    assert entrant not in prev.state['validators'] and entrant in curr.state['validators'] and entrant not in block['certificate']
if i==1:assert entrant in block['certificate']
if i>=3:assert entrant not in curr.state['validators']
current=curr
json.dumps(row)
"""
post="""
assert current.height==cp['height']
assert current.tip==cp['tip']
def check_balance(state):
    if state.state_commitment()!=cp['state_root']:
        raise ValueError('balance commitment mismatch')
check_balance(current)
wrong=current.fork()
wrong._state['accounts']['alice']['balance']-=1
wrong._state['accounts']['bob']['balance']+=1
try:
    check_balance(wrong)
except ValueError as exc:
    assert str(exc)=='balance commitment mismatch'
else:
    raise AssertionError('changed balances accepted')
check_balance(current)
"""

harness="""importScripts('worker.js')
onmessage=async ({data})=>{
try{
 const py=await ready
 py.globals.set('case', JSON.stringify(data))
 py.runPython(%s)
 for(let i=0;i<5;i++){
   py.globals.set('i',i)
   postMessage({row:JSON.parse(py.runPython(%s))})
 }
 py.runPython(%s)
 postMessage({ok:true})
}catch(e){postMessage({error:e.message.slice(-500)})}
}"""%tuple(map(json.dumps,(pre,step,post)))
async def test():
 async with async_playwright() as pp:
    browser=await pp.chromium.launch(executable_path=args.chromium)
    async def route(req):
        url=urlsplit(req.request.url)
        if url.scheme!='https' or url.netloc!='offline.invalid' or url.query:
            return await req.abort()
        path=url.path[1:]
        if not path:return await req.fulfill(content_type='text/html',body='<!doctype html>')
        if path=='check.js':return await req.fulfill(content_type='text/javascript',body=harness)
        assert path in inventory,path
        mime='text/javascript' if path.endswith('.js') else 'application/wasm' if path.endswith('.wasm') else 'application/octet-stream'
        return await req.fulfill(body=assets[path], content_type=mime)
    page=await browser.new_page()
    page.on('console',lambda e:print(e.text[:550],flush=True))
    await page.route('**/*',route)
    await page.goto('https://offline.invalid/')
    res=await page.evaluate("""data=>new Promise(resolve=>{let w=new Worker('check.js');w.onmessage=({data})=>{if(data.row)console.log(JSON.stringify(data.row));else resolve(data)};w.onerror=e=>resolve({error:e.message});w.postMessage(data)})""",data)
    print(res,flush=True)
    await browser.close()
    assert res.get("ok")==True
    print('PASS exact 2/3 MiB codec limits and one-byte refusals, 5 native seals, each tip, entrant, retirement and final checkpoint. Altered certificate and changed balances rejected.')
asyncio.run(asyncio.wait_for(test(),timeout=360))
