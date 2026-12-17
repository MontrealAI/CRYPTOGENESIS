const L=ledger(), $=id=>document.getElementById(id)
const script=URL.createObjectURL(new Blob([ledger.toString(),'\n(',peer.toString(),')()'],{type:'text/javascript'}))
function actor(){
  const w=new Worker(script)
  const calls=[]
  w.onmessage=e=>{const [ok,no]=calls.shift();e.data.refused?no(Error('Refused')):ok(e.data.value)}
  return {close:()=>w.terminate(),call:(...args)=>new Promise((ok,no)=>{
    calls.push([ok,no]); w.postMessage(args)
  })}
}
const peers=Array.from({length:6},actor)
let proof,pin,head,live=true
async function start(){
  const keys=await Promise.all(peers.map((p,i)=>p.call('create',i<2?'wallet':'voter')))
  const g=[L.scope,keys.slice(0,2),keys.slice(2)]
  pin=await L.hash(g)
  proof=[g,[]]
  L.need((await Promise.all(peers.map(p=>p.call('bind',g)))).every(v=>v===pin))
  head=await L.replay(proof,pin)
  $('pin').textContent=pin
}
async function settle(from,n){
  const pay=await peers[from].call('pay',proof,n)
  const votes=await Promise.all(peers.slice(2).map(p=>p.call('vote',proof,pay)))
  const next=[proof[0],[...proof[1],[pay,votes]]]
  const state=await L.replay(next,pin)
  const results=await Promise.all(peers.map(p=>p.call('commit',next)))
  L.need(results.every(([tip])=>tip===state.tip))
  proof=next
  head=state
}
const fr=navigator.language.startsWith('fr')
const lang=(en,frCA)=>fr?frCA:en
document.documentElement.lang=fr?'fr-CA':'en'
$('description').textContent=lang('Private experiment · 2 wallets and 4 voters in this browser. No monetary value. Closing destroys all signing keys.','Essai privé · 2 portefeuilles et 4 votants dans ce navigateur. Sans valeur monétaire. La fermeture détruit toutes les clés de signature.')
$('save').textContent=lang('Save public proof','Enregistrer la preuve publique')
$('close').textContent=lang('End session','Terminer la session')
$('info').textContent=lang('Session fingerprint · Keep separately to verify a saved copy.','Empreinte de la session · Conservez-la séparément pour vérifier une copie.')
function draw(){
  $('balances').textContent='Alice '+head.balance[0]+' TEST · Bob '+head.balance[1]+' TEST'
  $('status').textContent=head.height?lang('Verified in this browser · Block ','Vérifié dans ce navigateur · Bloc ')+head.height:lang('Ready · New disposable session','Prêt · Nouvelle session temporaire')
  $('history').replaceChildren(...proof[1].map(([p,v],i)=>{
    const row=document.createElement('li')
    row.textContent=(p[0][3]?'Bob → Alice':'Alice → Bob')+' · '+p[0][5]+' TEST · '+v.length+'/4'
    return row
  }))
  $('send').disabled=!live||head.height>=32
  $('save').disabled=!head.height
}
$('send').onclick=async()=>{
  $('send').disabled=true
  try{await settle(head.height%2,3);draw()}
  catch{end();$('status').textContent=lang('Payment unconfirmed. Session ended.','Paiement non confirmé. Session terminée.')}
}
$('save').onclick=()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(proof)],{type:'application/json'}))
  a.download='browser-test.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),15000)
}
function end(){
  live=false
  peers.forEach(p=>p.close())
  $('send').disabled=true
  $('status').textContent=lang('Session ended · Historical evidence only','Session terminée · Preuve historique seulement')
}
$('close').onclick=end
$('send').textContent=lang('Send 3 TEST · Alternate direction','Envoyer 3 TEST · Alterner le sens')
start().then(draw).catch(()=>{end();$('status').textContent=lang('Unable to start. Use a browser with Ed25519 support.','Démarrage impossible. Utilisez un navigateur compatible avec Ed25519.')})
$('file').onchange=async()=>{
  const file=$('file').files[0],expected=$('expected').value.trim()
  $('file').disabled=true
  $('checked').textContent='…'
  try{
    L.need(file.size<=65536)
    const saved=JSON.parse(await file.text())
    const state=await L.replay(saved,expected)
    L.need(state.height>0)
    $('checked').textContent=lang('Historical proof verified · Block ','Preuve historique vérifiée · Bloc ')+state.height+' · Alice '+state.balance[0]+' TEST · Bob '+state.balance[1]+' TEST'
  }catch{
    $('checked').textContent=lang('Unverified. Check the fingerprint and file.','Preuve non vérifiée. Vérifiez l’empreinte et le fichier.')
  }finally{
    $('file').value=''
    $('file').disabled=false
  }
}
