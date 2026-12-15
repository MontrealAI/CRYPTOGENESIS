'use strict'
// Store only the already signed public payment, never signing authority.
// One durable slot per authenticated invitation. Concurrent writers cannot replace it.
const recoveryDB='join-native-payments-1'
async function paymentSlot(key,op='read',value=null){
 const db=await new Promise((resolve,reject)=>{
   const req=indexedDB.open(recoveryDB,1)
   req.onupgradeneeded=()=>req.result.createObjectStore('payments')
   req.onsuccess=()=>resolve(req.result)
   req.onerror=req.onblocked=()=>reject(Error('Payment storage unavailable'))
 })
 try{
   return await new Promise((resolve,reject)=>{
     const write=op!=='read'
     const tx=write?db.transaction('payments','readwrite',{durability:'strict'}):db.transaction('payments')
     const store=tx.objectStore('payments')
     let result
     tx.onabort=()=>reject(Error('Payment storage unavailable'))
     tx.oncomplete=()=>resolve(result)
     if(write&&tx.durability!=='strict'){tx.abort();return}
     const req=store.get(key)
     req.onsuccess=()=>{
       result=req.result
       if(op==='reserve'){
         if(result!==undefined){tx.abort();return}
         store.add(value,key)
       }else if(op==='settle'&&result?.id===value.id){
         // A validated receipt supersedes the envelope. Never downgrade or import a link.
         store.put(value,key)
       }
     }
   })
 }finally{db.close()}
}
async function reservePayment(pin,chain,id,item){
 const raw=canon(item)
 if(await shaHex(enc.encode(raw))!==id||item.body.chain_id!==chain||item.body.kind!=='transfer')
   throw Error('Unbound payment')
 await paymentSlot(pin,'reserve',{id,raw})
 const saved=await paymentSlot(pin)
 if(saved?.id!==id||saved.raw!==raw)throw Error('Unconfirmed storage')
}
async function storedIntent(pin,chain,id){
 const saved=await paymentSlot(pin)
 if(!saved||saved.id!==id||typeof saved.raw!=='string'||saved.raw.length>1048576)return null
 if(await shaHex(enc.encode(saved.raw))!==id)return null
 const item=JSON.parse(saved.raw)
 if(item.body?.chain_id!==chain||item.body.kind!=='transfer'||canon(item)!==saved.raw)return null
 return item
}
async function rememberReceipt(pin,id,cid){
 if(!pin)return
 // Recovery storage failure cannot invalidate a verified certificate.
 try{await paymentSlot(pin,'settle',{id,cid})}catch{}
}
