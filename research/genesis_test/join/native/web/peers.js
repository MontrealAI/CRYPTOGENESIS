'use strict'
// Optional, anonymous transport identities only. Native PQ authorization is unchanged.
const limitBytes=8*1024*1024, maxPeers=3, partSize=10000
const to64=b=>btoa(String.fromCharCode(...new Uint8Array(b)))
const from64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
const digestPattern=/^bafkrei[a-z2-7]{52}$/
const auth={name:'ECDSA',namedCurve:'P-256'},signAlgorithm={name:'ECDSA',hash:'SHA-256'}
class Peers{
 constructor(settings,kind){
   this.cfg=settings;this.kind=kind;this.chain=settings.pins?.chain||settings.chain
   this.links=new Map();this.blocks=new Map();this.bytes=0;this.requests=new Map()
   this.stats={chunkRx:0,chunkTx:0,packetsTx:0,packetsRx:0,failed:0}
   this.buses=new Set();this.closed=false;this.counter=0
 }
 async start(){
   if(typeof RTCPeerConnection!=='function'||!crypto.subtle)return
   // A browser may expose WebRTC but be unable to gather a usable candidate.
   // Do not occupy other peers' limited slots in that case.
   const probe=new RTCPeerConnection({iceServers:(this.cfg.ice||[]).slice(0,3).map(urls=>({urls}))})
   try{
     probe.createDataChannel('probe')
     const available=new Promise(resolve=>{probe.onicecandidate=e=>resolve(!!e.candidate)})
     await probe.setLocalDescription(await probe.createOffer())
     if(!await Promise.race([available,delay(4500).then(()=>false)])){
       this.stats.noCandidates=true
       return
     }
   }finally{probe.close()}
   if(this.closed)return
   const keys=await crypto.subtle.generateKey(auth,false,['sign','verify'])
   this.sign=async data=>to64(await crypto.subtle.sign(signAlgorithm,keys.privateKey,enc.encode(canon(data))))
   const pub=to64(await crypto.subtle.exportKey('raw',keys.publicKey))
   this.id=await shaHex(enc.encode(pub))
   this.identity={pub,kind:this.kind,chain:this.chain,version:1}
   if(this.closed)return
   this.signal=new Bus(this.cfg.relays,this.chain,['signal'],(_,msg)=>{
     if(++this.counter<=48)this.receive(msg).catch(()=>this.stats.failed++)
   })
   const hello=()=>{
     this.counter=0
     if(this.links.size<maxPeers)this.announce('hello','',null).catch(()=>{})
   }
   await this.signal.connected()
   if(this.closed)return
   hello();this.timer=setInterval(hello,8000)
 }
 async announce(type,to,payload){
   const data={...this.identity,type,to,payload,at:Date.now()}
   this.signal.send('signal',{data,signature:await this.sign(data)})
 }
 async receive({data,signature}){
   if(this.closed||!data||!Number.isFinite(data.at)||data.chain!==this.chain||data.version!==1||Math.abs(Date.now()-data.at)>45000||
      data.pub.length>100||signature.length>100||data.to&&data.to!==this.id||canon(data).length>32768)return
   const id=await shaHex(enc.encode(data.pub))
   if(id===this.id||this.closed)return
   const key=await crypto.subtle.importKey('raw',from64(data.pub),auth,false,['verify'])
   const verify=(sig,value)=>crypto.subtle.verify(signAlgorithm,key,from64(sig),enc.encode(canon(value)))
   if(!await verify(signature,data))return
   if(this.closed)return
   const existing=this.links.get(id)
   if(data.type==='answer'){
     if(existing&&existing.offer===data.payload.offer&&existing.pc.signalingState==='have-local-offer')
       await existing.pc.setRemoteDescription(data.payload.desc)
     return
   }
   if(existing||this.links.size>=maxPeers)return
   if(data.type==='hello'&&id<this.id){
     if(!data.to)await this.announce('hello',id,null)
     return
   }
   if(data.type!=='hello'&&data.type!=='offer')return
   if(data.type==='offer'&&(data.to!==this.id||id>this.id))return
   const pc=new RTCPeerConnection({iceServers:(this.cfg.ice||[]).slice(0,3).map(urls=>({urls}))})
   const peer={pc,id,verify,kind:data.kind,open:false,challenge:crypto.randomUUID(),parts:new Map(),
     budget:16*1024*1024,expires:Date.now()+60000,packets:0}
   this.links.set(id,peer)
   const close=()=>{
     if(this.links.get(id)!==peer)return
     this.links.delete(id);pc.close();this.stats.failed++
   }
   peer.close=close
   pc.onconnectionstatechange=()=>{if(['failed','closed'].includes(pc.connectionState))close()}
   setTimeout(()=>{if(!peer.open)close()},14000)
   const attach=channel=>{
     if(channel.label!=='join-native-v1'||peer.channel)return close()
     peer.channel=channel
     channel.onclose=close;channel.onerror=close
     channel.onopen=()=>channel.send(JSON.stringify({challenge:peer.challenge}))
     channel.onmessage=e=>{
       if(typeof e.data!=='string'||e.data.length>15000)return close()
       if(Date.now()>peer.expires){peer.budget=16*1024*1024;peer.expires=Date.now()+60000;peer.packets=0}
       peer.budget-=e.data.length
       if(peer.budget<0||++peer.packets>2400)return close()
       this.handle(peer,e.data).catch(close)
     }
   }
   if(data.type==='hello'){
     peer.offer=crypto.randomUUID()
     attach(pc.createDataChannel('join-native-v1',{ordered:true}))
     await pc.setLocalDescription(await pc.createOffer())
   }else{
     peer.offer=data.payload.offer
     pc.ondatachannel=e=>attach(e.channel)
     await pc.setRemoteDescription(data.payload.desc)
     await pc.setLocalDescription(await pc.createAnswer())
   }
   for(let n=0;n<70&&pc.iceGatheringState!=='complete';n++)await delay(60)
   if(!pc.localDescription||this.closed)return
   const {type,sdp}=pc.localDescription
   await this.announce(type,id,{offer:peer.offer,desc:{type,sdp}})
 }
 async handle(p,raw){
   const m=JSON.parse(raw)
   const binding=(from,to,challenge)=>['JOIN-native-dc-1',this.chain,p.offer,from,to,challenge]
   if(m.challenge&&!p.replied){
     if(typeof m.challenge!=='string'||m.challenge.length!==36)throw Error('Invalid challenge')
     p.replied=true
     p.channel.send(JSON.stringify({proof:await this.sign(binding(this.id,p.id,m.challenge))}))
     return
   }
   if(m.proof&&!p.open){
     if(!p.replied||!await p.verify(m.proof,binding(p.id,this.id,p.challenge)))throw Error('Peer identity')
     p.open=true;return
   }
   if(!p.open)return
   if(m.get){
     const value=this.blocks.get(m.get)
     if(value&&this.write(p,'block',value,m.get))this.stats.chunkTx+=value.length
     return
   }
   if(m.kind!=='block'&&m.kind!=='native')return
   if(m.kind==='block'&&(!digestPattern.test(m.id)||!this.requests.has(m.id)))return
   if(typeof m.id!=='string'||m.id.length>80||typeof m.text!=='string'||m.text.length>partSize||
      !Number.isInteger(m.total)||m.total<1||m.total>160)return
   if(!p.parts.has(m.id)){
     if(p.parts.size>=3||m.index!==0)return
     p.parts.set(m.id,[])
     setTimeout(()=>p.parts.delete(m.id),5000)
   }
   const parts=p.parts.get(m.id)
   if(m.index!==parts.length)throw Error('Invalid fragment')
   parts.push(m.text)
   if(parts.length!==m.total)return
   p.parts.delete(m.id)
   const text=parts.join('')
   if(m.kind==='block'){
     const bytes=enc.encode(text)
     if(bytes.length>1048576||await rawCID(bytes)!==m.id)throw Error('Bad CID')
     this.stats.chunkRx+=bytes.length
     this.requests.get(m.id)?.(text)
   }else{
     const [topic,data]=JSON.parse(text)
     if(!['round','intent'].includes(topic))return
     this.stats.packetsRx+=text.length
     for(const bus of this.buses)bus.deliver(topic,data)
   }
 }
 write(p,kind,text,id){
   if(!p.open||p.channel.readyState!=='open'||p.channel.bufferedAmount+text.length>2000000||
      text.length>1500000||p.budget<text.length)return false
   const total=Math.ceil(text.length/partSize)
   try{
     for(let i=0;i<total;i++){
       const raw=JSON.stringify({kind,id,index:i,total,text:text.slice(i*partSize,(i+1)*partSize)})
       p.channel.send(raw);p.budget-=raw.length
     }
     return true
   }catch{p.close();return false}
 }
 forward(key,data){
   if(!['round','intent'].includes(key))return 0
   const text=JSON.stringify([key,data])
   let count=0
   for(const p of this.links.values())if(p.kind==='validator'&&this.write(p,'native',text,data.tag)){
     this.stats.packetsTx+=text.length;count++
   }
   return count
 }
 async get(cid){
   const ready=[...this.links.values()].filter(p=>p.open&&p.channel.readyState==='open')
   if(!ready.length||this.requests.size>=10||this.requests.has(cid))return
   return new Promise(resolve=>{
     const done=raw=>{this.requests.delete(cid);clearTimeout(timer);resolve(raw)}
     const timer=setTimeout(()=>done(null),900)
     this.requests.set(cid,done)
     ready.sort((a,b)=>Number(b.kind==='observer')-Number(a.kind==='observer'))
     try{ready[0].channel.send(JSON.stringify({get:cid}))}catch{done(null)}
   })
 }
 async retainVerified(raw){
   // Accept only re-encoded, public, native-verified objects.
   if(this.closed)return
   const text=canon(raw)
   if(text.length>1048576)return
   const cid=await rawCID(enc.encode(text))
   if(this.blocks.has(cid))return
   while(this.bytes+text.length>limitBytes||this.blocks.size>=64){
     const [old,data]=this.blocks.entries().next().value
     this.blocks.delete(old);this.bytes-=data.length
   }
   this.blocks.set(cid,text);this.bytes+=text.length
 }
 async report(){
   const selected=[]
   for(const p of this.links.values()){
     if(!p.open)continue
     const report=await p.pc.getStats()
     for(const s of report.values())if(s.type==='transport'&&s.selectedCandidatePairId){
       const pair=report.get(s.selectedCandidatePairId)
       if(!pair||pair.state!=='succeeded')continue
       const candidates=[pair.localCandidateId,pair.remoteCandidateId].map(k=>report.get(k)?.candidateType||'unknown')
       selected.push({candidates,path:candidates.includes('relay')?'relayed':candidates.includes('unknown')?'unknown':'direct',
         received:pair.bytesReceived,sent:pair.bytesSent})
     }
   }
   return {...this.stats,selected,signalRx:this.signal?.rx||0,signalTx:this.signal?.tx||0}
 }
 close(){
   this.closed=true;clearInterval(this.timer);this.signal?.close()
   for(const p of this.links.values())p.close()
   this.blocks.clear()
 }
}
let directPeer
function enablePeers(settings,kind){
 if(settings.direct!==true||sessionStorage.getItem('direct')==='off'||typeof RTCPeerConnection!=='function')return
 directPeer=new Peers(settings,kind)
 directPeer.start().catch(()=>directPeer?.close())
}

async function retainHistory(bundle){
 if(!directPeer||!bundle)return
 const {root,parts}=bundle
 for(const raw of [parts.profile,...parts.seals,...parts.checkpoints,...(parts.receipts||[])]){
   await directPeer.retainVerified(JSON.parse(raw))
 }
 await directPeer.retainVerified(root)
}
