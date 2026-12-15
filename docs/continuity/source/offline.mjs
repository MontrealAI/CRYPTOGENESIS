// Only the exact TEST v1 bytes. Never extract arbitrary ZIP entries or execute package code.
const expectedZip = /* ZIP */
const ranges = /* RANGES */
async function verify({proof, anchor}) {
  check(anchor.size===55537 && proof.size===expectedZip.length)
  const first=new Uint8Array(await anchor.arrayBuffer())
  check(shaHex(first)===pins.first)
  const raw=new Uint8Array(await proof.arrayBuffer())
  check(shaHex(raw)===expectedZip.digest)
  const bytes=name=>raw.subarray(...ranges[name])
  const text=name=>new TextDecoder('utf-8',{fatal:true}).decode(bytes(name))
  const manifest=JSON.parse(text('manifest.json'))
  check(manifest.schema==='sovereign.test.receipt.v1' && manifest.chain===pins.chain &&
    manifest.checkpoint_sha256===pins.first && manifest.terminal_sha256===pins.head &&
    manifest.tx===pins.before && manifest.height===4 && manifest.verifier==='SOVEREIGN-Verify-h7-v1.html')
  for(const name of Object.keys(ranges)){
    if(name!=='manifest.json')check(shaHex(bytes(name))===manifest.sha256[name])
  }
  postMessage({phase:'archive'})
  const read=name=>parseWire(name===1 ? new TextDecoder().decode(first) : text(name+'.json'))
  /* CHECK CERTIFICATES */
}
self.onmessage=async ({data})=>{
  try { postMessage(await verify(data)) }
  catch { postMessage({phase:'failed'}) }
}
