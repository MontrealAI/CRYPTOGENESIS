'use strict'
// This module selects transports. Only the existing native worker may finalize.
const networkPin=new URLSearchParams(location.search).get('net')
const routes=(()=>{
 const bytes=new TextEncoder(),decode=b=>new TextDecoder('utf-8',{fatal:true}).decode(b)
 const ok=(v,msg='TEST route refused')=>{if(!v)throw Error(msg)}
 const cid=k=>typeof k==='string'&&/^bafkrei[a-z2-7]{52}$/.test(k)
 const integer=n=>Number.isSafeInteger(n)&&n>=1
 const binary=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0))
 const bases=(a,min=1)=>{
  ok(Array.isArray(a)&&a.length>=min&&a.length<=6&&new Set(a).size===a.length)
  for(const x of a)ok(endpoint(x)===x&&(x.startsWith('https:')||location.hostname==='127.0.0.1'))
  return a
 }
 async function request(url,limit=1048576,ms=6500,options={}){
  const res=await fetch(url,{...options,cache:'no-store',credentials:'omit',redirect:'error',
   referrerPolicy:'no-referrer',signal:AbortSignal.timeout(ms)})
  ok(res.ok,'Unavailable')
  const stream=res.body.getReader(),parts=[]
  let n=0
  for(;;){
   const {done,value}=await stream.read()
   if(done)break
   if((n+=value.length)>limit){await stream.cancel();throw Error('Object limit')}
   parts.push(value)
  }
  const buf=new Uint8Array(n)
  let i=0
  for(const b of parts){buf.set(b,i);i+=b.length}
  return buf
 }
 let trust,key,room,record,refresh,checked=0,gateway,lastProof='—',versionKey
 let active=0
 const queue=[],recent=new Map()
 let size=0,certified=[]
 async function readRaw(k,sources,peers=true){
  ok(cid(k))
  if(active>=6)await new Promise(resolve=>queue.push(resolve))
  else active++
  try{
   if(peers&&directPeer){
    const text=await directPeer.get(k).catch(()=>null)
    if(text&&await rawCID(bytes.encode(text))===k){
     const report=await directPeer?.report().catch(()=>null)
     lastProof=report?.selected.length===1?report.selected[0].path:'WebRTC'
     return text
    }
   }
   for(const base of sources){
    try{
     const b=await request(base+'/ipfs/'+k+'?format=raw')
     ok(await rawCID(b)===k)
     lastProof=base.startsWith('https:')?'HTTPS':'HTTP · loopback'
     return decode(b)
    }catch{}
   }
   throw Error('Proof unavailable')
  }finally{if(queue.length)queue.shift()();else active--}
 }
 async function signed(base){
  const response=JSON.parse(decode(await request(base+'/routes.json',16384,4000)))
  const d=response.body
  ok(await crypto.subtle.verify('Ed25519',key,binary(response.signature),bytes.encode(canon(d))))
  ok(d.schema==='join-routes-1'&&d.room===room&&d.chain===trust.session.pins.chain)
  ok(integer(d.version)&&d.version>=trust.minimum&&integer(d.issued)&&integer(d.expires))
  ok(d.issued<=Date.now()&&Date.now()<d.expires&&d.expires-d.issued<=21600000)
  ok(integer(d.height)&&cid(d.root))
  bases(d.gateways);bases(d.proofs);bases(d.signals,0)
  return d
 }
 async function prefix(m,h){
  ok(integer(h)&&m.seals.length>=h)
  return rawCID(bytes.encode(canon(prefixAt(m,h))))
 }
 async function discover(){
  const all=await Promise.all(trust.bootstrap.map(b=>signed(b).catch(()=>null)))
  const list=all.filter(Boolean).sort((a,b)=>b.version-a.version)
  const best=list[0]
  ok(best,'No current signed routes')
  const man=manifestOf(await readRaw(best.root,best.proofs,false))
  ok(man.seals.length===best.height&&await prefix(man,1)===trust.session.pins.cid)
  await navigator.locks.request(versionKey,async()=>{
   const prior=JSON.parse(localStorage.getItem(versionKey))
   for(const d of [...list,prior].filter(Boolean)){
    ok(d.version<=best.version&&(d.version!==best.version||canon(d)===canon(best)),'Version conflict')
    ok(d.height<=best.height&&await prefix(man,d.height)===d.root,'Checkpoint conflict')
   }
   ok(Date.now()<best.expires)
   localStorage.setItem(versionKey,canon(best))
   if(record&&canon(best.signals)!==canon(record.signals))disconnect()
   record=best;checked=Date.now()
  })
 }
 async function current(){
  if(!record||Date.now()>=Math.min(checked+30000,record.expires)||Date.now()<checked){
   refresh??=discover().finally(()=>{refresh=null})
   await refresh
  }
  ok(record.issued<=Date.now()&&Date.now()<record.expires&&localStorage.getItem(versionKey)===canon(record))
  return record
 }
 async function init(){
  ok(typeof networkPin==='string'&&/^[0-9a-f]{64}$/.test(networkPin),'Missing independent TEST pin')
  const buf=await request('/trust.json',16384)
  ok(await shaHex(buf)===networkPin,'TEST pin mismatch')
  trust=JSON.parse(decode(buf))
  ok(trust.schema==='join-trust-1'&&integer(trust.minimum)&&trust.session.purpose==='continuous-test')
  bases(trust.bootstrap,2)
  room=await shaHex(bytes.encode(canon(trust.session)))
  versionKey='join-routes-1:'+networkPin
  key=await crypto.subtle.importKey('raw',binary(trust.key),'Ed25519',false,['verify'])
  await current()
  controls()
 }
 async function proof(k){
  const d=await current()
  const txt=await readRaw(k,d.proofs)
  if(!recent.has(k)){
   recent.set(k,txt);size+=txt.length
   while(size>8*1024*1024||recent.size>64){
    const [id,raw]=recent.entries().next().value
    recent.delete(id);size-=raw.length
   }
  }
  return txt
 }
 // Called only after native worker success. Never serve downloads from staging.
 async function verified(root,m){
  const ids=new Set([...references(m),root])
  certified=[...recent.keys()].filter(id=>ids.has(id))
  await share()
 }
 async function share(){
  const peer=directPeer
  if(!peer)return
  for(const id of certified){
   const text=recent.get(id)
   if(text&&peer===directPeer)await peer.retainVerified(JSON.parse(text))
  }
 }
 async function checkRoot(m,historical=false){
  const d=await current()
  ok(await prefix(m,1)===trust.session.pins.cid)
  if(m.seals.length>=d.height)ok(await prefix(m,d.height)===d.root)
  else{
   ok(historical)
   const newer=manifestOf(await proof(d.root))
   ok(await prefix(newer,m.seals.length)===await prefix(m,m.seals.length))
  }
 }
 async function routeFetch(path,options={}){
  const d=await current()
  if(path==='/current')return Response.json({room})
  if(path==='/session/'+room)return new Response(canon(trust.session))
  if(path.startsWith('/ipfs/'))return new Response(await proof(path.slice(6).split('?')[0]))
  if(path==='/feed/'+room){
   const candidates=await Promise.all(d.gateways.map(async base=>{
    try{
     const f=JSON.parse(decode(await request(base+path,1048576,4500)))
     ok(Array.isArray(f.entries)&&f.entries[0].cid===trust.session.pins.cid&&
        f.entries[d.height-1].cid===d.root&&f.entries.every((e,i)=>
          e.chain===d.chain&&e.height===i+1&&cid(e.cid)))
     return {base,f}
    }catch{return null}
   }))
   const valid=candidates.filter(Boolean).sort((a,b)=>b.f.entries.length-a.f.entries.length||
    Number(health(b.f,Date.now())==='ready')-Number(health(a.f,Date.now())==='ready'))
   ok(valid.length)
   const {base,f}=valid[0]
   for(const other of valid)ok(other.f.entries.every((e,i)=>e.cid===f.entries[i].cid),'Conflicting feeds')
   f.until=Math.min(f.until,d.expires)
   gateway=health(f,Date.now())==='ready'?base:null
   return Response.json(f)
  }
  ok(path==='/submit/'+room&&options.method==='POST'&&gateway&&d.gateways.includes(gateway))
  // Never race or automatically resend a write. Pending ID is already durable.
  return new Response(await request(gateway+path,4096,16000,options))
 }
 function disconnect(){
  directPeer?.close();directPeer=null
  const toggle=document.getElementById('shareProofs')
  if(toggle)toggle.checked=false
 }
 function controls(){
  const box=document.getElementById('shareProofs'),info=document.getElementById('pathInfo')
  box.disabled=!record.signals.length||typeof RTCPeerConnection!=='function'
  box.onchange=async()=>{
   if(!box.checked)return disconnect()
   try{
    const d=await current()
    if(!box.checked||document.hidden)return disconnect()
    const p=directPeer=new Peers({pins:trust.session.pins,relays:d.signals,ice:trust.ice||[]},'observer')
    await share()
    await p.start()
    if(p===directPeer&&p.stats.noCandidates)disconnect()
   }catch{disconnect()}
  }
  window.addEventListener('pagehide',disconnect)
  document.addEventListener('visibilitychange',()=>{if(document.hidden)disconnect();checked=0})
  setInterval(()=>{
   if(Date.now()>=record.expires)disconnect()
   info.textContent='v'+record.version+' · '+lastProof+' · WebRTC ↓ '+(directPeer?.stats.chunkRx||0)+' B ↑ '+(directPeer?.stats.chunkTx||0)+' B'
  },750)
 }
 return {init,routeFetch,proof,verified,checkRoot,refresh:()=>{checked=0;return current()},
  status:()=>({version:record?.version,gateway,lastProof,room})}
})()
