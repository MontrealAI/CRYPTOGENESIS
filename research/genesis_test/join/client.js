"use strict"
const $=id=>document.getElementById(id)
let fr=navigator.language.startsWith("fr")
const tr=(en,f)=>fr?f:en
const text=(id,s)=>{$(id).textContent=s}
const rnd=()=>hex(crypto.getRandomValues(new Uint8Array(32)))
const historyById=new Map()
let cfg,state,wallet,seat,active=false,db,blocks=[],routes=[],outstanding,last,proposed
let queue=Promise.resolve(),busy=false,dead=false
let drafts=new Map(),votes=new Map(),seen=new Set(),pulse=new Set(),challenge="",freshAt=0
let metrics={read:0,wireIn:0,wireOut:0,route:"",drops:0}
const offline=!!window.SNAPSHOT
const notice=e=>text("error",String(e.message||e))
function job(fn){queue=queue.then(fn).catch(notice);return queue}
function click(id,fn){$(id).onclick=()=>job(async()=>{text("error","");await fn()})}
function draw(){
 document.documentElement.lang=fr?"fr":"en"
 document.querySelectorAll("[data-t]").forEach(e=>e.textContent=e.dataset.t.split("|")[+fr])
 text("lang",fr?"EN":"FR")
 $("admin").hidden=offline
 $("go").hidden=!!state
 if(offline&&!state)text("go",tr("Verify offline history","Vérifier hors ligne"))
 text("candidate",seat?.pub||"")
 text("role",active?tr("Signing in this tab","Validation dans cet onglet"):tr("Observer · no vote","Observation · aucun vote"))
 if(!state){text("status",tr("Ready to verify","Prêt à vérifier"));return}
 const s=state,ready=Date.now()-freshAt<6000
 $("proof").hidden=false;$("live").hidden=offline
 text("height","#"+s.h+" · v"+s.v)
 text("status",ready?tr("History verified · quorum seen","Historique vérifié · quorum observé"):
 tr("History verified / live finality paused","Historique vérifié / finalité en pause"))
 text("network",offline?tr("Offline proof · no live peers","Preuve hors ligne · sans pairs"):tr("Relay paths · ","Relais · ")+routes.filter(x=>x.readyState===1).length+" / "+cfg.relays.length)
 text("tip",s.tip)
 $("log").replaceChildren()
 for(let [id,h] of Object.entries(s.done).sort((a,b)=>b[1]-a[1])){
   const a=blocks[h-1].p.body.action
   const d=document.createElement("div"),b=document.createElement("b"),k=document.createElement("code")
   const payment=a.tx?.body||historyById.get(id)
   const title=a.kind==="claim"?tr("Grant","Attribution"):a.kind==="settle"?tr("Released","Débloqué"):tr("Final","Finalisé")
   b.textContent="#"+h+" · "+title+" · "+payment.amount+" TEST"
   const desc=document.createElement("small")
   desc.textContent=(a.kind==="claim"?"TEST":payment.from.slice(0,8))+" → "+payment.to.slice(0,8)+" · 3/4"
   k.textContent=id;d.append(b,document.createElement("br"),desc,k);$("log").append(d)
 }
 if(offline||!wallet)return
 text("address",wallet.pub);text("balance",(s.bal[wallet.pub]||0)+" TEST")
 $("grant").disabled=!!s.seq[wallet.pub]||!!outstanding
 $("pay").disabled=$("hold").disabled=!!outstanding
 text("pending",outstanding?tr("Pending","En attente")+" · "+outstanding.id:last?last:"")
 $("retry").hidden=!outstanding
 $("run").disabled=active||!seat||!s.seats.includes(seat.pub)
 $("holds").replaceChildren()
 for(const [id,b] of Object.entries(s.held)){
   const el=document.createElement("button")
   el.textContent=tr("Settle ","Régler ")+b.amount+" TEST · "+id.slice(0,12)
   el.onclick=()=>job(()=>request({kind:"settle",id}));$("holds").append(el)
 }
}
$("lang").onclick=()=>{fr=!fr;draw()}
function openDB(){
 return new Promise((resolve,reject)=>{
  const r=indexedDB.open("omega-join1",1)
  r.onupgradeneeded=()=>r.result.createObjectStore("entries")
  r.onerror=()=>reject(Error("storage"));r.onsuccess=()=>resolve(r.result)
 })
}
function record(k,value,once=false){
 return new Promise((resolve,reject)=>{
  const tx=db.transaction("entries","readwrite",{durability:"strict"})
  const r=tx.objectStore("entries"),read=r.get(k)
  let result
  read.onsuccess=()=>{
   result=read.result
   if(once&&result!==undefined&&result!==value){tx.abort();return}
   if(k.endsWith("/floor")&&result&&value){
     if(result.h>value.h||(result.h===value.h&&result.tip!==value.tip)){tx.abort();return}
   }
   if(value!==undefined)r.put(value,k)
  }
  tx.oncomplete=()=>resolve(result);tx.onabort=()=>reject(Error("journal conflict"))
 })
}
function retire(){
 active=false;seat=null;proposed=null;approved=null;text("joinProof","");draw()
}
addEventListener("pagehide",()=>{dead=true;retire();routes.forEach(r=>r.close())})
addEventListener("pageshow",event=>{if(event.persisted)location.reload()})
async function locked(role,value){
 ok(!dead&&active&&seat&&state.seats.includes(seat.pub),"observer")
 const k=seat,chain=state.chain
 try{
   const scope=chain+"/"+k.pub
   ok(await record(scope)==="armed","missing journal")
   await record(scope+"/"+(state.h+1)+"/"+role,canon(value),true)
   ok(!dead&&active&&seat===k,"retired")
   return await sign(k,role,chain,value)
 }catch(e){retire();throw e}
}
function send(m){
 const raw=canon({...m,chain:state.chain})
 for(const r of routes)if(r.readyState===1){r.send(raw);metrics.wireOut+=enc.encode(raw).length}
}
function tell(m){send(m);job(()=>handle(m))}
function connect(url,i){
 if(dead)return
 const ws=new WebSocket(url);routes[i]=ws
 ws.onopen=()=>{send({type:"sync",h:state.h});draw()}
 ws.onclose=()=>{draw();if(!dead)setTimeout(()=>connect(url,i),2600)}
 ws.onmessage=e=>{
   if(typeof e.data!=="string"||e.data.length>1048576)return
   metrics.wireIn+=enc.encode(e.data).length
   job(async()=>{
     const m=JSON.parse(e.data)
     if(m.chain!==state.chain||canon(m)!==e.data||seen.has(e.data))return
     seen.add(e.data);if(seen.size>256)seen.delete(seen.values().next().value)
     try{await handle(m)}catch(e){metrics.drops++}
   })
 }
}
let approved=null
const governed=a=>["upgrade","rotate"].includes(a.kind)
async function request(a){
 await execute(state,a)
 tell({type:"request",a})
}
async function make(a){
 if(!active||leader(state)!==seat.pub||state.h>=64)return
 if(proposed){tell({type:"proposal",p:proposed});return}
 const {body}=await construct(state,a)
 const sig=await locked("propose",body)
 proposed={body,sig}
 tell({type:"proposal",p:proposed})
}
async function adopt(b,t){
 ok(t.h<=64,"study limit")
 await record(state.chain+"/floor",{h:t.h,tip:t.tip,blocks:[...blocks,b]})
 if(b.p.body.action.kind==="hold")historyById.set(await txid(b.p.body.action.tx),b.p.body.action.tx.body)
 blocks.push(b);state=t;votes.clear();drafts.clear();approved=proposed=null
 pulse.clear();freshAt=0;challenge=""
 text("gov","")
 if(seat&&state.spent.includes(seat.pub))retire()
 if(outstanding){
   const id=outstanding.id
   if(state.done[id]||state.held[id]){
     last=state.done[id]?tr("Final","Finalisé")+" #"+state.done[id]+" · "+id:tr("Reserved","Réservé")+" · "+id
     outstanding=null
   }
 }
 draw()
}
async function finish(id){
 const draft=drafts.get(id),map=votes.get(id)
 if(!draft||!map||Object.keys(map).length<3)return
 const b={p:draft,votes:Object.fromEntries(Object.entries(map).slice(0,3))}
 const t=await advance(state,b);await adopt(b,t);send({type:"block",b})
}
async function handle(m){
 const s=state
 if(m.type==="sync"&&m.h<s.h)send({type:"suffix",h:m.h,blocks:blocks.slice(m.h)})
 if(m.type==="suffix"&&m.h===s.h&&Array.isArray(m.blocks)){
   for(const b of m.blocks)await adopt(b,await advance(state,b))
 }
 if(m.type==="block"&&m.b.p.body.height>s.h){
   if(m.b.p.body.height===s.h+1)await adopt(m.b,await advance(s,m.b))
   else send({type:"sync",h:s.h})
 }
 if(m.type==="request"&&active&&!governed(m.a))await make(m.a)
 if(m.type==="proposal"&&m.p.body.height===s.h+1){
   const t=await proposal(s,m.p),id=t.tip
   drafts.set(id,m.p)
   if(governed(m.p.body.action)){
     text("gov",canon(m.p.body.action))
     if(approved!==id)return
   }
   if(active){
     const pub=seat.pub,sig=await locked("vote",[t.h,id])
     tell({type:"vote",id,h:t.h,pub,sig})
   }
   await finish(id)
 }
 if(m.type==="vote"&&m.h===s.h+1&&s.seats.includes(m.pub)&&key(m.id)){
   await valid(m.pub,"vote",s.chain,[m.h,m.id],m.sig)
   if(!votes.has(m.id))votes.set(m.id,{})
   votes.get(m.id)[m.pub]=m.sig;await finish(m.id)
 }
 if(m.type==="ping"&&active&&key(m.n)&&m.tip===s.tip){
   const pub=seat.pub,sig=await sign(seat,"presence",s.chain,[s.tip,m.n])
   send({type:"pong",pub,n:m.n,sig})
 }
 if(m.type==="pong"&&challenge&&m.n===challenge&&s.seats.includes(m.pub)){
   await valid(m.pub,"presence",s.chain,[s.tip,m.n],m.sig)
   pulse.add(m.pub);if(pulse.size>=3)freshAt=Date.now()
 }
}
async function tick(){
 if(!state||offline||dead)return
 challenge=rnd();pulse.clear()
 tell({type:"ping",n:challenge,tip:state.tip});send({type:"sync",h:state.h,n:challenge})
 if(proposed)tell({type:"proposal",p:proposed})
 draw()
}
async function fetchRaw(url,id){
 const r=await fetch(url+"/ipfs/"+id+"?format=raw",{headers:{Accept:"application/vnd.ipld.raw"},cache:"no-store",signal:AbortSignal.timeout(6000),redirect:"error",credentials:"omit"})
 ok(r.ok&&Number(r.headers.get("content-length"))<=1048576,"gateway")
 const source=r.body.getReader(),buf=new Uint8Array(1048576)
 let size=0
 for(;;){
   const {value,done}=await source.read()
   if(done)break
   metrics.read+=value.length
   if(size+value.length>buf.length){await source.cancel();throw Error("size")}
   buf.set(value,size);size+=value.length
 }
 const raw=buf.slice(0,size)
 ok(raw.length<=1048576&&await cid(raw)===id,"CID mismatch")
 return raw
}
async function start(data){
 ok(!state&&!busy&&!dead,"already joined");busy=true
 try{
   const begin=performance.now()
   cfg=data
   const seed=await initial(cfg.g)
   let history={state:seed,blocks:[]}
   if(cfg.anchor){
     history=await unpack(cfg.g,cfg.anchor,async id=>{
       if(offline)return bin(window.SNAPSHOT.raw[id])
       for(const url of cfg.gateways){
         try{const r=await fetchRaw(url,id);metrics.route=url;return r}catch{metrics.drops++}
       }
       throw Error(tr("No verified IPFS provider","Aucun fournisseur IPFS vérifié"))
     })
   }
   if(!offline){
     for(const group of [cfg.relays,cfg.gateways])ok(Array.isArray(group)&&group.length>=1&&group.length<=4,"trial routes")
     db=await openDB()
     const floor=await record(seed.chain+"/floor")
     if(floor&&floor.h>history.state.h){
       const local=await replay(cfg.g,floor.blocks,cfg.anchor||{h:0,tip:seed.chain})
       ok(local.h===floor.h&&local.tip===floor.tip,"local checkpoint")
       history={state:local,blocks:floor.blocks}
     }else if(floor)await replay(cfg.g,history.blocks,floor)
     await record(seed.chain+"/floor",{h:history.state.h,tip:history.state.tip,blocks:history.blocks})
     wallet=await fresh()
   }
   for(const b of history.blocks){
     const a=b.p.body.action
     if(a.kind==="hold")historyById.set(await txid(a.tx),a.tx.body)
   }
   state=history.state;blocks=history.blocks
   if(!offline)cfg.relays.forEach(connect)
   metrics.joinMs=performance.now()-begin;draw()
 }finally{busy=false}
}
const configFrom=url=>JSON.parse(dec.decode(Uint8Array.from(atob(new URL(url).hash.slice(1)),c=>c.charCodeAt(0))))
click("go",()=>{
 if(!offline&&!location.hash)throw Error(tr("Open your authenticated trial link.","Ouvrez le lien authentifié de l’essai."))
 return start(offline?window.SNAPSHOT.cfg:configFrom(location.href))
})
click("bind",()=>start(configFrom($("link").value)))
click("prepare",async()=>{ok(!seat&&!dead&&!offline,"candidate exists");seat=await fresh();draw()})
click("run",async()=>{
 ok(!active&&!dead&&seat&&state.seats.includes(seat.pub),"seat not enrolled")
 const scope=state.chain+"/"+seat.pub
 ok(await record(scope,"armed",true)===undefined,"already active")
 active=true;draw()
})
click("off",retire)
click("enroll",async()=>{
 const slot=Number($("slot").value),pub=seat.pub
 ok(!active&&!state.seats.includes(pub)&&!state.spent.includes(pub),"candidate only")
 const sig=await sign(seat,"enroll",state.chain,[state.tip,slot,pub])
 text("joinProof",canon({slot,pub,sig}))
})
click("propose",async()=>{
 const a=JSON.parse($("motion").value)
 ok(governed(a)&&active&&leader(state)===seat.pub&&!proposed,"leader only")
 await make(a)
})
click("approve",async()=>{
 const displayed=$("gov").textContent
 const [id,p]=[...drafts.entries()].find(([k,p])=>canon(p.body.action)===displayed)||[]
 ok(active&&p&&governed(p.body.action),"review proposal first")
 approved=id;await handle({type:"proposal",p})
})
async function transact(kind){
 ok(wallet&&!outstanding,"pending")
 const claim=kind==="claim"
 const body={chain:state.chain,kind,from:wallet.pub,to:claim?wallet.pub:$("to").value.trim(),amount:claim?100:Number($("amount").value),nonce:(state.seq[wallet.pub]||0)+1}
 const tx={body,sig:await sign(wallet,"wallet",state.chain,body)}
 const a={kind,tx};await execute(state,a)
 outstanding={a,id:await txid(tx)};draw();await request(a)
}
for(const kind of ["claim","pay","hold"])click(kind==="claim"?"grant":kind,()=>transact(kind))
click("retry",()=>request(outstanding.a))
click("copy",()=>navigator.clipboard.writeText(wallet.pub))
click("save",async()=>{
 const data=await pack(cfg.g,blocks,state)
 const url=URL.createObjectURL(new Blob([bytes({g:cfg.g,data})],{type:"application/json"}))
 const a=document.createElement("a");a.download="join-"+state.h+".json";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500)
})
setInterval(()=>{if(state&&!offline)job(tick)},2300)
draw()
