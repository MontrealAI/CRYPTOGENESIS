// Read-only route for the retired preview. No credential, queue or write binding is used.
const original='ff44b144ffc08830ee2af9045e92a482ffb8dbf8b5d3d9425a4166228bb4cf05'
const root='bafkreiehgo6pnpdehh6ygrkctnl7lalsj25ma7edfz7oyfkvz575wprw5m'
const tx='03135990bc2c834c13bda42d98fee99dd15423ece89cd63c39537e30b975cc30'
const headers={'Content-Type':'application/json','Cache-Control':'no-store',
 'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex'}
const reply=(v,status=200)=>new Response(JSON.stringify(v),{status,headers})
export default {async fetch(req,env){
 if(req.method!=='GET')return reply({error:'read-only'},405)
 const path=new URL(req.url).pathname
 try{
  if(path==='/current'){
   const pointer=await env.BUCKET.get('standing')
   if(!pointer||(await pointer.json()).room!==original)return reply({error:'binding'},409)
   return reply({room:original})
  }
  if(!/^\/(?:(?:session|feed)\/[a-f0-9]{64}|ipfs\/bafkrei[a-z2-7]{52})$/.test(path))return reply({error:'unknown'},404)
  const obj=await env.BUCKET.get(path.slice(1))
  if(!obj)return reply({error:'missing'},404)
  if(!path.startsWith('/feed/'))return new Response(obj.body,{headers})
  const record=await obj.json()
  const {entries}=record
  if(path==='/feed/'+original&&(entries.length!==1||entries[0].height!==1||
     entries[0].cid!==root||entries[0].ids.length!==1||entries[0].ids[0]!==tx))
    return reply({error:'history conflict'},409)
  // The last observed time remains evidence. It is never advanced here.
  return reply({entries,beat:record.beat,closed:true,retired:true,online:0,until:0,pending:record.pending??null})
 }catch{return reply({error:'unavailable'},503)}
}}
