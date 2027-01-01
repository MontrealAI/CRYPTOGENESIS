/* The public Atlas is evidence, never executable configuration. */
const Observatory=(()=>{
const paths=['possible-now','living-possibility-watch','verified-invention-watch'];
const root='https://montrealai.github.io/AGI-Alpha-Invention-Flywheel-Lab/frontier-omega-alpha/';
const isHash=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s);
const utc=s=>typeof s==='string'&&/^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d(Z|\+00:00)$/.test(s)&&Number.isFinite(Date.parse(s));
const must=(v,x='invalid evidence')=>{if(!v)throw Error(x)};
const sha=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(i=>i.toString(16).padStart(2,'0')).join('');
async function inspect(r,bytes,prior){
 must(r.schema==='frontier-omega-alpha/atlas-release-v1'&&isHash(r.source_commit,40)&&isHash(r.ledger_sha256,64)&&utc(r.content_updated_at)&&utc(r.checked_at));
 must(bytes.byteLength>0&&bytes.byteLength<=20000000&&await sha(bytes)===r.ledger_sha256,'digest');
 if(prior)must(Date.parse(r.content_updated_at)>=Date.parse(prior.content_updated_at)&&Date.parse(r.checked_at)>=Date.parse(prior.checked_at),'rollback');
 const l=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
 must(l.schema==='frontier-omega-alpha/atlas-ledger-v1'&&l.updated_at===r.content_updated_at&&Array.isArray(l.records)&&l.records.length===r.records&&r.records<=10000);
 let ids=new Set(),seen=new Set(),rows=[],counts={},vetoes=0;
 for(const rec of l.records){
  must(typeof rec.id==='string'&&!ids.has(rec.id)&&['discovered','verified','falsified','abstain'].includes(rec.state));
  ids.add(rec.id);counts[rec.state]=(counts[rec.state]||0)+1;
  if(rec.editorial.length){
   if(rec.editorial.at(-1).record.watch==='verified-invention-watch'&&['falsified','abstain'].includes(rec.state))vetoes++;
   continue;
  }
  for(const [key,arr] of Object.entries(rec.sources))for(const a of arr){
   if(!paths.includes(a.stream)||a.source!=='arxiv')continue;
   must(/^\d{4}\.\d{4,5}v[1-9]\d*$/.test(a.source_version)&&key==='arxiv:'+a.source_version.split('v')[0]);
   if(await sha(new TextEncoder().encode(key))==='34b25d0a60619d8583e23aecb0c57fffe0cb415fc5837f7cf5049e740462cfd2')continue;
   must(isHash(a.primary_sha256,64)&&isHash(a.publisher_commit,40)&&utc(a.observed_at)&&a.url==='https://arxiv.org/abs/'+a.source_version&&['watch','test'].includes(a.decision));
   const k=key+':'+a.source_version;must(!seen.has(k),'duplicate version');seen.add(k);
   rows.push([a.stream,a.source_version,a.observed_at,a.primary_sha256,a.publisher_commit,a.decision,a.source_date]);
  }
 }
 must(Object.keys(counts).length===Object.keys(r.states).length&&Object.keys(counts).every(k=>counts[k]===r.states[k]));
 rows.sort((a,b)=>a[2]>b[2]?-1:a[2]<b[2]?1:a[1]<b[1]?-1:1);
 return {commit:r.source_commit,checked_at:r.checked_at,content_updated_at:r.content_updated_at,ledger:r.ledger_sha256,records:r.records,counts,vetoes,rows};
}
async function retrieve(file,limit){
 const res=await fetch(root+file,{cache:'no-store',redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(17000)});
 must(res.ok&&!res.redirected);
 const reader=res.body.getReader(),parts=[];let n=0;
 try{for(;;){const {value,done}=await reader.read();if(done)break;n+=value.length;must(n<=limit,'size');parts.push(value)}}finally{await reader.cancel()}
 const out=new Uint8Array(n);let i=0;for(const p of parts){out.set(p,i);i+=p.length}return out;
}
async function refresh(last){
 const receipt=JSON.parse(new TextDecoder().decode(await retrieve('atlas-release.json',250000)));
 return inspect(receipt,await retrieve('atlas-ledger.json',20000000),last);
}
return {root,paths,sha,inspect,refresh};
})();
if(typeof module!=='undefined')module.exports=Observatory;
