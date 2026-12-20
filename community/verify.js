// #283. TEST verifier with opt-in signed transfer submission. No wallet seeds, signer operations or runtime URLs from a NODE.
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
  // #184 accepts one public availability line. Never submit, persist or request a contact.
  function offerEditor(){
    const editor=el('offer')
    const flags=['cost','control','stay','privateCheck']
    const inputs=['role','fromUTC','toUTC',...flags].map(el)
    const line=el('offerLine')
    const notice=msg=>{el('offerNotice').textContent=msg}
    const choices=fr?['oui','non','?']:['yes','no','?']
    function clear(){
      el('draft').hidden=true
      line.value=''
      notice('')
    }
    function reset(){
      inputs.forEach(field=>{field.value=''})
      clear()
    }
    function utc(value){
      if(!/^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}$/.test(value)||value.startsWith('0000')) return null
      const date=new Date(value+'Z')
      return Number.isFinite(date.getTime())&&date.toISOString()===value+':00.000Z'?value+'Z':null
    }
    function format(){
      const role=el('role').value
      const start=utc(el('fromUTC').value),end=utc(el('toUTC').value)
      const answers=flags.map(k=>el(k).value)
      if(!['A','B','C','D','W1','W2','W3'].includes(role)||!start||!end||start>=end||
         !answers.every(value=>choices.includes(value))) return ''
      return [role,start+'/'+end,...answers].join(' | ')
    }
    function update(){
      clear()
      const start=utc(el('fromUTC').value),end=utc(el('toUTC').value)
      if(start&&end&&start>=end){
        notice(t('Choose an end later than the start.','La fin doit suivre le début.'))
        return
      }
      line.value=format()
      el('draft').hidden=!line.value
    }
    function select(){
      line.focus()
      line.select()
      line.setSelectionRange(0,line.value.length)
    }
    el('copyOffer').onclick=async()=>{
      const text=format()
      if(!text||text!==line.value) return clear()
      try{
        await navigator.clipboard.writeText(text)
        if(line.value===text) notice(t('Copied. Review before posting on GitHub.',
          'Ligne copiée. Relisez-la avant de la publier sur GitHub.'))
      }catch{
        if(line.value!==text) return
        select()
        notice(t('Select Copy on your device.','Choisissez Copier sur votre appareil.'))
      }
    }
    editor.oninput=editor.onchange=update
    line.onclick=select
    el('resetOffer').onclick=()=>{reset();el('role').focus()}
    window.addEventListener('pagehide',reset)
    reset()
    editor.hidden=false
  }
  const status=msg=>{el('status').textContent=msg}
  const C=/^bafkrei[a-z2-7]{52}$/
  const H=/^[a-f0-9]{64}$/
  const parts=['seals','receipts','checkpoints']
  const decode=buf=>new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(buf)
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
  // segments.py publishes [original, sidecar] pairs. The sidecar only
  // locates bytes. The historical header always commits to the original CID.
  async function sealBytes(original,hint,read){
    const unit=1048576
    const valid=k=>typeof k==='string'&&C.test(k)
    async function checked(key,max){
      need(valid(key))
      const b=await read(key,max)
      need(b instanceof Uint8Array&&b.length>0&&b.length<=max&&await cid(b)===key)
      return b
    }
    need(valid(original))
    if(hint===null) return checked(original,unit)
    const value=decode(await checked(hint,512))
    const {parts,schema,size}=JSON.parse(value)
    need(schema==='test-seal-parts-1'&&Number.isSafeInteger(size)&&size>unit&&size<=3*unit)
    need(Array.isArray(parts)&&parts.length===Math.ceil(size/unit)&&parts.every(valid))
    need(value===JSON.stringify({original,parts,schema,size}))
    const bytes=new Uint8Array(size)
    for(let i=0;i<parts.length;i++){
      const count=Math.min(unit,size-i*unit)
      const part=await checked(parts[i],count)
      need(part.length===count)
      bytes.set(part,i*unit)
    }
    need(await cid(bytes)===original)
    return bytes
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
  const expanded=profile=>JSON.parse(profile).genesis.validator_capacity==='valueless-bounded-validator-expansion-v2'
  function sealIndex(feed,profile,chunks){
    // Optional test-seal-parts-1 hints belong to this response only.
    // Validate against the anchored chain before fetching any sidecar.
    const index=new Map()
    if(!Object.hasOwn(feed,'sealParts')) return index
    const entries=feed.sealParts
    need(expanded(profile)&&Array.isArray(entries)&&entries.length>0&&entries.length<=chunks.length)
    const originals=new Set(chunks.map(c=>c.seals))
    const manifests=new Set()
    for(const pair of entries){
      need(Array.isArray(pair)&&pair.length===2)
      const [original,hint]=pair
      need(originals.has(original)&&!index.has(original))
      need(typeof hint==='string'&&C.test(hint)&&!originals.has(hint)&&!manifests.has(hint))
      index.set(original,hint)
      manifests.add(hint)
    }
    return index
  }
  async function recover(origin) {
    const p=PROFILE.pins
    const deadline=AbortSignal.timeout(90000)
    let remaining=MAX_HISTORY
    const get=async (path,limit)=>{
      need(remaining>0)
      const res=await fetch(origin+path,request(deadline))
      const data=await bounded(res,Math.min(remaining,limit))
      remaining-=data.length
      return data
    }
    const read=(key,limit)=>get('/ipfs/'+key+'?format=raw',limit)
    const block=async (k,limit=1048576)=>{
      need(typeof k==='string'&&C.test(k))
      const data=await read(k,limit)
      need(await cid(data)===k)
      return decode(data)
    }
    status(t('Connecting to an approved NODE…','Connexion à un NŒUD approuvé…'))
    const feed=JSON.parse(decode(await get('/feed/'+PROFILE.room,16384)))
    need(feed.schema==='node-native-feed-2'&&Array.isArray(feed.entries)&&feed.entries.length===1)
    const end=feed.entries[0]
    need(end.chain===p.chain&&Number.isSafeInteger(end.height)&&end.height>=1&&end.height<=128)
    let link=end.cid
    status(t('Checking the chain of content IDs…','Vérification des liens entre les blocs…'))
    const chunks=[]
    for(let h=end.height;h>0;h--){
      const value=await block(link,4096)
      const c=JSON.parse(value)
      need(c.schema==='node-native-chunk-1'&&c.height===h&&typeof c.profile==='string'&&C.test(c.profile))
      need(parts.every(k=>typeof c[k]==='string'&&C.test(c[k])))
      // Preserve the exact canonical chain links for a later local replay.
      const {schema,profile,height,previous,seals,receipts,checkpoints}=c
      need(value===JSON.stringify(canonical({schema,profile,height,previous,seals,receipts,checkpoints})))
      chunks[h-1]={...c,link}
      link=c.previous
    }
    need(link===null)
    await anchor(chunks)
    const payload={profile:await block(chunks[0].profile)}
    const hints=sealIndex(feed,payload.profile,chunks)
    for(const k of parts){
      payload[k]=[]
      for(const c of chunks){
        const key=c[k]
        payload[k].push(k==='seals'?decode(await sealBytes(key,hints.get(key)??null,read)):await block(key))
      }
    }
    const rows=await replay(payload,chunks)
    const last=rows.at(-1)
    need(end.tip===last.receipt.block_hash&&JSON.stringify(end.ids)===JSON.stringify(last.ids))
    await lock(()=>{
      floor(chunks)
      localStorage.setItem(key(),JSON.stringify({height:chunks.length,link:end.cid}))
    })
    return {payload,rows,chunks,origin}
  }
  const MAX_HISTORY=32*1024*1024
  const MAX_FILE=40*1024*1024
  const schema='sovereign-test-payment-history-1'
  async function anchor(chunks){
    const first=chunks[0]
    need(chunks.every(c=>c.profile===first.profile))
    const manifest={schema:'join-native-history-1',profile:first.profile}
    for(const k of parts) manifest[k]=[first[k]]
    need(await cid(raw(canonical(manifest)))===PROFILE.pins.cid)
    floor(chunks)
  }
  async function replay(payload,chunks){
    const p=PROFILE.pins
    const cp=JSON.parse(payload.checkpoints.at(-1))
    const latest={...p,height:chunks.length,tip:cp.statement.block_id,head:await sha(raw(canonical(cp)))}
    need(await sha(raw(canonical(JSON.parse(payload.checkpoints[0]))))===p.head)
    status(t('Verifying native certificates on this device…','Vérification des certificats natifs sur cet appareil…'))
    const rows=await run('recover',payload,latest)
    need(rows.length===chunks.length&&rows[0].receipt.block_hash===p.tip)
    need(rows.at(-1).receipt.block_hash===latest.tip)
    floor(chunks)
    return rows
  }
  // The file supplies no trust anchor, URLs, runtime, derived balances or verdict.
  // Rebuild the same links as the NODE and apply the local rollback floor without
  // letting an imported history replace the device's last verified NODE tip.
  async function readFile(file){
    need(file&&file.size>0&&file.size<=MAX_FILE)
    const value=decode(await file.arrayBuffer())
    const {schema:version,id,payload}=JSON.parse(value)
    need(version===schema&&typeof id==='string'&&H.test(id))
    const {profile,seals,receipts,checkpoints}=payload
    need(Array.isArray(seals)&&seals.length>0&&seals.length<=128)
    need(parts.every(k=>Array.isArray(payload[k])&&payload[k].length===seals.length))
    need(value===JSON.stringify({schema,id,payload:{profile,seals,receipts,checkpoints}}))
    let remaining=MAX_HISTORY
    async function object(s,limit=1048576){
      need(typeof s==='string'&&s.length>0&&s.length<=limit)
      const bytes=new TextEncoder().encode(s)
      remaining-=bytes.length
      need(bytes.length<=limit&&remaining>=0)
      return cid(bytes)
    }
    const profileCid=await object(profile)
    const sealLimit=expanded(profile)?3*1048576:1048576
    const chunks=[]
    let previous=null
    for(let i=0;i<seals.length;i++){
      const c={schema:'node-native-chunk-1',height:i+1,profile:profileCid,previous}
      for(const k of parts) c[k]=await object(payload[k][i],k==='seals'?sealLimit:1048576)
      previous=await cid(raw(canonical(c)))
      chunks.push({...c,link:previous})
    }
    await anchor(chunks)
    const rows=await replay(payload,chunks)
    return {id,payload,rows,chunks}
  }
  async function payment({payload,rows,chunks},id){
    need(H.test(id))
    floor(chunks)
    const proof=await run('receipt',payload,PROFILE.pins,id)
    const row=rows[proof.height-1]
    need(proof.id===id&&proof.tip===row.receipt.block_hash&&row.ids.includes(id))
    need(row.settlements[row.ids.indexOf(id)]===proof.settlement&&proof.signed===row.certificate.length)
    need(Number.isSafeInteger(proof.amount)&&Number.isSafeInteger(proof.fee))
    floor(chunks)
    return proof
  }
  // Private TEST build only. Native submission.py accepts a canonical signed
  // envelope, never a wallet. A queue acknowledgement establishes no finality.
  async function prepareTransfer(wire,history){
    need(PROFILE.submission==='founder-test-1'&&history.origin&&PROFILE.origins.includes(history.origin))
    need(typeof wire==='string'&&wire.length<=131072&&/^[ -~]+$/.test(wire))
    const item=JSON.parse(wire)
    const fields=(obj,list)=>need(obj&&Object.getPrototypeOf(obj)===Object.prototype&&
      Object.keys(obj).sort().join(' ')===list&&Object.keys(obj).length===(list?list.split(' ').length:0))
    fields(item,'approvals body proof signatures')
    fields(item.approvals,'')
    fields(item.proof,'')
    fields(item.signatures,'ml-dsa-65 slh-dsa-sha2-128f')
    for(const [key,size] of [['ml-dsa-65',3309],['slh-dsa-sha2-128f',17088]]){
      const sig=item.signatures[key]
      need(typeof sig==='string'&&sig.length===size/3*4&&/^[A-Za-z0-9+/]+$/.test(sig))
    }
    const {body}=item
    fields(body,'actor chain_id kind nonce payload policy_version protocol valid_until')
    fields(body.payload,'amount fee to')
    need(wire===JSON.stringify(canonical(item)))
    const {actor,chain_id,kind,nonce,payload,policy_version,protocol,valid_until}=body
    const {amount,fee,to}=payload
    const account=s=>typeof s==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.test(s)
    need(account(actor)&&account(to)&&actor!==to&&kind==='transfer'&&protocol===1)
    need(typeof chain_id==='string'&&/^[a-f0-9]{96}:[a-f0-9]{96}$/.test(chain_id)&&chain_id===PROFILE.pins.chain)
    const genesis=JSON.parse(history.payload.profile).genesis
    need(genesis.native_asset.symbol==='TEST'&&genesis.native_asset.decimals===0&&fee===9&&genesis.native_fees.transfer===fee)
    need([nonce,policy_version,valid_until,amount,amount+fee].every(Number.isSafeInteger))
    need(nonce>=0&&policy_version>=0&&amount>0&&valid_until>history.rows.length&&valid_until<=history.rows.length+100000)
    const {accounts}=history.rows.at(-1)
    need(Object.hasOwn(accounts,actor)&&Object.hasOwn(accounts,to))
    const [balance,next]=accounts[actor]
    need(Number.isSafeInteger(balance)&&balance>=amount+fee&&next===nonce)
    const id=await sha(new TextEncoder().encode(wire))
    floor(history.chunks)
    return Object.freeze({id,wire,actor,to,amount,fee,valid_until})
  }
  async function recordedTransfer(history,draft){
    const hits=history.rows.flatMap(row=>row.ids).filter(id=>id===draft.id)
    if(!hits.length) return null
    need(hits.length===1)
    const proof=await payment(history,draft.id)
    need(proof.sender===draft.actor&&proof.to===draft.to&&proof.amount===draft.amount&&proof.fee===draft.fee)
    return {state:'finalized',history,proof}
  }
  async function submitTransfer(draft,history,index){
    // Review fixes the immutable signed bytes. Before each attempted send,
    // recheck the selected route's certified history using the native worker.
    need((await prepareTransfer(draft.wire,history)).id===draft.id)
    const origin=PROFILE.origins[index]
    need(new URL(origin).protocol==='https:'&&new URL(origin).origin===origin)
    const current=await recover(origin)
    need(current.origin===origin&&current.rows.length>=history.rows.length)
    // Check inclusion first: an already-certified payment advances the nonce.
    const included=await recordedTransfer(current,draft)
    if(included) return included
    need((await prepareTransfer(draft.wire,current)).id===draft.id)
    const response=await fetch(origin+'/v1/transactions',{
      ...request(AbortSignal.timeout(12000)),method:'POST',body:draft.wire,
      headers:{'Content-Type':'application/json'}
    })
    // Response status/body is not finality and is never used as a verdict.
    await response.body?.cancel().catch(()=>{})
    return null
  }
  async function reconcileTransfer(draft){
    // Negative evidence is complete only when every approved route replays
    // successfully, and none contains the transfer ID. A receipt that the
    // native worker cannot verify is unknown, not an absent payment.
    let absent=0
    for(const origin of PROFILE.origins){
      try{
        const history=await recover(origin)
        const included=await recordedTransfer(history,draft)
        if(included) return included
        absent++
      }catch{} // Try another approved route without treating refusal as absence.
    }
    return {state:absent>0&&absent===PROFILE.origins.length?'pending':'unknown'}
  }
  function transferPanel(){
    let draft=null,attempt=0
    const info=msg=>{el('transferStatus').textContent=msg}
    const controls=(send,check)=>{
      el('send').hidden=!send
      el('checkTransfer').hidden=!check
    }
    const ready=()=>verified?.origin&&PROFILE.submission==='founder-test-1'
    el('signed').onchange=async()=>{
      if(!ready()||el('watch').disabled) return
      const file=el('signed').files[0]
      el('signed').value=''
      if(!file) return
      busy(true)
      controls(false,false)
      attempt=0
      draft=null
      el('summary').textContent=''
      try{
        need(file.size>0&&file.size<=131072)
        draft=await prepareTransfer(decode(await file.arrayBuffer()),verified)
        const {actor,to,amount,fee,id,valid_until}=draft
        el('summary').textContent=actor+' → '+to+' · '+amount+' TEST · '+t('Fee ','Frais ')+fee+
          ' TEST · '+t('Valid through block ','Valide jusqu’au bloc ')+valid_until+' · '+id
        info(t('Check the details before sending. Signatures are checked by the network.',
          'Vérifiez les détails avant l’envoi. Le réseau vérifiera les signatures.'))
        el('send').textContent=t('Send TEST','Envoyer les TEST')
        controls(true,false)
      }catch{info(t('Transfer unavailable. Check the file and refresh NODE history.',
        'Virement indisponible. Vérifiez le fichier et actualisez l’historique des NŒUDS.'))}
      finally{busy(false)}
    }
    async function act(send){
      if(!draft||el('watch').disabled) return
      busy(true)
      controls(false,false)
      try{
        info(t('Checking certified history…','Vérification de l’historique certifié…'))
        let result
        if(send&&ready()){
          try{result=await submitTransfer(draft,verified,attempt++%PROFILE.origins.length)}catch{}
        }
        if(!result) result=await reconcileTransfer(draft)
        if(result.state==='finalized'){
          await refresh(null,false,result)
          if(!verified) throw Error('Display unavailable')
          info(t('Finalized on this device at block ','Finalité vérifiée sur cet appareil au bloc ')+result.proof.height)
          draft=null
          return
        }
        info(result.state==='pending'?t('Pending verification. No proof of inclusion yet. Admission unknown.',
          'En attente de vérification. Aucune preuve d’inclusion. Admission inconnue.'):
          t('Status unknown. Complete verified evidence is unavailable.','État inconnu. Les preuves vérifiées sont incomplètes.'))
      }catch{info(t('Verification unavailable.','Vérification indisponible.'))}
      finally{
        el('send').textContent=t('Retry same payment','Réessayer le même paiement')
        controls(!!draft&&ready()&&attempt<PROFILE.origins.length,!!draft)
        busy(false)
      }
    }
    el('send').onclick=()=>act(true)
    el('checkTransfer').onclick=()=>act(false)
    el('transfer').hidden=false
  }
  // The optional device copy holds one encrypted receipt for this first manifest.
  // Nothing here can authorize a transaction or supply a trusted height.
  const deviceKey=()=> 'test-receipt-v1:'+PROFILE.pins.cid
  function storage(action,record){
    return new Promise((resolve,reject)=>{
      let blocked=false
      const request=indexedDB.open('sovereign-test-receipts',1)
      request.onupgradeneeded=()=>request.result.createObjectStore('receipts')
      request.onerror=request.onblocked=()=>{blocked=true;reject(Error('Storage unavailable'))}
      request.onsuccess=()=>{
        const db=request.result
        if(blocked){db.close();return}
        try{
          const tx=db.transaction('receipts',action==='get'?'readonly':'readwrite')
          const records=tx.objectStore('receipts')
          const op=action==='get'?records.get(deviceKey()):
            action==='add'?records.add(record,deviceKey()):records.delete(deviceKey())
          tx.oncomplete=()=>resolve(op.result)
          tx.onabort=()=>reject(Error('Storage refused'))
        }catch(e){reject(e)}finally{db.close()}
      }
    })
  }
  async function receiptKey(salt,use){
    const input=el('phrase')
    const bytes=new TextEncoder().encode(input.value)
    input.value=''
    try{
      const secret=await crypto.subtle.importKey('raw',bytes,'PBKDF2',false,['deriveKey'])
      return await crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',iterations:600000,salt},
        secret,{name:'AES-GCM',length:256},false,[use])
    }finally{bytes.fill(0)}
  }
  const cipher=iv=>({name:'AES-GCM',iv,additionalData:raw(deviceKey())})
  async function openCopy(){
    const {salt,iv,data}=await storage('get')
    need(salt instanceof Uint8Array&&salt.length===16&&iv instanceof Uint8Array&&iv.length===12)
    need(data instanceof ArrayBuffer&&data.byteLength>16&&data.byteLength<=MAX_FILE+16)
    const bytes=await crypto.subtle.decrypt(cipher(iv),await receiptKey(salt,'decrypt'),data)
    // A local file must pass all the same content, certificate, rollback and receipt checks.
    return readFile(new Blob([bytes]))
  }
  function deviceStatus(msg){el('deviceStatus').textContent=msg}
  async function device(action){
    if(el('watch').disabled) return
    if(action==='forget'){
      el('phrase').value=''
      if(!confirm(t('Delete the saved receipt from this browser?', 'Supprimer le reçu conservé dans ce navigateur ?'))) return
    }else if(el('phrase').value.trim().length<16){
      deviceStatus(t('Enter at least 16 characters.','Saisissez au moins 16 caractères.'))
      el('phrase').focus()
      return
    }
    if(action==='reopen') return refresh(null,true)
    busy(true)
    try{
      if(action==='forget'){
        await storage('delete')
        deviceStatus(t('Saved copy deleted. Open results and exported files are unchanged.',
          'Copie supprimée. Les résultats affichés et les fichiers exportés restent intacts.'))
      }else{
        need(verified&&bundle)
        deviceStatus(t('Encrypting on this device…','Chiffrement sur cet appareil…'))
        const salt=crypto.getRandomValues(new Uint8Array(16))
        const iv=crypto.getRandomValues(new Uint8Array(12))
        const data=await crypto.subtle.encrypt(cipher(iv),await receiptKey(salt,'encrypt'),await bundle.arrayBuffer())
        // add, never put. A different tab or a mistaken click cannot overwrite the existing copy.
        await lock(()=>{floor(verified.chunks);return storage('add',{salt,iv,data})})
        deviceStatus(t('Encrypted copy saved. Keep an independent file.',
          'Copie chiffrée conservée. Gardez aussi un fichier distinct.'))
      }
    }catch{
      deviceStatus(action==='forget'?t('Deletion unconfirmed.','Suppression non confirmée.'):
        t('Could not save. Check storage or delete the earlier copy first.',
          'Enregistrement impossible. Vérifiez le stockage ou supprimez d’abord la copie précédente.'))
    }finally{el('phrase').value='';busy(false)}
  }
  let bundle=null
  let verified=null
  let download=null
  function clearPayment(){
    if(download) URL.revokeObjectURL(download)
    download=null
    bundle=null
    el('remember').hidden=true
    el('save').removeAttribute('href')
    el('portable').hidden=true
    el('result').textContent=''
    el('balances').replaceChildren()
  }
  function showPayment(proof){
    const {id,height,sender,to,amount,fee}=proof
    const {rows,payload}=verified
    el('result').textContent=t('Verified payment','Paiement vérifié')+' · '+t('Block ','Bloc ')+height+
      ' · '+amount+' TEST · '+t('Fee ','Frais ')+fee+' TEST · '+sender+' → '+to
    // These are balances at the end of each block, regardless of transaction order.
    for(const h of new Set([height,rows.length])){
      for(const account of new Set([sender,to])){
        const state=rows[h-1].accounts[account]
        if(!Array.isArray(state)||!Number.isSafeInteger(state[0])||!Number.isSafeInteger(state[1])) continue
        const title=document.createElement('dt')
        title.textContent=t('After block ','Après le bloc ')+h+' · '+account
        const value=document.createElement('dd')
        value.textContent=state[0]+' TEST · nonce '+state[1]
        el('balances').append(title,value)
      }
    }
    bundle=new Blob([JSON.stringify({schema,id,payload})],{type:'application/json'})
    if(bundle.size<=MAX_FILE){
      download=URL.createObjectURL(bundle)
      el('save').href=download
      el('save').download='SOVEREIGN-TEST-'+id.slice(0,12)+'.json'
      el('portable').hidden=false
      el('remember').hidden=false
    }
  }
  // Browse only the independently replayed prefix. The height selector never
  // changes the verified tip, rollback floor or payment history.
  function clearExplorer(){
    el('explorer').hidden=true
    for(const key of ['blocks','events','blockStats','blockHash']) el(key).replaceChildren()
  }
  function inspectBlock(){
    const {rows,payload}=verified
    const i=Number(el('blocks').value)-1
    const row=rows[i]
    const before=i?rows[i-1].validators:Object.keys(JSON.parse(payload.profile).genesis.validators)
    const txs=JSON.parse(payload.seals[i]).native_block.body.transactions
    need(Array.isArray(txs)&&txs.length===row.ids.length&&row.ids.every(id=>typeof id==='string'&&H.test(id)))
    el('blockStats').textContent=t('Block ','Bloc ')+(i+1)+' · '+row.certificate.length+' / '+before.length+
      ' signatures · '+row.validators.length+t(' seats after block',' sièges après le bloc')
    el('blockHash').textContent=row.receipt.block_hash
    const events=el('events')
    events.replaceChildren()
    if(!txs.length) events.textContent=t('No transactions in this block.','Aucune transaction dans ce bloc.')
    for(const [n,id] of row.ids.entries()){
      const item=document.createElement('li')
      const kind=txs[n].body.kind
      const family=new Map([
        ['transfer',t('Payment','Paiement')],
        ['sponsor_account',t('Sponsored account','Compte parrainé')],
        ['add_validator',t('Validator admission','Admission d’un validateur')],
        ['retire_validator',t('Validator withdrawal','Retrait d’un validateur')],
        ['replace_validator',t('Validator replacement','Remplacement d’un validateur')]
      ])
      const label=document.createElement('span')
      label.textContent=family.get(kind)??t('Native transaction','Transaction native')
      const code=document.createElement('code')
      code.textContent=id
      item.append(label,code)
      if(kind==='transfer'){
        const choose=document.createElement('button')
        choose.type='button'
        choose.textContent=t('Check this payment','Vérifier ce paiement')
        choose.setAttribute('aria-label',choose.textContent+' · '+id.slice(0,12))
        choose.onclick=async()=>{
          if(!verified||el('receipt').disabled) return
          el('tx').value=id
          await receipt()
          el('result').focus()
        }
        item.append(choose)
      }
      events.append(item)
    }
  }
  function explore(){
    clearExplorer()
    const list=el('blocks')
    for(let i=verified.rows.length;i>0;i--){
      const entry=document.createElement('option')
      entry.value=String(i)
      entry.textContent=t('Block ','Bloc ')+i
      list.append(entry)
    }
    list.onchange=inspectBlock
    inspectBlock()
    el('explorer').hidden=false
  }
  function busy(value){
    for(const id of ['signed','send','checkTransfer','watch','file','tx','receipt','blocks','remember','reopen','forget','phrase']) el(id).disabled=value
    el('signed').disabled=value||!verified?.origin
    for(const button of el('events').querySelectorAll('button')) button.disabled=value
  }
  async function refresh(file=null,saved=false,confirmed=null){
    if(!confirmed&&el('watch').disabled) return
    busy(true)
    deviceStatus('')
    if(!saved) el('phrase').value=''
    clearPayment()
    el('tx').value=''
    el('record').hidden=true
    clearExplorer()
    for(const id of ['height','source','votes','seats','tip']) el(id).textContent=''
    el('lookup').hidden=true
    verified=null
    status(t('Checking native certificates and receipts…','Vérification des certificats et des reçus natifs…'))
    try{
      let proof
      if(confirmed){
        verified=confirmed.history
        proof=confirmed.proof
        floor(verified.chunks)
      }else if(file||saved){
        const candidate=saved?await openCopy():await readFile(file)
        proof=await payment(candidate,candidate.id)
        verified=candidate
      }else{
        for(const url of PROFILE.origins){
          try {verified=await recover(url);break} catch {}
        }
      }
      need(verified)
      const {rows,origin}=verified
      const row=rows.at(-1)
      el('source').textContent=origin?new URL(origin).host:saved?t('Saved copy','Copie conservée'):t('Local file','Fichier local')
      el('height').textContent=String(rows.length)
      el('tip').textContent=row.receipt.block_hash
      const before=rows.at(-2)?.validators ?? Object.keys(JSON.parse(verified.payload.profile).genesis.validators)
      el('votes').textContent=row.certificate.length+' / '+before.length
      el('seats').textContent=String(row.validators.length)
      explore()
      if(proof){
        el('tx').value=proof.id
        showPayment(proof)
      }
      el('record').hidden=false
      el('lookup').hidden=false
      status(t('Certified history verified on this device. Current network activity is unknown.',
        'Historique certifié vérifié sur cet appareil. Activité actuelle inconnue.'))
    }catch{
      verified=null
      clearExplorer()
      clearPayment()
      status(saved?t('Saved receipt unverified. Check the passphrase, copy and verified height.',
        'Reçu conservé non vérifié. Vérifiez la phrase secrète, la copie et la hauteur vérifiée.'):file?t('File unverified. Check the file and network, or refresh NODE history if this copy is older.',
        'Fichier non vérifié. Vérifiez le fichier et le réseau, ou actualisez l’historique des NŒUDS si cette copie est ancienne.'):
        t('No verified history available. Check the approved NODEs and try again.',
        'Aucun historique vérifié. Vérifiez les NŒUDS approuvés et réessayez.'))
    }finally{el('phrase').value='';busy(false)}
  }
  async function receipt(){
    if(!verified||el('receipt').disabled) return
    const id=el('tx').value.trim()
    busy(true)
    clearPayment()
    el('result').textContent=t('Verifying locally…','Vérification locale…')
    try{
      showPayment(await payment(verified,id))
    }catch{
      clearPayment()
      el('result').textContent=t('Payment unconfirmed in this history.','Paiement non confirmé dans cet historique.')
    }finally{busy(false)}
  }
  if(PROFILE&&PROFILE.mode==='certified-history'&&PROFILE.pins.height===1&&
    PROFILE.origins.length>=2&&PROFILE.origins.length<=4&&H.test(PROFILE.room)&&
    C.test(PROFILE.pins.cid)&&H.test(PROFILE.pins.head)&&new Set(PROFILE.origins).size===PROFILE.origins.length&&
    PROFILE.origins.every(s=>new URL(s).protocol==='https:'&&new URL(s).origin===s)&&
    isSecureContext&&navigator.locks){
    if(PROFILE.submission==='founder-test-1') transferPanel()
    el('watch').hidden=false
    el('watch').onclick=()=>refresh()
    el('open').hidden=false
    el('file').onchange=()=>{
      const file=el('file').files[0]
      el('file').value=''
      if(file) refresh(file)
    }
    try{
      if(window.indexedDB&&crypto.subtle){
        el('device').hidden=false
        for(const id of ['remember','reopen','forget']) el(id).onclick=()=>device(id)
        window.addEventListener('pagehide',()=>{el('phrase').value=''})
      }
    }catch{} // File verification stays available if storage is restricted.
    el('receipt').onclick=receipt
    el('tx').oninput=clearPayment
    status(t('Ready to check certified history. Payments are closed.',
      'Prêt à vérifier l’historique certifié. Paiements fermés.'))
  }else if(PROFILE){
    status(t('History verification is unavailable here. Use a supported browser on the approved HTTPS site.',
      'Vérification indisponible. Utilisez un navigateur compatible sur le site HTTPS approuvé.'))
  }
  offerEditor()
}
