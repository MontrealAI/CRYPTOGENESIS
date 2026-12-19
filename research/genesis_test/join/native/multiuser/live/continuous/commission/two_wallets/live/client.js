const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true})
function check(x){if(!x)throw Error('Refused TEST object')}
async function cid(bytes){
 const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
 let bits='',s='b'
 for(const n of [1,85,18,32,...digest])bits+=n.toString(2).padStart(8,'0')
 for(let i=0;i<bits.length;i+=5)s+='abcdefghijklmnopqrstuvwxyz234567'[parseInt(bits.slice(i,i+5).padEnd(5,'0'),2)]
 return s
}
async function read(url,max){
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),5000)
 try{
  const r=await fetch(url,{cache:'no-store',credentials:'omit',redirect:'error',signal:ctl.signal,referrerPolicy:'no-referrer'})
  const n=Number(r.headers.get('content-length'))
  check(r.status===200&&Number.isSafeInteger(n)&&n>0&&n<=max)
  const reader=r.body.getReader(),buf=new Uint8Array(n)
  let pos=0
  for(;;){const {done,value}=await reader.read();if(done)break
   check(pos+value.length<=n);buf.set(value,pos);pos+=value.length}
  check(pos===n);return buf
 }finally{clearTimeout(timer);ctl.abort()}
}
let selected,expires=0
const binary=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
async function discover(){
 for(const base of config.seeds)try{
  const {body,sig}=JSON.parse(dec.decode(await read(base+'/routes.json',4096)))
  const key=await crypto.subtle.importKey('raw',binary(config.pub),'Ed25519',false,['verify'])
  check(await crypto.subtle.verify('Ed25519',key,binary(sig),enc.encode(body)))
  const d=JSON.parse(body)
  check(d.chain===config.start.chain&&d.exp>Date.now()&&d.exp<=Date.now()+600000&&d.version===1)
  check(d.peers.length===2&&new Set(d.peers).size===2&&d.peers.every(x=>config.seeds.includes(x)))
  selected=d.peers;expires=d.exp;return selected
 }catch{}
 throw Error('No verified directory')
}
function call(expr,x){
 py.globals.set('arg',JSON.stringify(x??null))
 return JSON.parse(py.runPython('v=json.loads(arg)\njson.dumps('+expr+')'))
}
async function init(){
 window.py=await loadPyodide({indexURL:location.origin+'/py/'})
 py.unpackArchive(await(await fetch('/core.zip')).arrayBuffer(),'zip')
 py.runPython(await(await fetch('/wallet.py')).text())
 call('boot(v)',config)
 return discover()
}
async function block(k){
 if(Date.now()>=expires)await discover()
 for(const base of selected)try{
  const bytes=await read(base+'/ipfs/'+k,1048576)
  check(await cid(bytes)===k)
  selected=[base,...selected.filter(x=>x!==base)]
  return JSON.parse(dec.decode(bytes))
 }catch{}
 throw Error('Missing proof')
}
async function tip(end=null){
 if(Date.now()>=expires)await discover()
 for(const base of selected)try{
  const info=JSON.parse(dec.decode(await read(base+'/feed/test'+(end===null?'':'/'+end),2048)))
  check(/^bafkrei[a-z2-7]{52}$/.test(info.cid))
  selected=[base,...selected.filter(x=>x!==base)]
  return info
 }catch{}
 throw Error('No route')
}
async function commit(payload){
 if(Date.now()>=expires)await discover()
 const base=selected[0]
 const post=(path,headers={},body)=>fetch(base+path,{method:'POST',headers,body,redirect:'error',credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(120000)})
 const turn=await post('/turn/test')
 check(turn.ok)
 const token=await turn.text()
 check(/^[0-9a-f]{48}$/.test(token))
 if(payload.id){
   check(!localStorage.pending)
   localStorage.pending=payload.id
 }
 const r=await post('/submit/test',{'Content-Type':'application/json','X-TEST-Turn':token},JSON.stringify(payload))
 check(r.ok)
 return r.json()
}
async function recover(){
 const info=await tip(),o=await block(info.cid)
 const pending=localStorage.pending||null
 const row=call('checkblock(*v)',[o,pending])
 if(pending){check(row.id===pending);localStorage.removeItem('pending')}
 return {...row,base:selected[0],cid:info.cid}
}

// A bounded window of untrusted locations. Advance only on native proofs.
// Save verified rows in this page so an interrupted catch-up can resume.
const verifiedRows=new Map()
function windowEnd(info,expected){
 check(Number.isSafeInteger(info.height)&&info.height>0&&info.height===expected)
 check(Array.isArray(info.tail)&&info.tail.length===Math.min(8,info.height))
 check(info.tail.at(-1)===info.cid&&info.tail.every(s=>/^bafkrei[a-z2-7]{52}$/.test(s)))
}
let pendingMatch=null
async function catchUp(){
 const head=await tip(),before=call('chain.height')
 windowEnd(head,head.height)
 check(head.height>=before)
 const pending=localStorage.pending
 if(pendingMatch?.id!==pending)pendingMatch=null
 let last=verifiedRows.get(before),cursor=before
 // At most eight proofs per page. A later page cannot reset the native verifier.
 while(cursor<head.height){
   const end=Math.min(cursor+8,head.height)
   const info=end===head.height?head:await tip(end)
   windowEnd(info,end)
   const offset=end-info.tail.length
   while(cursor<end){
     const key=info.tail[cursor-offset]
     const proof=await block(key)
     const row=call('checkblock(v)',proof)
     check(row.height===cursor+1)
     last={...row,cid:key,base:selected[0]}
     verifiedRows.set(++cursor,last)
     verifiedRows.delete(cursor-8)
     if(pending&&row.id===pending)pendingMatch=last
   }
 }
 check(last&&last.cid===head.cid)
 const found=pending?(pendingMatch||[...verifiedRows.values()].find(r=>r.id===pending)):null
 if(pending){
   check(found&&localStorage.pending===pending)
   localStorage.removeItem('pending')
   pendingMatch=null
 }
 return {found,last}
}
