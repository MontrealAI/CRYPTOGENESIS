'use strict'
const by=id=>document.getElementById(id)
const statusLine=text=>by('status').textContent=text
let queue=[],work,operatorName,peer,settings,publicPolicy,profile
let height=0,started=false,frame='',lastFrame=0,held=false,working=false
const historyBundle={seals:[],checkpoints:[],receipts:[]}
const notices=new Map()
let resend,receiptTimer
const roles=['seat-a','seat-b','seat-c','seat-d','sponsor','witness-1','witness-2','witness-3']
by('name').replaceChildren(...roles.map(n=>new Option(n,n)))
async function enroll(name){
 if(work||!roles.includes(name))throw Error('Role')
 operatorName=name;work=role()
 publicPolicy=await work('enroll_role',name)
 const file=by('export')
 file.href=URL.createObjectURL(new Blob([JSON.stringify({name,publicPolicy})],{type:'application/json'}))
 file.download=name+'.json';file.hidden=false
 statusLine('Awaiting approval · En attente')
 return publicPolicy
}
function fail(err){
 if(peer)peer.close()
 clearTimeout(resend);clearInterval(receiptTimer)
 working=true
 console.error(err)
 statusLine('Halted · Arrêt')
}
function receive(key,value){
 if(key==='lookup'){
   if(notices.has(value))peer.send('notice',notices.get(value))
   return
 }
 if(queue.length<64)queue.push([key,value])
}
async function activate(config,digest){
 if(peer||await shaHex(enc.encode(canon(config)))!==digest)throw Error('Commission mismatch')
 settings=config
 const {roster,providers,relays,profileDigest}=config
 profile=await work('bind_roster',roster,profileDigest)
 historyBundle.profile=profile
 enablePeers({...config,chain:profile.chain},operatorName.startsWith('seat-')?'validator':'observer')
 const topics=['cert','lookup']
 if(operatorName.startsWith('seat-'))topics.push('intent','round')
 if(operatorName==='sponsor')topics.push('request')
 if(operatorName.startsWith('witness-'))topics.push('sealed','partial')
 function join(){return new Bus(relays,profile.chain,topics,receive)}
 peer=join()
 document.getElementById('pause').hidden=false
 document.getElementById('pause').onclick=async()=>{
   const el=by('pause')
   if(!peer.stopped){
     peer.close();directPeer?.close();el.textContent='Reconnect · Reconnecter'
   }else{
     peer=join();await peer.connected()
     el.textContent='Disconnect · Déconnecter'
   }
 }
 await peer.connected()
 by('seed').hidden=operatorName!=='sponsor'
 statusLine('Connected · Connecté')
 tick()
}
function announce(key,value){
 clearTimeout(resend)
 const broadcast=()=>{
   peer.send(key,value)
   resend=setTimeout(broadcast,4500)
 }
 broadcast()
}
async function publish(cp){
 const {cid,copies}=await pinHistory(settings.providers,historyBundle)
 const note={cid,copies,chain:profile.chain,pin:profile.pin,head:cp.head,tip:cp.tip,height:cp.height,ids:cp.ids,requests:await Promise.all(historyBundle.seals.at(-1).native_block.body.transactions.map(x=>shaHex(enc.encode(canon(x.body)))))}
 notices.set('current',note)
 for(const id of [...note.requests,...cp.ids])notices.set(id,note)
 peer.send('notice',note)
 by('anchor').value=JSON.stringify(note);by('anchor').hidden=false
 statusLine('Pinned · Épinglé #'+cp.height+' × '+copies)
}
async function message(key,value){
 if(key==='cert'){
   if(value.h!==height+1)return
   const cp=await work('accept',value.seal,value.fragments)
   clearTimeout(resend);started=false;held=false;frame=''
   height=cp.height
   historyBundle.seals.push(value.seal);historyBundle.checkpoints.push(cp.checkpoint);historyBundle.receipts.push(cp.receipts)
   statusLine('Certified · Certifié #'+height)
   if(operatorName===settings.approvers[1]){
     clearInterval(receiptTimer)
     receiptTimer=setInterval(()=>peer.send('cert',value),9000)
   }
   if(settings.approvers.includes(operatorName))await publish(cp)
   else if(directPeer){
     // Serve only the public artifacts, after native witness and seal checks.
     const root={schema:'join-native-history-1',seals:[],checkpoints:[],receipts:[]}
     await directPeer.retainVerified(profile)
     root.profile=await rawCID(enc.encode(canon(profile)))
     for(const name of ['seals','checkpoints','receipts']){
       for(const obj of historyBundle[name])root[name].push(await rawCID(enc.encode(canon(obj))))
       await directPeer.retainVerified(historyBundle[name].at(-1))
     }
     await directPeer.retainVerified(root)
   }
   return
 }
 if(key==='request'&&height&&!started){
   const item=await work('permit',value)
   if(item.rejected)return
   started=true;announce('intent',item)
 }
 if(key==='intent'&&!held){
   const record=await work('admit',value)
   if(record.accepted)started=true
 }
 if(key==='sealed'&&operatorName===settings.approvers[0]&&!held&&value.h===height+1){
   const fragment=await work('attest',value.seal)
   if(fragment.rejected)return
   held=true;announce('partial',{...value,fragment})
 }
 if(key==='partial'&&operatorName===settings.approvers[1]&&value.h===height+1&&!held){
   if(value.fragment?.witness!==settings.approvers[0])return
   const second=await work('attest',value.seal,value.fragment)
   if(second.rejected)return
   held=true
   const proof={h:value.h,seal:value.seal,fragments:[value.fragment,second]}
   peer.send('cert',proof)
   await message('cert',proof)
 }
}
async function tick(){
 if(working)return
 working=true
 try{
   const frames=[]
   for(const [key,value] of queue.splice(0)){
     if(key==='round'){
       if(value.h===height+1&&typeof value.frame==='string')frames.push(value.frame)
     }else await message(key,value)
   }
   if(started&&!held&&operatorName.startsWith('seat-')){
     const result=await work('poll',frames)
     if(result?.seal){
       held=true;announce('sealed',{h:height+1,seal:result.seal})
     }else if(result&&(frame!==result.frame||Date.now()-lastFrame>2200)){
       frame=result.frame;lastFrame=Date.now()
       peer.send('round',{h:height+1,frame})
     }
   }
   working=false
   setTimeout(tick,125)
 }catch(e){fail(e)}
}
by('create').onclick=()=>{
 by('create').disabled=by('name').disabled=true
 enroll(by('name').value).catch(fail)
}
by('activate').onclick=async()=>{
 try{
   by('activate').disabled=true
   await activate(JSON.parse(await by('input').files[0].text()),by('pin').value.trim())
 }catch(e){fail(e)}
}
by('seed').onclick=async()=>{
 by('seed').disabled=true
 try{announce('intent',await work('permit'))}catch(e){fail(e)}
}
