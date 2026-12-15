// Loopback-only software qualification, never a participant or field adapter.
async function campaign(){
 const roster=['seat-a','seat-b','seat-c','seat-d','seat-e','seat-f']
 const names=['sponsor','alice','bob','recipient']
 const validators=roster.map(()=>role()), wallets=names.map(()=>role()),gov=role()
 const call=(array,...args)=>Promise.all(array.map(f=>f(...args)))
 const log=(step)=>console.log('CHECK '+step)
 let active=validators.slice(0,4)
 const checks=[],states=[]
 try{
  const seats=Object.fromEntries(await Promise.all(validators.map(async (f,i)=>[roster[i],await f('seat',roster[i])])))
  const parties=Object.fromEntries(await Promise.all(wallets.map(async(f,i)=>[names[i],await f('party',names[i])])))
  log('policies')
  const history=await gov('council',seats,parties)
  const record=async()=>{const s=await gov('status');states.push(s);log(s.height+' '+s.stages.join('/')+' '+(s.job?.status||'none'))}
  await record()
  await call(active,'bind',history)
  await call(wallets,'install',history)
  const work=await(await fetch('assignment.json')).json()
  const reports=[]
  for(const owner of wallets.slice(0,3))reports.push(await owner('assess',work))
  if(!reports.every(x=>JSON.stringify(x)===JSON.stringify(reports[0])))throw Error('Different work results')
  log('work reconciled')
  async function height(tx){
   await call(active,'start',tx)
   if(tx.body.payload.stage==="commerce"){await call(active,"reopen");log("reopened active journals during admission")}
   let frames=[]
   await delay(800)
   for(let i=0;i<160;i++){
    const results=await Promise.all(active.map((v,k)=>v('step',frames.filter((_,j)=>j!==k))))
    frames=results.map(x=>x.frame)
    const seal=results.find(x=>x.seal)?.seal
    if(seal){
     const cp=await gov('advance',seal)
     const tips=await Promise.all([...active.map(v=>v('finish',seal)),...wallets.map(w=>w('receive',seal))])
     if(tips.some(t=>t!==cp.statement.block_id))throw Error('Disagreement')
     history.seals.push(seal)
     history.checkpoints.push(cp)
     await record()
     return
    }
    await delay(results.every(r=>r.own.length===0)?500:120)
   }
   throw Error('round timeout')
  }
  async function change(i,k){
   const tx=await gov('motion',roster[k],roster[i],seats[roster[k]])
   await height(await gov('approve',tx,await validators[k]('prove',tx)))
   validators[i].close()
   await validators[k]('bind',history)
   active[i]=validators[k]
  }
  async function upgrade(stage){
   const t=await gov('stage',stage,{scope:'local-staged-test',state:states.at(-1),work:reports[0]})
   checks.push(await gov('reject',{...t,proof:{}}))
   await height(t)
   checks.push(await gov('reject',t))
  }
  const [sponsor,worker,reviewer]=wallets
  await height(await sponsor('payment','alice',7))
  await upgrade('compute')
  await height(await sponsor('operation','job_commission'))
  await height(await worker('operation','job_submit'))
  await change(3,4)
  await upgrade('commerce')
  await height(await reviewer('operation','job_review'))
  await height(await sponsor('operation','job_accept'))
  const final=await worker('operation','job_settle')
  await height(final)
  checks.push(await gov('reject',final))
  await change(2,5)
  await height(await worker('payment','bob',5))
  return {history,states,checks,work:reports[0]}
 }finally{for(const f of [...validators,...wallets,gov])f.close()}
}
