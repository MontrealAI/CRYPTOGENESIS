"""Build the self-renewing TEST room separately from all historical origins."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from window.build import build, update

HERE=Path(__file__).resolve().parent


def assemble(kit,site):
    if site.exists():
        raise ValueError('Use an empty destination')
    if json.loads((HERE.parent/'window/evidence/kit.json').read_bytes())!={
            str(p.relative_to(kit)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in kit.rglob('*') if p.is_file()}:
        raise ValueError('Unexpected base kit')
    (site/'.openai').mkdir(parents=True)
    (site/'.openai/hosting.json').write_text('{}')
    build(kit,site,'0'*64)
    client=site/'client'
    (site/'dist/client').rename(client)
    shutil.rmtree(site/'dist')
    shutil.rmtree(site/'.openai')
    def change(name,a,b):
        p=client/name
        p.write_text(update(p.read_text(),a,b))
    def between(name,a,b,replacement):
        p=client/name
        s=p.read_text()
        start=s.index(a)
        p.write_text(s[:start]+replacement+s[s.index(b,start):])
    def append(name,source):
        with (client/name).open('a') as f:
            f.write('\n'+(HERE/source).read_text())
    append('field.py','fresh.py')
    append('room.js','renew.js')
    change('room.js','||f.entries.length>=40','')
    change('room.js','n>0&&n<=40','n>0')
    change('room.js','STANDING,PILOT,PILOT_ROOT,health','STANDING,health')
    change('mesh.js','||root.seals.length>40','')
    change('watch.js',"f.entries.length<=40","f.entries.length>0")
    change('watch.js','let w=null,state,latest,seen=new Set()', 'let w=null,state,latest,seen=new Set(),renewed=null')
    change('watch.js','function release(){w?.close();w=null;state=null}', 'function release(){w?.close();w=null;state=null;renewed=null}')
    change('watch.js','if(verifiedTip&&root===verifiedTip)','if(w&&verifiedTip&&root===verifiedTip)')
    between('watch.js','   lease=f\n   const track=',"   if(health(lease,Date.now(),deadline)!=='ready')release()", """   if(health(f,Date.now())==='ready'&&renewed!==verifiedTip+f.renewal){
    disable();lease=null
    deadline=1000*await w('renew_room',await credential(f))
    renewed=verifiedTip+f.renewal
   }
   lease=f
