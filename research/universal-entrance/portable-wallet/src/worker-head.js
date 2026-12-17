const embedded=ASSETS
function asset(path){
 const key=new URL(path,'https://assets.invalid/').pathname.slice(1)
 if(!Object.hasOwn(embedded,key))throw Error('Missing asset '+key)
 return Uint8Array.fromBase64(embedded[key])
}
self.fetch=async path=>new Response(asset(path),{headers:{'Content-Type':String(path).endsWith('.wasm')?'application/wasm':'application/octet-stream'}})
const loadLocal=self.importScripts.bind(self)
self.importScripts=(...paths)=>{
 for(const path of paths){
  const u=URL.createObjectURL(new Blob([asset(path)],{type:'application/javascript'}))
  try{loadLocal(u)}finally{URL.revokeObjectURL(u)}
 }
}
