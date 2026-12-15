function role(){
  const w = new Worker('worker.js')
  let busy=false
  const call=(...args)=>new Promise((resolve,reject)=>{
    if(busy)return reject(Error('Busy'))
    busy=true
    w.onerror=e=>reject(Error(e.message))
    w.onmessage=({data})=>{
      busy=false
      if(data.error)reject(Error(data.error))
      else resolve(data.result)
    }
    w.postMessage(args)
  })
  call.close=()=>w.terminate()
  return call
}
const delay = ms=>new Promise(resolve=>setTimeout(resolve,ms))
async function lab(log=console.log,links=null){
 const seats=['seat-a','seat-b','seat-c','seat-d','seat-e']
 const nodes=seats.map(()=>role()), wallet=role()
 let wire=[],control
 try{
 const policies=await Promise.all(nodes.map((n,i)=>n('seat',seats[i])))
 log('Keys ready')
 const history=await wallet('genesis',Object.fromEntries(seats.map((s,i)=>[s,policies[i]])))

 let active=nodes.slice(0,4)
 const all=(list,...args)=>Promise.all(list.map(n=>n(...args)))
 const ids=await all(active,'bind',history)
 if(new Set(ids).size!==1)throw Error('Split genesis')
 log('Genesis ready')
 const audit=[]
 let route
 async function connect(url){
   for(const sock of [...wire,control])sock?.close()
   route=url
   wire=await Promise.all(active.map(()=>socket(route)))
   control=await socket(route)
 }
 if(links)await connect(links[0])
 async function height(item,pause=false,missing=-1){
   let group=pause?active.slice(0,2):active.filter((_,i)=>i!==missing)
   const tag='intent-'+history.seals.length
   if(links)control.send(tag,item)
   const submitted=await Promise.all(group.map(async n=>n('start',links?await wire[active.indexOf(n)].take(tag):item)))
   if(history.seals.length===2){
     const reopened=await all(group,'reopen')
     audit.push({reopenedAt:2,stores:reopened.length})
   }
   let frames=[]
   let ticks=0
   async function tick(){
     const results=await Promise.all(group.map((n,i)=>n('step',links?(frames[i]||[]):frames.filter((_,j)=>i!==j))))
     if(links){
       const sockets=group.map(n=>wire[active.indexOf(n)])
       const turn=tag+'-'+ticks++
       results.forEach((r,i)=>sockets[i].send(turn,r.frame))
       frames=await Promise.all(sockets.map(async s=>{
         const heard=await s.take(turn,sockets.length-1)
         return sockets.length===2?[heard]:heard
       }))
     }else frames=results.map(r=>r.frame)
     log(results.map(r=>r.round+' '+r.own.join('/')).join(' | '))
     return results
   }
   await delay(750)
   if(pause){
     for(let i=0;i<3;i++){
       const pending=await tick()
       if(pending.some(r=>r.seal||r.decided))throw Error('False finality')
       if(i===2)log('Pending')
     }
     const restored=await all(group,'reopen')
     const retry=await all(group,'retry',item)
     if(!restored.every(x=>x>0)||!retry.every(r=>r.duplicate&&r.id===submitted[0].id))throw Error('Lost journal')
     audit.push({pending:true,restored,retry:retry[0]})
     await Promise.all(active.slice(2).map(async n=>n('start',links?await wire[active.indexOf(n)].take(tag):item)))
     group=active
   }
   for(let i=0;i<160;i++){
     const results=await tick()
     const seal=results.find(r=>r.seal)?.seal
     if(seal){
       const tips=await all(group,'finish',seal)
       if(missing>=0)tips.push(await active[missing]('catchup',seal))
       const checkpoint=await wallet('advance',seal)
       history.checkpoints.push(checkpoint)
       const tip=checkpoint.statement.block_id
       if(tips.some(t=>t!==tip))throw Error('Split tips')
       history.seals.push(seal)
       log('Certified '+history.seals.length)
       return
     }
     await delay(results.every(r=>r.own.length===0)?600:120)
   }
   throw Error('No decision')
 }
   await height(await wallet('pay','alice','bob',7),true)
   const pending=await wallet('pay','bob','alice',3)
   const tx=await wallet('motion',seats[4],seats[3],policies[4])
   await height(await wallet('approve',tx,await nodes[4]('prove',tx)))
   nodes[3].close()
   await nodes[4]('bind',history)
   active[3]=nodes[4]
   await height(pending,false,0)
   if(links){
     for(const sock of [...wire,control])sock.close()
     globalThis.cut=structuredClone(history)
     await new Promise(resolve=>{globalThis.resume=resolve})
     await connect(links[1])
     globalThis.listening=true
     const body=await wallet('sponsor',await control.take('policy'))
     control.send('offer',body)
     const registration=await wallet('enroll',body,await control.take('consent'))
     await height(registration,false,1)
     control.send('funded',[registration,history.seals.at(-1),history.checkpoints.at(-1)])
     await height(await control.take('payment'),false,0)
     control.send('settled',[history.seals.at(-1),history.checkpoints.at(-1)])
     await delay(250)
     audit.push({wireBytes:wire.map(w=>w.bytes())})
   }else await height(await wallet('pay','sponsor','recipient',1),false,1)
   return {history,audit}
 }finally{for(const sock of [...wire,control])sock?.close();for(const n of [...nodes,wallet])n.close()}
}