""")
    change('watch.js',"   if(health(lease,Date.now(),deadline)!=='ready')release()","   if(health(lease,Date.now(),deadline)!=='ready')disable()")
    change('watch.js',"   const pending=hashID(f.pending)?f.pending:null",
           "   const pending=health(f,Date.now())==='ready'&&hashID(f.pending)?f.pending:null")
    change('watch.js',"   release();waiting=true;lease=null;disable();status(paused)",
           "   release();waiting=true;lease=null;disable();el('pending').hidden=true;status(paused)")
    change('watch.js','Four validators share one host.','Three active signers share one host.')
    change('watch.js','Quatre validateurs partagent le même hôte.','Trois signataires actifs partagent le même hôte.')
    change('watch.js','This room is for a separate TEST session. The original archive is always separate.','Checking the TEST network identity.')
    change('watch.js','Cette salle est réservée à une séance TEST distincte des archives originales.','Vérification de l’identité du réseau TEST.')
    p='phone.js'
    between(p,'async function sync(cid){'," pending=await store('pending')",(HERE/'sync.js').read_text())
    between(p,'  allow(Date.now()<cfg.expiry)', '  await access(fn)',"  if(fn!==saveLocalBackup)await refreshLease()\n")
    between(p,' setInterval(()=>{if(!document.hidden','\n}\nconst examples=',""" async function renew(){
  if(!document.hidden&&!busy){
   try{
    await refreshLease()
    if(view)await run(async()=>{await sync();if(pending)say('stuck');else if(msg==='closed')say('')})
    else if(msg==='closed')say('')
   }catch{say('closed')}
  }
  setTimeout(renew,Math.max(1200,Math.min(20000,(cfg.expiry-Date.now())/2)))
 }
 setTimeout(renew,2000)
 document.addEventListener('visibilitychange',()=>{if(document.hidden)clearPrivate();else if(view&&!busy)$('refresh').click()})
 window.addEventListener('pagehide',clearPrivate)""")
    change(p,"'TEST · Refresh access by ','TEST · Renouveler l’accès avant '","'TEST · Automatic access renewal · ','TEST · Renouvellement automatique · '")
    change(p,"'Window closed · Do not resend.','Séance terminée · Ne renvoyez rien.'","'Finality paused · Do not resend.','Finalité suspendue · Ne renvoyez rien.'")
    change(p,"if(pending.lookupOnly||(!grant&&pending.sent))","if(pending.lookupOnly||pending.sent)")
    change(p,"if(!grant){pending.sent=true;await store('pending',pending)}","pending.sent=true;await store('pending',pending)")
    change(p,"say(grant?'grant':'pending')","say('start')")
    change(p,"say(item?'renewed':'grant')","say('start')")
    change(p,"channel.onqueued=id=>{if(pending?.id===id)say('waiting')}","""channel.onqueued=async id=>{
  if(pending?.id===id){pending.queued=true;await store('pending',pending);say('waiting')}
 }""")
    pp=client/p
    pp.write_text(pp.read_text().replace("pending?.id?t('pending')","pending?.queued?t('pending')").replace("Pending · Recheck this request.","Unconfirmed · Check this request.").replace("En attente · Revérifiez cette demande.","Sans confirmation · Revérifiez cette demande."))
    change('network.js','const until=Math.min(config.expiry,Date.now()+ms)','const until=Date.now()+ms')
    change('network.js','   channel.onqueued?.(id)',"""   const ack=await r.json()
   if(ack.queued!==id&&ack.known!==id)throw Error('Unconfirmed')
   await channel.onqueued?.(id)""")
    change('network.js','   const current=data.entries.at(-1).cid',"""   if(health(data,Date.now())!=='ready')throw Error('Paused')
   config.expiry=data.until
   const current=data.entries.at(-1).cid""")
    change(p,"say('waiting');await sync(await channel.find", "say(pending.queued?'waiting':'stuck');await sync(await channel.find")
    change(p,"welcome:['Your TEST wallet','Votre portefeuille TEST']", "welcome:['My wallet','Mon portefeuille']")
    change(p,"'Choose how to start. Only use valueless TEST here.','Choisissez comment commencer. Utilisez uniquement des TEST sans valeur.'","'Get 100 TEST, send a payment and verify the receipt. TEST has no monetary value.','Obtenez 100 TEST, envoyez un paiement et vérifiez le reçu. Les TEST sont sans valeur monétaire.'")
    change(p," $('lang').textContent=fr?'EN':'FR'", " $('lang').textContent=fr?'EN':'FR'\n $('back').textContent=tr('Watch live','Suivre en direct')")
    change(p,' B · HTTPS ↓ ',' B · ↓ ')
    change(p,'  const next=await channel.find','  await channel.find')
    change(p,"say('verifying');await sync(next)", "say('verifying');await sync()")
    change('watch.js'," el('pilot').hidden=true"," el('pilot').hidden=true\n text('progress',t('TEST only · General contracts and public governance are disabled.','TEST uniquement · Les contrats généraux et la gouvernance publique sont désactivés.'))\n el('progress').hidden=false")
    between('wallet.html','<label for="terms"','<button id="previewJob"',
            '<p id="jobHint"></p><datalist id="jobIDs"></datalist><div id="jobFields"></div>')
    change(p," job_dispute:{job:'',challenge:''},job_accept:{job:'',spec:'',evidence:'',verdict:''},\n job_settle:{job:''},job_cancel:{job:''},job_refund:{job:''}",
           " job_accept:{job:'',spec:'',evidence:'',verdict:''},job_settle:{job:''}")
    between(p,"$('terms').oninput","$('previewJob').onclick",(HERE/'jobs.js').read_text())
    change(p," $('action').disabled=$('terms').disabled=busy",""" $('action').disabled=busy
 $('jobIDs').replaceChildren(...Object.keys(view.jobs).map(id=>new Option(id,id)))
 for(const input of $('jobFields').querySelectorAll('input'))input.disabled=busy
 if(!$('job-job').value&&$('job-expires'))$('job-expires').value=view.height+24
 fillJob()""")
    change(p," document.documentElement.lang=fr?'fr':'en'"," document.documentElement.lang=fr?'fr':'en'\n translateJob()")
    change(p,"try{terms=JSON.parse($('terms').value)}","try{terms=await jobTerms(action)}")
    change(p," let terms"," const action=$('action').value\n let terms")
    change(p," const action=$('action').value\n quote=await", " quote=await")
    sums={str(p.relative_to(client)):hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(client.rglob('*')) if p.is_file()}
    (site/'build.json').write_text(json.dumps(sums,sort_keys=True,indent=2)+'\n')
    print('Client',hashlib.sha256((site/'build.json').read_bytes()).hexdigest())


if __name__=='__main__':
    assemble(*map(Path,sys.argv[1:]))
