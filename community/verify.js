// #283. Read-only TEST verifier. No wallet seeds, signer operations or runtime URLs from a NODE.
// The enclosing page pins this script. Use the validator distribution’s read-only worker with the original #190 core.
'use strict'
const INVENTORY = {
  "core.zip": [
    2577052,
    "4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380"
  ],
  "field.py": [
    3097,
    "7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19"
  ],
  "port.py": [
    15149,
    "8a1d9912ee09ea0e77855c14f022111a3a4e55d2a411f50af0e143c0f5625f8a"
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
const hex = bytes => Array.from(new Uint8Array(bytes), b=>b.toString(16).padStart(2,'0')).join('')
const sha = async bytes => hex(await crypto.subtle.digest('SHA-256',bytes))
const need = ok => { if (!ok) throw Error('Evidence unavailable') }
async function bounded(response,limit) {
  need(response.status===200 && !response.redirected && response.body)
  const reader=response.body.getReader(), chunks=[]
  let n=0
  try {
    while(true) {
      const {done,value}=await reader.read()
      if (done) break
      n+=value.byteLength
      need(n<=limit)
      chunks.push(value)
    }
    need(n>0)
    return new Uint8Array(await new Blob(chunks).arrayBuffer())
  } finally { await reader.cancel().catch(()=>{}) }
}
const request = signal => ({cache:'no-store',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',signal})
async function verifyWorker(data) {
  need(Array.isArray(data) && ((data.length===4 && data[0]==='receipt') || (data.length===3 && data[0]==='recover')))
  const base=new URL('.',location.href)
  const files=new Map()
  const signal=AbortSignal.timeout(90000)
  for(const [path,[size,pin]] of Object.entries(INVENTORY)){
    const res=await fetch(new URL('runtime/'+path,base),request(signal))
    const bytes=await bounded(res,size)
    need(bytes.length===size && await sha(bytes)===pin)
    files.set(new URL(path,base).href,bytes)
  }
  function local(path){
    const key=new URL(typeof path==='string'?path:path.href||path.url,base)
    need(files.has(key.href))
    return files.get(key.href)
  }
  const original=self.importScripts.bind(self)
  self.importScripts=(...names)=>{
    for(const path of names) {
      const url=URL.createObjectURL(new Blob([local(path)],{type:'text/javascript'}))
      try{original(url)}finally{URL.revokeObjectURL(url)}
    }
  }
  self.fetch=async path=>new Response(local(path),{headers:{
    'Content-Type':String(path).endsWith('.wasm')?'application/wasm':'application/octet-stream'}})
  self.importScripts('worker.js')
  const native=self.onmessage
  self.onmessage=()=>self.close()
  await native({data})
}
if (typeof document==='undefined') {
  self.onmessage=({data})=>{
    self.onmessage=()=>self.close()
    verifyWorker(data).catch(()=>{self.postMessage({error:true});self.close()})
  }
} else {
  // Replacing this null requires a reviewed build with a trust anchor, origin list,
  // room and real verifier inventory. No query string, browser setting or remote override.
  const PROFILE = null
  const el=id=>document.getElementById(id)
  const fr=document.documentElement.lang==='fr'
  const t=(en,frText)=>fr?frText:en
  const status=msg=>{el('status').textContent=msg}
  const C=/^bafkrei[a-z2-7]{52}$/
  const H=/^[a-f0-9]{64}$/
  const parts=['seals','receipts','checkpoints']
  const decode=buf=>new TextDecoder('utf-8',{fatal:true}).decode(buf)
  const raw=value=>new TextEncoder().encode(JSON.stringify(value))
  const canonical=o=>Array.isArray(o)?o.map(canonical):o&&typeof o==='object'?
    Object.fromEntries(Object.keys(o).sort().map(key=>[key,canonical(o[key])])):o
  async function cid(bytes) {
    const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
    const alphabet='abcdefghijklmnopqrstuvwxyz234567'
    let name='b', buffer=0,bits=0
    for(const byte of [1,85,18,32,...hash]){
      buffer=(buffer<<8)|byte
      bits+=8
      while(bits>=5) name+=alphabet[(buffer>>>(bits-=5))&31]
    }
    return bits ? name+alphabet[(buffer<<(5-bits))&31] : name
  }
  function run(...data){
    return new Promise((resolve,reject)=>{
      const w=new Worker('verify.js')
      const fail=()=>{clearTimeout(timer);w.terminate();reject(Error('Worker refused'))}
      const timer=setTimeout(fail,180000)
      w.onerror=fail
      w.onmessageerror=fail
      w.onmessage=({data:reply})=>{
        if(reply.error || !reply.result) return fail()
        clearTimeout(timer)
        w.terminate()
        resolve(reply.result)
      }
      w.postMessage(data)
    })
  }
  const lock=fn=>navigator.locks.request('sovereign-reader:'+PROFILE.pins.cid,fn)
  const key=()=> 'sovereign-reader-v1:'+PROFILE.pins.cid
  function floor(chunks){
    const item=localStorage.getItem(key())
    if(item===null) return
    const {height,link}=JSON.parse(item)
    need(Number.isSafeInteger(height)&&height>=1&&C.test(link)&&chunks[height-1]?.link===link)
  }
  async function recover(origin) {
    const p=PROFILE.pins
    const deadline=AbortSignal.timeout(90000)
    let remaining=32*1024*1024
    const get=async (path,limit)=>{
      need(remaining>0)
      const res=await fetch(origin+path,request(deadline))
      const data=await bounded(res,Math.min(remaining,limit))
      remaining-=data.length
      return data
    }
    const block=async (k,limit=1048576)=>{
      need(typeof k==='string'&&C.test(k))
      const data=await get('/ipfs/'+k+'?format=raw',limit)
      need(await cid(data)===k)
      return decode(data)
    }
    const feed=JSON.parse(decode(await get('/feed/'+PROFILE.room,16384)))
    need(feed.schema==='node-native-feed-2'&&Array.isArray(feed.entries)&&feed.entries.length===1)
    const end=feed.entries[0]
    need(end.chain===p.chain&&Number.isSafeInteger(end.height)&&end.height>=1&&end.height<=128)
    let link=end.cid
    const chunks=[]
    for(let h=end.height;h>0;h--){
      const c=JSON.parse(await block(link,4096))
      need(c.schema==='node-native-chunk-1'&&c.height===h&&C.test(c.profile))
      need(parts.every(k=>typeof c[k]==='string'&&C.test(c[k])))
      chunks[h-1]={...c,link}
      link=c.previous
    }
    const first=chunks[0]
    need(link===null&&chunks.every(c=>c.profile===first.profile))
    const manifest={schema:'join-native-history-1',profile:first.profile}
    for(const k of parts) manifest[k]=[first[k]]
    need(await cid(raw(canonical(manifest)))===p.cid)
    floor(chunks)
    const payload={profile:await block(first.profile)}
    for(const k of parts){
      payload[k]=[]
      for(const c of chunks) payload[k].push(await block(c[k]))
    }
    const cp=JSON.parse(payload.checkpoints.at(-1))
    const latest={...p,height:chunks.length,tip:cp.statement.block_id,head:await sha(raw(canonical(cp)))}
    need(await sha(raw(canonical(JSON.parse(payload.checkpoints[0]))))===p.head)
    const rows=await run('recover',payload,latest)
    need(rows.length===chunks.length&&rows[0].receipt.block_hash===p.tip)
    const last=rows.at(-1)
    need(last.receipt.block_hash===latest.tip&&end.tip===latest.tip)
    need(JSON.stringify(end.ids)===JSON.stringify(last.ids))
    await lock(()=>{
      floor(chunks)
      localStorage.setItem(key(),JSON.stringify({height:chunks.length,link:end.cid}))
    })
    return {payload,rows,chunks,origin}
  }
  let verified=null
  async function refresh(){
    if(el('watch').disabled || el('receipt').disabled) return
    el('watch').disabled=true
    el('record').hidden=true
    el('lookup').hidden=true
    el('result').textContent=''
    verified=null
    status(t('Checking native certificates and receipts…','Vérification des certificats et des reçus natifs…'))
    try{
      for(const url of PROFILE.origins){
        try {verified=await recover(url);break} catch {}
      }
      need(verified)
      const {rows,origin}=verified
      const row=rows.at(-1)
      el('source').textContent=new URL(origin).host
      el('height').textContent=String(rows.length)
      el('tip').textContent=row.receipt.block_hash
      const before=rows.at(-2)?.validators ?? Object.keys(JSON.parse(verified.payload.profile).genesis.validators)
      el('votes').textContent=row.certificate.length+' / '+before.length
      el('seats').textContent=String(row.validators.length)
      el('record').hidden=false
      el('lookup').hidden=false
      status(t('Certified history verified on this device. Current network activity is unknown.',
        'Historique certifié vérifié sur cet appareil. Activité actuelle inconnue.'))
    }catch{
      status(t('No verified history available. Check the approved NODEs and try again.',
        'Aucun historique vérifié. Vérifiez les NŒUDS approuvés et réessayez.'))
    }finally{el('watch').disabled=false}
  }
  async function receipt(){
    if(!verified||el('receipt').disabled) return
    const id=el('tx').value.trim()
    el('receipt').disabled=true
    el('tx').disabled=true
    el('result').textContent=t('Verifying locally…','Vérification locale…')
    try{
      need(H.test(id))
      floor(verified.chunks)
      const proof=await run('receipt',verified.payload,PROFILE.pins,id)
      const row=verified.rows[proof.height-1]
      need(proof.id===id&&proof.tip===row.receipt.block_hash&&row.ids.includes(id))
      need(row.settlements[row.ids.indexOf(id)]===proof.settlement&&Number.isSafeInteger(proof.amount)&&Number.isSafeInteger(proof.fee))
      floor(verified.chunks)
      el('result').textContent=t('Verified payment','Paiement vérifié')+' · '+t('Block ','Bloc ')+proof.height+
        ' · '+proof.amount+' TEST · '+t('Fee ','Frais ')+proof.fee+' TEST · '+proof.sender+' → '+proof.to
    }catch{
      el('result').textContent=t('Payment unconfirmed in this history.','Paiement non confirmé dans cet historique.')
    }finally{el('receipt').disabled=false;el('tx').disabled=false}
  }
  if(PROFILE&&PROFILE.mode==='certified-history'&&PROFILE.pins.height===1&&
    PROFILE.origins.length>=2&&PROFILE.origins.length<=4&&H.test(PROFILE.room)&&
    C.test(PROFILE.pins.cid)&&H.test(PROFILE.pins.head)&&new Set(PROFILE.origins).size===PROFILE.origins.length&&
    PROFILE.origins.every(s=>new URL(s).protocol==='https:'&&new URL(s).origin===s)&&
    isSecureContext&&navigator.locks){
    el('watch').hidden=false
    el('watch').onclick=refresh
    el('receipt').onclick=receipt
    el('tx').oninput=()=>{el('result').textContent=''}
    status(t('Ready to check certified history. Payments are closed.',
      'Prêt à vérifier l’historique certifié. Paiements fermés.'))
  }
}
