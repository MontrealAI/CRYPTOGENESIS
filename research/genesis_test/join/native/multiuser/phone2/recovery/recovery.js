// One lab controller. TEST recovery secret lives only in the client closure.
// No server, filesystem, logs or results receive it. All signers use real app workers.
async function checkRecovery(){
 const names=['seat-a','seat-b','seat-c','seat-d','witness-1','witness-2','witness-3','sponsor']
 const ops=names.map(()=>role()),seats=ops.slice(0,4),sponsor=ops[7]
 const all=(roles,...args)=>Promise.all(roles.map(f=>f(...args)))
 const require=(v)=>{if(!v)throw Error('recovery invariant')}
 let client=null
 const entropy=crypto.getRandomValues(new Uint8Array(32))
 const roster=Object.fromEntries((await Promise.all(ops.map((f,i)=>f('enroll_role',names[i])))).map((r,i)=>[names[i],r]))
 const checker=role(),profile=await checker('commission',roster)
 checker.close()
 await all(ops,'bind_roster',roster,profile.digest)
 const doc={...profile.profile,seals:[],checkpoints:[],receipts:[]}
 const parts=()=>({profile:JSON.stringify(profile.profile),...Object.fromEntries(['seals','checkpoints','receipts'].map(k=>[k,doc[k].map(x=>JSON.stringify(x))]))})
 async function block(item,partial=false){
  const awake=partial?seats.slice(0,2):seats
  const offered=await all(awake,'admit',item)
  require(offered.every(r=>r.accepted&&!r.duplicate))
  await delay(850)
  if(partial){
   for(let i=0;i<3;i++){
    const votes=await all(awake,'poll',[])
    require(votes.every(x=>!x.decided&&!x.seal))
   }
   const retries=await all(awake,'admit',item)
   require(retries.every((v,i)=>v.duplicate&&v.id===offered[i].id))
   await all(seats.slice(2),'admit',item)
  }
  let frames=[]
  for(let i=0;i<140;i++){
   const steps=await Promise.all(seats.map((s,j)=>s('poll',frames.filter((_,k)=>j!==k))))
   frames=steps.map(s=>s.frame)
   const seal=steps.find(s=>s.seal)?.seal
   if(seal){
    const one=await ops[4]('attest',seal),two=await ops[5]('attest',seal,one)
    const cps=await all(ops,'accept',seal,[one,two])
    const p=cps[0]
    require(cps.every(x=>x.tip===p.tip&&x.head===p.head))
    doc.seals.push(seal);doc.checkpoints.push(p.checkpoint);doc.receipts.push(p.receipts)
    console.log('CHECK block '+p.height)
    return p
   }
   await delay(250)
  }
  throw Error('no certification')
 }
 try{
  const cp=await block(await sponsor('permit'))
  const pin={chain:doc.chain,pin:doc.pin,head:cp.head,height:1,tip:cp.tip},initial=parts()
  async function fresh(){
   client?.close()
   client=role()
   await client('unlock',entropy,doc.chain)
   await client('open_wallet',initial,pin)
   return client('sync_wallet',parts(),pin,null)
  }
  const start=await fresh()
  const claim=await client('grant')
  await block(await sponsor('permit',claim))
  const funded=await client('sync_wallet',parts(),pin,null)
  require(funded.balance===100&&funded.known&&start.address===funded.address)
  const first=await client('send','bob',7),id=await client('identify',first)
  const pending=await fresh()
  require(pending.address===funded.address&&pending.nonce===0&&!pending.activity.some(x=>x.id===id))
  // Keep only the already signed public submission and lookup ID across worker loss.
  client.close()
  const sent=await block(first,true)
  require(sent.ids[0]===id)
  const recovered=await fresh()
  require(recovered.address===funded.address&&recovered.balance===84&&recovered.nonce===1)
  require(recovered.activity.filter(x=>x.id===id).length===1)
  const second=await client('send','alice',5),other=await client('identify',second)
  await block(second)
  const final=await fresh()
  require(final.address===funded.address&&final.balance===70&&final.nonce===2)
  require(final.activity.filter(x=>x.id===other).length===1)
  const prior=await client('check_receipt',parts(),pin,id)
  require(prior.signed>=3&&prior.amount===7&&prior.fee===9)
  return {history:doc,pin,ids:[id,other],priorSettlement:prior.settlement,balances:[funded.balance,recovered.balance,final.balance],
          noDuplicate:final.activity.length===3,restoredSameKey:funded.address===final.address}
 }finally{entropy.fill(0);client?.close();for(const f of ops)f.close()}
}
