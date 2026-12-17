// Test-only no-wallet viewer or separate disposable holder, one browser context per role.
let w,state,cfg,view,lastProof,backupKey,box,iv,activeID,walletEnabled=false
const pageID=crypto.randomUUID()
const recorded=[]
async function openClient({anchor,restore=false,holder=false,selected=null,backup=null,passphrase=null}){
 walletEnabled=holder
 cfg={pins:anchor,providers:[location.origin]}
 const binding=enc.encode(anchor.chain)
 if(backup&&(!holder||restore||backupKey))throw Error('Backup requires a new holder')
 if(holder&&!restore){
  const seed=backup?await importedSeed(anchor,backup,passphrase,selected):crypto.getRandomValues(new Uint8Array(32))
  try{
   backupKey=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt'])
   iv=crypto.getRandomValues(new Uint8Array(12))
   box=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:binding},backupKey,seed)
  }finally{seed.fill(0)}
 }
 w=role()
 state=cursor()
 if(holder){
  const seed=new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv,additionalData:binding},backupKey,box))
  try{await w('unlock',seed,anchor.chain)}finally{seed.fill(0)}
 }
 return observe({live:holder,selected})
}
async function observe(options={}){
 const hint=await jsonRead('/tip')
 if(hint.pending&&!recorded.includes(hint.pending)){
  document.body.textContent='Pending '+hint.pending
  activeID=hint.pending
  return {pending:activeID,pageID}
 }
 view=await streamTo(w,state,cfg,hint.root,options)
 const events=await w('events')
 if(new Set(events.map(e=>e.txid)).size!==events.length||
    recorded.some((id,i)=>events[i]?.txid!==id))throw Error('Viewer prefix mismatch')
 const added=events.slice(recorded.length)
 if(activeID&&!added.some(e=>e.txid===activeID))throw Error('Pending transaction absent')
 activeID=null
 recorded.push(...added.map(e=>e.txid))
 document.body.textContent=events.map(e=>'Finalized #'+e.height+' '+e.txid).join('\n')
 return {pageID,height:view.height,added:added.map(e=>e.txid),head:view.tip,
         holder:walletEnabled&&view.known?{address:view.address,balance:view.balance,nonce:view.nonce}:null,
         proof:view.found?.settlement??null,last:events.at(-1).proof}
}

// TEST harness only: use the wallet's v1 encrypted export envelope, not a retained wrapping key.
const backupAAD=anchor=>enc.encode('JOIN-1 TEST backup v1 / '+anchor.chain)
const toHex=bytes=>Array.from(bytes,v=>v.toString(16).padStart(2,'0')).join('')
const fromHex=hex=>Uint8Array.from(hex.match(/../g),v=>parseInt(v,16))
async function backupCipher(passphrase,salt){
 if(typeof passphrase!=='string'||passphrase.length<16||passphrase.length>1024)throw Error('Invalid backup passphrase')
 const material=await crypto.subtle.importKey('raw',enc.encode(passphrase),'PBKDF2',false,['deriveKey'])
 return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',iterations:600000,salt},material,
   {name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
async function exportHolder(anchor,id,passphrase){
 if(cfg.pins.chain!==anchor.chain||!recorded.includes(id)||!(/^[a-f0-9]{64}$/.test(id)))throw Error('Missing verified receipt')
 const salt=crypto.getRandomValues(new Uint8Array(16)),nonce=crypto.getRandomValues(new Uint8Array(12))
 const cipher=await backupCipher(passphrase,salt)
 const seed=new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv,additionalData:enc.encode(anchor.chain)},backupKey,box))
 const bytes=new Uint8Array(64)
 try{
  bytes.set(seed);bytes.set(fromHex(id),32)
  const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv:nonce,additionalData:backupAAD(anchor)},cipher,bytes)
  return {version:1,salt:toHex(salt),iv:toHex(nonce),box:toHex(new Uint8Array(encrypted))}
 }finally{seed.fill(0);bytes.fill(0)}
}
async function importedSeed(anchor,backup,passphrase,id){
 if(backup?.version!==1||!(/^[a-f0-9]{32}$/.test(backup.salt))||
    !(/^[a-f0-9]{24}$/.test(backup.iv))||!(/^[a-f0-9]{160}$/.test(backup.box))||
    !(/^[a-f0-9]{64}$/.test(id)))throw Error('Invalid encrypted backup')
 const cipher=await backupCipher(passphrase,fromHex(backup.salt))
 const plain=new Uint8Array(await crypto.subtle.decrypt(
   {name:'AES-GCM',iv:fromHex(backup.iv),additionalData:backupAAD(anchor)},cipher,fromHex(backup.box)))
 try{
  if(toHex(plain.subarray(32))!==id)throw Error('Backup receipt mismatch')
  return plain.slice(0,32)
 }finally{plain.fill(0)}
}
