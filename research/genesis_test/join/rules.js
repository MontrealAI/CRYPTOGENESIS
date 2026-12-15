// JOIN-1. Independent of transport and storage. All consensus values are ASCII.
const enc=new TextEncoder(), dec=new TextDecoder("utf-8",{fatal:true})
const ok=(x,msg="invalid")=>{if(!x)throw Error(msg)}
const canon=x=>Array.isArray(x)?"["+x.map(canon).join(",")+"]":
 x && typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}":JSON.stringify(x)
const bytes=x=>enc.encode(canon(x)), hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join("")
const bin=s=>Uint8Array.from(s.match(/../g)||[],x=>parseInt(x,16))
const sha=async b=>hex(await crypto.subtle.digest("SHA-256",b))
const H=async(tag,x)=>sha(bytes(["SOVEREIGN-OMEGA-BROWSER-TEST-1",tag,x]))
const key=k=>typeof k==="string"&&/^[0-9a-f]{64}$/.test(k)
const fields=(x,s)=>ok(x&&Object.getPrototypeOf(x)===Object.prototype&&Object.keys(x).sort().join(" ")===s,"schema")
function cidFromHash(hash){
 const abc="abcdefghijklmnopqrstuvwxyz234567";let n=0,z=0,s="b"
 for(let b of bin("01551220"+hash)){
   z=(z<<8)|b;n+=8;while(n>=5){n-=5;s+=abc[z>>n&31]}
 }
 return s+(n?abc[z<<(5-n)&31]:"")
}
const cid=async raw=>cidFromHash(await sha(raw))
const message=(role,chain,x)=>bytes(["SOVEREIGN-OMEGA-BROWSER-TEST-1",role,chain,x])
async function valid(pub,role,chain,x,sig){
 ok(key(pub)&&typeof sig==="string"&&/^[0-9a-f]{128}$/.test(sig),"signature shape")
 const k=await crypto.subtle.importKey("raw",bin(pub),"Ed25519",false,["verify"])
 ok(await crypto.subtle.verify("Ed25519",k,bin(sig),message(role,chain,x)),"signature")
}
async function fresh(){
 const k=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"])
 return {pub:hex(await crypto.subtle.exportKey("raw",k.publicKey)),secret:k.privateKey}
}
const sign=async(k,role,c,x)=>hex(await crypto.subtle.sign("Ed25519",k.secret,message(role,c,x)))
function seats(a){
 ok(Array.isArray(a)&&a.length===4&&a.every(key)&&new Set(a).size===4,"four unique seats")
}
async function initial(g){
 fields(g,"network seats supply tag")
 seats(g.seats);ok(g.network==="JOIN-1/TEST"&&g.supply===100000&&key(g.tag),"genesis")
 const chain=await H("genesis",g)
 return {chain,tip:chain,h:0,v:1,seats:g.seats,spent:[],pool:g.supply,bal:{},seq:{},held:{},done:{}}
}
const leader=s=>s.seats[s.h%4]
const txid=async tx=>H("payment",tx.body)
async function execute(s,a){
 const t=structuredClone(s);t.h++
 if(["claim","pay","hold"].includes(a.kind)){
   fields(a,"kind tx");fields(a.tx,"body sig")
   const b=a.tx.body;fields(b,"amount chain from kind nonce to")
   ok(b.kind===a.kind&&b.chain===s.chain&&key(b.from)&&key(b.to),"domain")
   ok(Number.isSafeInteger(b.amount)&&b.amount>0&&b.nonce===(s.seq[b.from]||0)+1,"amount or nonce")
   await valid(b.from,"wallet",s.chain,b,a.tx.sig)
   const id=await txid(a.tx);ok(!t.done[id]&&!t.held[id],"duplicate")
   if(a.kind==="claim"){
     ok(b.from===b.to&&b.amount===100&&b.nonce===1&&t.pool>=100,"grant")
     t.pool-=100
   }else{
     ok(b.from!==b.to&&t.bal[b.from]>=b.amount,"balance");t.bal[b.from]-=b.amount
   }
   t.seq[b.from]=b.nonce
   if(a.kind==="hold")t.held[id]=b
   else{t.bal[b.to]=(t.bal[b.to]||0)+b.amount;t.done[id]=t.h}
 }else if(a.kind==="settle"){
   fields(a,"id kind");ok(key(a.id)&&s.held[a.id],"unknown obligation")
   const b=s.held[a.id];t.bal[b.to]=(t.bal[b.to]||0)+b.amount;delete t.held[a.id];t.done[a.id]=t.h
 }else if(a.kind==="rotate"){
   fields(a,"joins kind");ok(Array.isArray(a.joins)&&[1,4].includes(a.joins.length),"handover")
   const changed=new Set()
   for(const j of a.joins){
     fields(j,"pub sig slot");ok(Number.isInteger(j.slot)&&j.slot>=0&&j.slot<4&&!changed.has(j.slot),"slot")
     ok(!s.seats.includes(j.pub)&&!s.spent.includes(j.pub),"retired or enrolled")
     await valid(j.pub,"enroll",s.chain,[s.tip,j.slot,j.pub],j.sig)
     changed.add(j.slot);t.spent.push(s.seats[j.slot]);t.seats[j.slot]=j.pub
   }
   seats(t.seats)
 }else{
   fields(a,"kind version");ok(a.kind==="upgrade"&&s.v<3&&a.version===s.v+1,"unsupported version")
   t.v++
 }
 ok(t.pool+Object.values(t.bal).reduce((x,y)=>x+y,0)+Object.values(t.held).reduce((x,b)=>x+b.amount,0)===100000,"supply")
 return t
}
async function construct(s,action){
 const t=await execute(s,action)
 const body={chain:s.chain,height:t.h,parent:s.tip,version:s.v,action}
 if(s.v>=2)body.root=await H("post-state",t)
 if(s.v>=3)body.receipts=await H("receipt-map",t.done)
 t.tip=await H("block",body)
 return {body,t}
}
async function proposal(s,p){
 fields(p,"body sig")
 const {body,t}=await construct(s,p.body.action)
 ok(canon(body)===canon(p.body),"parent, version or commitment")
 await valid(leader(s),"propose",s.chain,body,p.sig)
 return t
}
async function advance(s,b){
 fields(b,"p votes")
 const t=await proposal(s,b.p)
 fields(b.votes,Object.keys(b.votes).sort().join(" "))
 const voters=Object.keys(b.votes)
 ok(voters.length===3&&voters.every(k=>s.seats.includes(k)),"3 of 4 required")
 for(const k of voters)await valid(k,"vote",s.chain,[t.h,t.tip],b.votes[k])
 return t
}
async function replay(g,blocks,anchor){
 let s=await initial(g)
 ok(Array.isArray(blocks)&&blocks.length<=64&&Number.isInteger(anchor.h)&&anchor.h>=0&&blocks.length>=anchor.h,"floor")
 if(!anchor.h)ok(anchor.tip===s.chain,"wrong origin")
 for(const b of blocks){
   s=await advance(s,b)
   if(s.h===anchor.h)ok(s.tip===anchor.tip,"wrong checkpoint")
 }
 return s
}
async function pack(g,blocks,s){
 const index={format:"join-checkpoint-1",chain:s.chain,h:s.h,tip:s.tip,
   history:await cid(bytes({format:"join-blocks-1",blocks})),
   receipts:await cid(bytes({format:"join-receipts-1",receipts:s.done}))}
 return [index,{format:"join-blocks-1",blocks},{format:"join-receipts-1",receipts:s.done}]
}
async function unpack(g,anchor,get){
 const read=async id=>{
   ok(/^bafkrei[a-z2-7]{52}$/.test(id),"raw CID")
   const raw=await get(id);ok(await cid(raw)===id,"CID mismatch")
   const text=dec.decode(raw),x=JSON.parse(text);ok(canon(x)===text,"encoding");return x
 }
 const i=await read(anchor.cid)
 ok(i.format==="join-checkpoint-1"&&i.chain===await H("genesis",g)&&i.h===anchor.h&&i.tip===anchor.tip,"checkpoint")
 const [b,r]=await Promise.all([read(i.history),read(i.receipts)])
 const state=await replay(g,b.blocks,anchor)
 ok(canon(await pack(g,b.blocks,state))===canon([i,b,r]),"bundle mismatch")
 return {state,blocks:b.blocks}
}
