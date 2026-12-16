"""Derive an isolated payments candidate from the exact #200 route client."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
PARENT = 'fd2af96284cb27fa888d6cb5aa7851a2bbd0acf570996217a9f61a7ee1c036b9'
LEGACY = 'bafkreihhi4wfhoqie7ztzqgsimxegrmjtmaemjqavkavrj2agqde3noqsa'
H96 = 'bafkreigg4btqr4nsqs4xh7vedxo4d55cccoogdh47i6ydryhxvjde5uyra'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    rows = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError('Link in web tree')
        if p.is_file():
            rows[p.relative_to(root).as_posix()] = sha(p.read_bytes())
    return (json.dumps(rows, sort_keys=True, indent=2)+'\n').encode()


def build(source, dest):
    if sha(inventory(source)) != PARENT:
        raise ValueError('Unexpected route client')
    shutil.copytree(source, dest)

    def edit(name, old, new, end=None):
        p = dest/name
        s = p.read_text()
        if s.count(old) != 1:
            raise ValueError((name, old, s.count(old)))
        if end:
            i = s.index(old)
            s = s[:i]+new+s[s.index(end, i+len(old)):]
        else:
            s = s.replace(old, new)
        p.write_text(s)

    # Permit the two known pre-registry payment archives for historical reads only.
    edit('field.py', "or 'evolution_registry' not in data['genesis']",
         "or ('evolution_registry' not in data['genesis'] and pins['cid'] not in ('"+H96+"', '"+LEGACY+"'))")
    edit('field.py', "action=p.get('action',p.get('stage',tx['kind'])),",
         "kind=tx['kind'], action=p.get('action',p.get('stage',tx['kind'])),")
    with (dest/'field.py').open('a') as f:
        f.write('\n'+(HERE/'payments.py').read_text())
    edit('worker.js', "    if(['seat','enroll_role'].includes(data[0])){",
         "    if(!['unlock','begin_stream','feed','finish_stream','events','renew_room',\n"
         "      'wallet_history','wallet_view','send','grant','identify'].includes(data[0]))throw Error('Read or pay only')\n",
         "    const py=await ready")
    edit('room.js', '!(n>0)', '!(n>0&&n<=512)')
    edit('discovery.js', 'if(active>=6)await', "ok(queue.length<24,'Busy');if(active>=6)await")
    edit('discovery.js', '  const d=response.body', '  return authenticate(response)\n }\n async function authenticate(response){\n  const d=response.body')
    edit('discovery.js','ok(integer(d.height)&&cid(d.root))','ok(integer(d.height)&&d.height<=512&&cid(d.root))')
    edit('discovery.js', '  return d\n }', '  return response\n }')
    edit('discovery.js','  const list=all.filter(Boolean)',"""  // A stored envelope can replace an unavailable directory only while valid.
  const cacheKey=versionKey+':signed'
  if(!all.some(Boolean)){
   try{all.push(await authenticate(JSON.parse(localStorage.getItem(cacheKey))))}catch{}
  }
  const list=all.filter(Boolean).map(x=>x.body)""")
    edit('discovery.js','   localStorage.setItem(versionKey,canon(best))',
         "   localStorage.setItem(versionKey,canon(best))\n   localStorage.setItem(cacheKey,canon(all.find(x=>x?.body===best)))")
    edit('discovery.js','ok(Array.isArray(f.entries)&&','ok(Array.isArray(f.entries)&&f.entries.length<=512&&')
    edit('discovery.js',"  if(path==='/feed/'+room){","  if(path==='/feed/'+room){\n   gateway=null")
    edit('watch.js',"verify:['Verify','Vérifier']","verify:['Verify a receipt','Vérifier un reçu']")
    edit('watch.js',"join:['Join TESTnet','Rejoindre le réseau TEST']","join:['Join TEST','Rejoindre TEST']")
    edit('watch.js'," const cfg=await validateSession(x.session,x.room)",
         " const cfg=await validateSession(x.session,x.room)\n requireStream(x.room===routes.status().room,'Wrong TEST network')")
    edit('watch.js','const max=48*1024*1024','const max=96*1024*1024')
    edit('watch.js',"text('progress',t('TEST only", """text('progress',t('Private TEST · Payments only. Jobs and governance are disabled.',
  'Essai privé · Paiements uniquement. Mandats et gouvernance désactivés.'))
 ""","el('progress').hidden")
    edit('wallet.html','<script src="phone.js">','<script src="stream.js"></script><script src="phone.js">')
    wallet(edit)
    return inventory(dest)


def wallet(edit):
    def change(before, after, end=None):
        edit('phone.js',before,after,end)
    change("const dictionary={", """const dictionary={
 superseded:['Another claim used this sponsor nonce. Your request did not settle. Select Get TEST for a new request.',
 'Une autre demande a utilisé ce numéro du commanditaire. Votre demande n’a pas abouti. Sélectionnez Obtenir des TEST pour une nouvelle demande.'],""")
    change("const memo=new Map(),scope=", "const scope=")
    change("async function read(cid", (HERE/'wallet.js').read_text()+'\n', 'async function resume()')
    change("async function verify(p){\n if(!p||busy)return\n busy=true;draw();say('verifying')\n try{", '', 'async function copy(value)')
    change(" worker?.close();worker=role()", """ stopReader()
 root=null
 await sync(false)
 if(!writable())return
"""," if(pending)say('stuck')\n else if(msg==='start')")
    change(" if(fn!==saveLocalBackup)await refreshLease()", " if(fn!==saveLocalBackup&&view)await refreshLease()")
    change(" const lease=await jsonRead('/feed/'+scope)", " const lease=await jsonRead('/feed/'+scope).catch(()=>null)")
    change(" if(health(lease,Date.now())!=='ready'){say('closed');return}\n cfg.expiry=lease.until||cfg.expiry\n allow(cfg.expiry>Date.now()&&cfg.pins.height===1", """ pause()
 if(health(lease,Date.now())!=='ready')say('closed')
 allow(cfg.pins.height===1""")
    change("!await store('pending'));say('')","!await store('pending'));say(msg==='closed'?'closed':'')")
    change(" say('ready')\n})", " say(writable()?'ready':'closed')\n})")
    change(" say(pending?'stuck':view.known?'saved':'absent')",
           " say(!writable()?'closed':pending?'stuck':view.known?'saved':'absent')")
    change(" $('origin').textContent=t(source)", """ $('origin').textContent=t(source)+tr(' · Last verified block ',' · Dernier bloc vérifié ')+ '#'+view.height
 $('balance').textContent=writable()&&view.known?view.balance:'—'
 $('account').textContent=view.address
 $('expiry').textContent=writable()?tr('Ready','Prêt'):tr('Paused · Current balance unavailable','En pause · Solde actuel indisponible')
 """, "$('get').disabled=busy")
    for name in ('get','pay','send'):
        change("$('"+name+"').disabled=busy||","$('"+name+"').disabled=!writable()||busy||")
    change(" $('cost').textContent=tr('Fee '"," $('cost').textContent=!writable()?t('closed'):tr('Fee '")
    change(" $('jobs').hidden=!view.enabled||!view.known"," $('jobs').hidden=true")
    change("$('previewJob').onclick=", "", "boot().catch(")
    change(" async function renew(){", """ async function renew(){
  if(!document.hidden&&!busy&&view){
   busy=true
   try{await access(async()=>{await sync(false);if(pending&&writable())say('stuck')})}
   catch{pause();say('closed')}
   finally{busy=false;draw()}
  }
  setTimeout(renew,writable()?15000:6000)
 }
 setInterval(()=>{
  if(view&&!writable()&&!busy&&(!$('pay').disabled||!$('get').disabled||
    !$('send').disabled||$('balance').textContent!=='—')){pause();say('closed');draw()}
 },500)
 setTimeout(renew,15000)
 document.addEventListener('visibilitychange',()=>{
  if(document.hidden){clearPrivate();pause();draw()}
  else if(view&&!busy)run(()=>sync(false))
 })
 """, "window.addEventListener('pagehide',clearPrivate)")
    change("  }else if(pending.lookupOnly||pending.sent){", """  }else if(grant&&pending.sent&&!pending.queued&&item){
   await sync()
   if(!pending)return
   allow(pending.id===id&&item.body.nonce===view.sponsor_nonce&&
     item.body.payload.account===view.address&&item.body.chain_id===cfg.pins.chain&&
     await shaHex(enc.encode(canon(item.body)))===id)
  }else if(pending.lookupOnly||pending.sent){""")
    change("  if(grant){\n   if(view.known)", "  allow(writable())\n  if(grant){\n   if(view.known)")
    change("   if(!item||pending.at!==view.tip){","   if(!item){")
    change("  pending.sent=true;await store('pending',pending)", "  allow(writable())\n  pending.sent=true;await store('pending',pending)\n  allow(writable())")
    change("tr('Relay','Relais')", "routes.status().lastProof")
    change(" catch{say(Date.now()>=cfg.expiry?'closed':pending?'stuck':'fail')}",
           " catch{pause();say(pending?'stuck':'closed')}")



if __name__ == '__main__':
    if sys.argv[1] == 'verify':
        if sha(inventory(Path(sys.argv[2]))) != sys.argv[3]:
            raise SystemExit('Wrong app build')
        print('Exact web tree verified')
    else:
        sys.stdout.buffer.write(build(*map(Path,sys.argv[1:])))
