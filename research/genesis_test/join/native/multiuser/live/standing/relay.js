// A bounded TEST mailbox and content store. No consensus, balances or signing.
const owner='__OWNER_HASH__'
const id=/^[a-f0-9]{64}$/,cid=/^bafkrei[a-z2-7]{52}$/
const hash=async text=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),x=>x.toString(16).padStart(2,'0')).join('')
const headers={'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex'}
const reply=(v,status=200)=>new Response(JSON.stringify(v),{status,headers})
const no=(s=403)=>reply({ok:false},s)
export default {async fetch(req,env){
 try{
 const u=new URL(req.url),[,route,key,extra]=u.pathname.split('/'),b=env.BUCKET
 if(req.method==='GET'&&u.pathname==='/current'){
  const pointer=await b.get('standing')
  return reply(pointer?await pointer.json():{})
 }
 if(!extra&&req.method==='GET'&&((['feed','session'].includes(route)&&id.test(key))||(route==='ipfs'&&cid.test(key)))){
  const obj=await b.get(route+'/'+key)
  return obj?new Response(obj.body,{headers}):no(404)
 }
 if(req.method!=='POST'||!id.test(key)||extra)return no(404)
 const n=Number(req.headers.get('Content-Length'))
 if(!n||n>2500000)return no(413)
 if(route==='submit'){
  if(n>128000||req.headers.get('Origin')!==u.origin||req.headers.get('Content-Type')!=='application/json')return no()
  const cfg=await b.get('session/'+key),feed=await b.get('feed/'+key)
  if(!cfg||!feed)return no()
  const f=await feed.json()
  if(f.closed!==false||!Number.isInteger(f.online)||f.online<3||f.online>4||
     !Number.isSafeInteger(f.until)||f.until<=Date.now()||
     !Number.isSafeInteger(f.beat)||Math.abs(Date.now()-f.beat)>45000||
     !Array.isArray(f.entries)||!f.entries.length||f.entries.length>=40)return no()
  const {key:type,item,id:tx}=await req.json()
  if(!id.test(tx)||!['request','intent'].includes(type)||!item?.body)return no()
  if(f.entries.some(x=>x.ids.includes(tx)||x.requests.includes(tx)))return reply({known:tx})
  const prefix='queue/'+key+'/'
  if((await b.list({prefix,limit:10})).objects.length>=10)return no(429)
  await b.put(prefix+tx,JSON.stringify({id:tx,key:type,item}),{onlyIf:{etagDoesNotMatch:'*'}})
  return reply({queued:tx})
 }
 const auth=req.headers.get('X-Room-Owner')
 if(!id.test(auth)||await hash(auth)!==owner)return no()
 const text=await req.text(),v=JSON.parse(text)
 if(route==='session'){
  if(await hash(text)!==key||v.expiry>Date.now()+3600000)return no()
  await b.put('session/'+key,text,{onlyIf:{etagDoesNotMatch:'*'}})
 }else if(route==='standby'){
  if(!await b.head('session/'+key)||!await b.head('feed/'+key))return no()
  const created=await b.put('standing',JSON.stringify({room:key}),{onlyIf:{etagDoesNotMatch:'*'}})
  if(!created&&(await (await b.get('standing')).json()).room!==key)return no(409)
 }else if(route==='publish'){
  const items=Object.entries(v)
  if(items.length>5||!items.every(([k,x])=>cid.test(k)&&typeof x==='string'&&x.length<=1048576))return no()
  await Promise.all(items.map(([k,x])=>b.put('ipfs/'+k,x,{onlyIf:{etagDoesNotMatch:'*'}})))
 }else if(route==='tick'){
  if(v.entries.length>40||v.until>Date.now()+3600000)return no()
  await b.put('feed/'+key,JSON.stringify({...v,beat:Date.now()}))
 }else if(route==='pull'){
  const prefix='queue/'+key+'/'
  if(id.test(v.ack))await b.delete(prefix+v.ack)
  const first=(await b.list({prefix,limit:1})).objects[0]
  return reply(first?await (await b.get(first.key)).json():null)
 }else return no(404)
 return reply({ok:true})
 }catch{return no(400)}
}}
