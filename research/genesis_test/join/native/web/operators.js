const el=id=>document.getElementById(id)
const strings={
 title:['Join in browser','Rejoindre dans le navigateur'],
 intro:['Inspect a certified TEST history. Verification stays on this device.','Vérifiez un historique TEST certifié sur cet appareil.'],
 mode:['READ ONLY  /  LOCAL','LECTURE SEULE  /  LOCAL'],
 fileLabel:['Verify history','Vérifier l’historique'],
 save:['Save history','Enregistrer'],
 local:['Browser validator lab','Laboratoire de validation'],
 scope:['Run four disposable TEST validators here. This creates a fresh local chain and tests a payment, a pause and a replacement. Closing the page permanently ends signing.','Lancez quatre validateurs TEST temporaires sur cet appareil. La chaîne locale permet de tester un paiement, une pause et un remplacement. Fermer la page met fin à la signature.'],
 start:['Run local TEST validators','Lancer les validateurs TEST locaux'],
 limits:['Valueless TEST · Local evidence only. The file supplies its own trust anchors. Authenticate them separately.','TEST sans valeur · Preuve locale. Le fichier fournit ses propres points de confiance. Authentifiez-les séparément.'],
 idle:['Live finality paused','Finalité en pause'],
 checking:['Checking signatures and state…','Vérification des signatures et de l’état…'],
 running:['Generating disposable keys…','Création de clés temporaires…'],
 Pending:['Two seats active · Payment pending','Deux sièges actifs · Paiement en attente'],
 fail:['Stopped · Verification incomplete','Arrêt · Vérification incomplète'],
 done:['History verified · Live finality paused','Historique vérifié · Finalité en pause'],
 block:['Certified block','Bloc certifié'],
 lab:['LOCAL TEST  /  ONE DEVICE','TEST LOCAL  /  UN APPAREIL']
}
let fr=Number(navigator.language.startsWith('fr')),state='idle',running=false,busy=false
const t=k=>strings[k][fr]
function draw(){
 document.documentElement.lang=fr?'fr':'en'
 el('lang').textContent=fr?'EN':'FR'
 for(const k of Object.keys(strings))if(el(k))el(k).textContent=t(k)
 el('mode').textContent=t(running?'lab':'mode')
 el('state').textContent=typeof state==='number'?t('block')+' '+state:t(state)
 el('start').disabled=el('archive').disabled=busy
}
el('lang').onclick=()=>{fr=1-fr;draw()}
async function check(make){
 if(busy)return
 busy=true;running=!!make;state=make?'running':'checking';draw()
 el('save').hidden=true;el('receipt').textContent=''
 let reader
 try{
   let data
   if(make){
     data=(await lab(msg=>{
       if(msg.startsWith('Certified '))state=Number(msg.split(' ')[1])
       if(msg==='Pending')state=msg
       draw()
     })).history
   }else{
     const file=el('archive').files[0]
     if(!file||file.size>16*1024*1024)throw Error('File size')
     data=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())
   }
   running=false;state='checking';draw()
   reader=role()
   const {rows,tip}=await reader('inspect',make?JSON.stringify(data):data)
   const last=rows.at(-1)
   el('receipt').textContent=['#'+rows.length+'   '+tip.slice(0,20)+'…',
     ...Object.entries(last.accounts).map(([n,v])=>n.padEnd(15)+String(v[0]).padStart(6)+' TEST')].join('\n')
   if(make){
     el('save').href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}))
     el('save').hidden=false
   }
   state='done'
 }catch(e){state='fail';console.error(e)}
 finally{reader?.close();busy=false;running=false;el('archive').value='';draw()}
}
el('fileLabel').onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();el('archive').click()}}
el('start').onclick=()=>check(true)
el('archive').onchange=()=>check(false)
draw()
