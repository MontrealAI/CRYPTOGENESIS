(()=>{
'use strict';
const get=id=>document.getElementById(id), state=get('build-status'), save=get('save-book'), local=location.protocol==='file:';
const say=(a,b)=>document.documentElement.lang.startsWith('fr')?b:a;
const volumes=['Millennium-v1.zip','Millennium-Frames.zip','Living-Frontier-v1.zip','Millennium-Frontier.zip'];
const un64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const digest=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await b.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('');
const origin='https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/1b2aa4ce0dc525e5ba682e8572c3769ed50ba0cd/research/millennium_fast/v1/download/';
const path=new URL('.',location.href);
async function read(url){
 for(let n=0;n<3;n++){
  try{
   const r=await fetch(url,{credentials:'omit',signal:AbortSignal.timeout(60000)});
   if(!r.ok)throw Error('HTTP '+r.status);return await r.blob()
  }catch(e){if(n===2)throw e;await new Promise(r=>setTimeout(r,700*(n+1)))}
 }
}
async function assemble(target){
 const plan=JSON.parse(await (await read(new URL('Collection.json',path))).text());
 const expected=(await (await read(new URL('Collection-SHA256.txt',path))).text()).trim().split('\n');
 const hashes=new Map(expected.map(line=>line.split('  ').reverse()));
 const memo=new Map();
 const book='Millennium-Collection.zip';
 async function member(name){
  if(memo.has(name))return memo.get(name);
  if(!hashes.has(name))throw Error('manifest '+name);
  const rule=plan.entries[name];let payload;
  if(rule.parts){
   if(!volumes.includes(name))throw Error('unexpected volume');
   const parts=[];
   for(let n=1;n<=rule.parts;n++){
    state.textContent=name+'  ·  '+n+' / '+rule.parts;
    parts.push(await read(origin+name+'.'+String(n).padStart(2,'0')))
   }
   payload=new Blob(parts)
  }else if(rule.inside){
   const container=await member(rule.inside);
   const data=container.slice(rule.start,rule.start+rule.length);
   payload=rule.compressed?await new Response(data.stream().pipeThrough(new DecompressionStream('deflate-raw'))).blob():data
  }else if(rule.copy)payload=await member(rule.copy);
  else if(rule.inline)payload=new Blob([un64(rule.inline)]);
  else{
   if(!/^[\w.-]+$/.test(name))throw Error('invalid filename');
   payload=await read(new URL(name,path))
  }
  if(await digest(payload)!==hashes.get(name))throw Error('SHA-256 '+name);
  memo.set(name,payload);return payload
 }
 if(target!==book)return {blob:await member(target),hash:hashes.get(target)};
 const chunks=[];
 for(const name of plan.order)chunks.push(un64(plan.entries[name].header),await member(name));
 chunks.push(un64(plan.end));state.textContent=say('Verifying the ZIP…','Vérification du ZIP…');
 const blob=new Blob(chunks,{type:'application/zip'}),hash=await digest(blob);
 if(hash!==hashes.get(book))throw Error('SHA-256 '+book);
 return {blob,hash}
}
let active=false;
async function storeFile(name){
 if(active)return;
 active=true;save.disabled=true;state.dataset.state='loading';state.textContent=say('Preparing…','Préparation…');
 try{
  const {blob,hash}=await assemble(name);
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),120000);
  state.textContent=name+' · '+blob.size+' · SHA-256 '+hash;
  state.dataset.state='ok'
 }catch(e){state.dataset.state='error';state.textContent=say('No file saved. Retry or use the source guide. ','Aucun fichier enregistré. Réessayez ou consultez le guide. ')+e.message}
 finally{save.disabled=false;active=false}
}
for(const name of volumes){
 const b=document.createElement(local?'a':'button');b.textContent=name;
 if(local)b.href=name;else b.onclick=()=>storeFile(name);
 get('volumes').append(b)
}
if(local){
 save.hidden=true;
 const link=document.querySelector('a[href="Collection-SHA256.txt"]');link.href='Collection-files.sha256';
 for(const a of document.querySelectorAll('[data-volume]'))a.href=a.dataset.volume;
 state.textContent=say('Offline edition · Companion files are in the extracted collection.','Édition hors ligne · Les fichiers se trouvent dans la collection extraite.')
}else{
 save.onclick=()=>storeFile('Millennium-Collection.zip');
 for(const a of document.querySelectorAll('[data-volume]'))a.onclick=e=>{e.preventDefault();location.hash='collection';storeFile(a.dataset.volume)}
}
})();
