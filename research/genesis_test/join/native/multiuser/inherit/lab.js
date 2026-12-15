// Private, single-controller laboratory. Never distribute this page as a wallet.
const roster=['seat-a','seat-b','seat-c','seat-d','seat-e','seat-f']
const names=['sponsor','alice','bob','recipient']
const validators=[],wallets=[],checks=[],states=[]
const call=(roles,...args)=>Promise.all(roles.map(f=>f(...args)))
let gov,active,doc,pins,work
const need=v=>{if(!v)throw Error('qualification invariant')}
const allBlocks=new Map()
async function put(value){
 const raw=canon(value),cid=await rawCID(enc.encode(raw))
 allBlocks.set(cid,raw)
 return cid
}
const manifest={schema:'join-native-history-1',seals:[],receipts:[],checkpoints:[]}
async function setup(){
 for(const n of roster)validators.push(role())
 for(const n of names)wallets.push(role())
 gov=role()
 const seats=Object.fromEntries(await Promise.all(validators.map(async(f,i)=>[roster[i],await f('seat',roster[i])])))
 const parties=Object.fromEntries(await Promise.all(wallets.map(async(f,i)=>[names[i],await f('party',names[i])])))
 active=validators.slice(0,4)
 doc=await gov('council',seats,parties)
 manifest.profile=await put({chain:doc.chain,pin:doc.pin,genesis:doc.genesis,policy:doc.policy})
 states.push(await gov('status'))
 await call(active,'bind',doc)
 await call(wallets,'install',doc)
 return seats
}
async function block(tx,partial=false){
 const before=active.slice(0,partial?2:4)
 await call(before,'start',tx)
 if(partial){
  await delay(850)
  for(let i=0;i<3;i++)need((await call(before,'step',[])).every(x=>!x.seal))
  await call(active.slice(2),'start',tx)
 }
 if(tx.body.payload.stage==='commerce')await call(active,'reopen')
 let frames=[]
 await delay(820)
 for(let i=0;i<160;i++){
  const out=await Promise.all(active.map((v,k)=>v('step',frames.filter((_,j)=>j!==k))))
  frames=out.map(x=>x.frame)
  const seal=out.find(x=>x.seal)?.seal
  if(!seal){await delay(160);continue}
  const cp=await gov('advance',seal)
  const tips=await Promise.all([...active.map(v=>v('finish',seal)),...wallets.map(w=>w('receive',seal))])
  need(tips.every(t=>t===cp.statement.block_id))
  const {head,tip,receipts,ids}=await gov('publish',seal,cp)
  for(const [key,value] of Object.entries({seals:seal,checkpoints:cp,receipts})){
   (doc[key]??=[]).push(value)
   manifest[key].push(await put(value))
  }
  const cid=await put(manifest),height=doc.seals.length
  pins??={head,tip,chain:doc.chain,pin:doc.pin,height,cid}
  states.push(await gov('status'))
  console.log('CHECK',height,tx.body.payload.action||tx.body.kind)
  if(directPeer)for(const raw of allBlocks.values())await directPeer.retainVerified(JSON.parse(raw))
  const blocks=Object.fromEntries(allBlocks)
  allBlocks.clear()
  return {cid,height,ids,chain:doc.chain,requests:[await shaHex(enc.encode(canon(tx.body)))],blocks}
 }
 throw Error('Consensus timeout')
}
async function change(i,k,seats){
 const tx=await gov('motion',roster[k],roster[i],seats[roster[k]])
 const result=await block(await gov('approve',tx,await validators[k]('prove',tx)))
 validators[i].close()
 await validators[k]('bind',doc)
 active[i]=validators[k]
 return result
}
async function upgrade(stage){
 const item=await gov('stage',stage,{scope:'loopback-only',state:states.at(-1),work})
 checks.push(await gov('reject',{...item,proof:{}}))
 const result=await block(item)
 checks.push(await gov('reject',item))
 return result
}
async function reconcile(root){
 const assignment={history:doc,anchor:pins,tip:states.at(-1).tip,root}
 const reports=await call(wallets.slice(0,3),'assess',assignment)
 need(reports.every(x=>canon(x)===canon(reports[0])))
 work=reports[0]
 return work.report
}
