'use strict'
const el=id=>document.getElementById(id)
const say=t=>el('status').textContent=t
const note=t=>{const p=document.createElement('pre');p.textContent=t;el('records').append(p)}
function need(ok){if(!ok)throw Error('Rejected')}
function canonical(o){
 if(Array.isArray(o))return '['+o.map(canonical).join(',')+']'
 if(o&&typeof o==='object')return '{'+Object.keys(o).sort().map(k=>canonical(k)+':'+canonical(o[k])).join(',')+'}'
 if(typeof o==='number')need(Number.isSafeInteger(o))
 return JSON.stringify(o).replace(/[\u007f-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))
}
const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('')
const hash=async b=>hex(await crypto.subtle.digest('SHA-256',b))
const bytes=o=>new TextEncoder().encode(canonical(o))
async function read(file,pin){
 const f=el(file).files[0];need(f&&f.size<16000000)
 const b=await f.arrayBuffer(), h=await hash(b)
 need(h===el(pin).value.trim())
 const s=new TextDecoder('utf-8',{fatal:true}).decode(b), data=JSON.parse(s)
 need(canonical(data)===s)
 return data
}
async function save(name,data){
 const b=bytes(data),h=await hash(b)
 const blob=new Blob([b],{type:'application/json'})
 const button=document.createElement('button')
 button.id='save-'+name
 button.textContent='Download '+name+'.json'
 const group=document.createElement('div')
 const feedback=document.createElement('small')
 feedback.setAttribute('aria-live','polite')
 button.onclick=()=>{
  try{
   const a=document.createElement('a')
   a.download=name+'.json'
   a.href=URL.createObjectURL(blob)
   setTimeout(()=>URL.revokeObjectURL(a.href),60000)
   a.click()
   feedback.textContent='Check your downloads. You can save the same bytes again without signing.'
  }catch{
   feedback.textContent='Download failed. Keep this tab open and use this download button again.'
  }
 }
 group.append(button,feedback)
 el('records').prepend(group)
 note(name+'.json · SHA-256\n'+h)
}
let wallet,msg,owner,nextid
async function receipt(parts,id){
 const w=role()
 try{return await w('receipt',parts,msg.pins,id)}finally{w.close()}
}
function step(id,from,to,work){
 el(id).onclick=async()=>{
  if(el(id).disabled||el(from).hidden)return
  el(id).disabled=true;say('Checking locally…')
  try{await work();el(from).hidden=true;if(to)el(to).hidden=false}
  catch{wallet?.close();el('secret').value='';say('Stopped. Verification or processing failed. Do not repeat a signed payment. Preserve public evidence for review.')}
 }
}
step('open','load','recover',async()=>{
 msg=await read('original','pin')
 const {pins,latest,parts,txid,check}=msg
 need(await hash(bytes(pins))===el("anchor").value.trim())
 need(pins.height===1&&check.height===3&&check.amount===7&&check.fee===9&&check.to==='recipient')
 need(canonical(latest)===canonical({...pins,height:3,tip:check.tip,head:await hash(bytes(JSON.parse(parts.checkpoints[2])))}))
 need(canonical(await receipt(parts,txid))===canonical(check))
 note('Verified · Block 3 · 7 TEST\n'+txid+'\nAnchor SHA-256\n'+await hash(bytes(pins)))
 wallet=role();await wallet('recover',parts,latest);say('Original receipt verified. Restore on this device.')
})
step('unlock','recover','send',async()=>{
 let s=el('secret').value;el('secret').value=''
 need(/^[a-f0-9]{64}$/i.test(s))
 const key=Uint8Array.from(s.match(/../g),v=>parseInt(v,16));s=''
 try{need(await wallet('unlock',key,msg.pins.chain))}finally{key.fill(0)}
 owner=await wallet('restore_owner')
 need(owner.owner===msg.check.sender&&owner.balance===84&&owner.nonce===1)
 say('Recovered · 84 TEST · nonce 1')
})
step('pay','send','finish',async()=>{
 const fresh=await wallet('send','recipient',5)
 nextid=await wallet('identify',fresh);wallet.close()
 need(nextid&&nextid!==msg.txid)
 await save('payment',{owner,fresh,nextid})
 say('Signed only. Download payment.json and transfer it to the first device and compare its digest.')
})
step('verify','finish',null,async()=>{
 const {parts,tip}=await read('result','endpin')
 const r=await receipt(parts,nextid)
 need(r.id===nextid&&r.height===4&&r.sender===owner.owner&&r.amount===5&&r.fee===9&&r.to==='recipient'&&r.tip===tip&&r.signed===3)
 need(canonical(await receipt(parts,msg.txid))===canonical(msg.check))
 need(parts.checkpoints.length===4&&await hash(bytes(JSON.parse(parts.checkpoints[2])))===msg.latest.head)
 const reader=role()
 try{
  const rows=await reader('recover',parts,{...msg.pins,height:4,tip,head:await hash(bytes(JSON.parse(parts.checkpoints[3])))})
  const row=rows[3], prev=rows[2]
  need(rows.length===4&&row.ids.length===1&&row.ids[0]===nextid&&row.fees===9)
  need(row.certificate.join(',')==='seat-b,seat-c,seat-d'&&prev.certificate.join(',')==='seat-a,seat-b,seat-c')
  need(canonical(row.accounts[owner.owner])==='[70,2]'&&canonical(prev.accounts[owner.owner])==='[84,1]')
  need(row.accounts.recipient[0]===14&&prev.accounts.recipient[0]===9&&row.accounts.fees[0]===41&&prev.accounts.fees[0]===32)
  need(Object.values(row.accounts).reduce((sum,a)=>sum+a[0],0)===10000)
 }finally{reader.close()}
 await save('verified',r);say('Both receipts verified · Block 4 · 70 TEST remaining · Download verified.json')
 note('Recipient 14 TEST · Fee 9 TEST · Supply 10,000 TEST · B/C/D')
 note('Second payment\n'+nextid)
})
