"""Add the linked proof reader to the pinned bilingual viewer. Keep v1 proof links."""
from hashlib import sha256
from pathlib import Path


WATCH_SHA256='0f7946b0cfa6c8b5cfb8b619e63752a5b104c84580a3c873953c63a5ac46b146'


def patch(web: Path):
    path=Path(web)/'watch.js'
    if sha256(path.read_bytes()).hexdigest()!=WATCH_SHA256:
        raise ValueError('Expected the two-origin TEST viewer')
    script=path.read_text(encoding='utf-8')

    def edit(old, new):
        nonlocal script
        if script.count(old)!=1:
            raise ValueError('Unexpected watch.js marker '+old[:64])
        script=script.replace(old,new)

    edit("if(current.room===STANDING){", "if(current.room===STANDING&&!current.linked){")
    # v1 files use a monolithic format. A v2 link must never offer that export.
    edit("stamp('Transaction',e.txid,p)", """if(current.linked)line(p,'p',t(
  'Keep this receipt link. Another browser can check the public proofs without your wallet.',
  'Conservez ce lien. Un autre navigateur peut vérifier les preuves publiques sans votre portefeuille.'))
 stamp('Transaction',e.txid,p)""")
    edit("const liveNotice=t('TEST has no monetary value. Three active signers share one host. Only certified changes appear here.','TEST sans valeur monétaire. Trois signataires actifs partagent le même hôte. Seules les opérations certifiées apparaissent ici.')",
         """const liveNotice=t('TEST has no monetary value. This device checks every certificate. Payments need a current quorum.',
 'TEST sans valeur monétaire. Cet appareil vérifie chaque certificat. Les paiements exigent un quorum actif.')""")
    edit("if(state==='ready'&&verifiedTip&&lease.entries.at(-1).cid===verifiedTip){",
         "if(state==='ready'&&deadline>Date.now()&&verifiedTip&&lease.entries.at(-1).cid===verifiedTip){")
    edit(" async function check(root,hint){", """ const floorKey='verified-prefix:'+room
 function floor(raw){
  if(raw===null)return null
  const p=JSON.parse(raw)
  requireStream(p&&Number.isSafeInteger(p.height)&&p.height>0&&rawID(p.cid),'Stored viewer anchor')
  if(!Object.hasOwn(p,'linked'))return {height:p.height,cid:p.cid,legacy:true}
  requireStream(p.linked===true&&typeof p.tip==='string'&&p.tip.length>0,'Stored native anchor')
  return p
 }
 async function advanceFloor(before,anchor){
  // No lock is held during proof reads or execution. A concurrent update
  // requires another prefix check unless both readers reached the same tip.
  await navigator.locks.request(floorKey,()=>{
   const now=localStorage.getItem(floorKey),next=canon(anchor)
   requireStream(now===before||now===next,'Viewer advanced in another tab')
   if(now!==next)localStorage.setItem(floorKey,next)
  })
 }
 function matchTail(hint,anchor,events){
  const last=hint.entries.at(-1)
  requireStream(hint.schema==='node-native-feed-2'&&hint.entries.length===1&&
   last.cid===anchor.cid&&last.height===anchor.height&&last.tip===anchor.tip&&last.chain===cfg.pins.chain&&
   canon(last.ids)===canon(events.filter(e=>e.height===anchor.height).map(e=>e.txid)),
   'Unverified feed head')
 }
 async function check(root,hint){""")
    edit("""   if(hint)matchFeed(hint,latest.events,latest.roots,cfg.pins.chain)
   await routes.verified(root,latest.m)""",
         """   if(latest.linked){
    matchTail(hint,latest.anchor,latest.events)
    const ns=cfg.pins.cid,boundary=await routes.boundary()
    const floor=await linkedStore.get('floors',ns)
    requireStream(floor&&canon(floor)===canon(latest.anchor)&&
     localStorage.getItem(floorKey)===canon(latest.anchor),'Viewer anchor changed')
    // Another route or the signed directory may have advanced independently.
    for(const a of [...(hint.constraints||[]),{height:boundary.height,cid:boundary.root,legacy:true}]){
     requireStream(Number.isSafeInteger(a.height)&&a.height>0&&a.height<=latest.height&&
      rawID(a.cid),'Unbound hint')
     const k=a.legacy?await migrateRoot(a.cid,a.height,state):a.cid
     requireStream(await linkedStore.get('slots',[ns,a.height])===k,'Conflicting hint')
    }
   }else{
    if(hint)matchFeed(hint,latest.events,latest.roots,cfg.pins.chain)
    requireStream(!floor(localStorage.getItem(floorKey))?.linked,'Older feed')
    await routes.verified(root,latest.m)
   }""")
    pos=script.index('  disable();waiting=true;status(loading)')
    end=script.index('  if(tx)show(selected)',pos)
    legacy=script[script.index('  await routes.checkRoot(m,!live)',pos):end]
    legacy=legacy.replace('const roots=','roots=').replace(
        'const events=await w(\'events\'),last=events.at(-1),selected=',"events=await w('events');last=events.at(-1);selected=")
    legacy=legacy[:legacy.index('  if(live){')]+"""  if(live){
   enforcePrefix(roots,previous)
   await advanceFloor(before,{height:roots.length,cid:root})
  }
  await routes.verified(root,m)
  height=roots.length
"""
    legacy=''.join(' '+line for line in legacy.splitlines(True))
    script=script[:pos]+"""  disable();waiting=true;deadline=0;lease=null;renewed=null;status(loading)
  if(live)text('info',t('Checking the chain before enabling payments.',
   'Vérification de la chaîne avant d’activer les paiements.'))
  const before=live?localStorage.getItem(floorKey):null,previous=floor(before)
  const raw=hint?null:await routes.proof(root)
  const linked=hint?hint.schema==='node-native-feed-2':JSON.parse(raw).schema==='node-native-chunk-1'
  requireStream(linked||!previous?.linked,'Cannot downgrade a verified viewer')
  if(!w||latest&&latest.linked!==linked){release();w=role();state=cursor()}
  let m,roots,events,selected,last,height,anchor
  if(linked){
   const report=(h,n,phase)=>status((phase==='locating'?
    t('Finding proofs','Recherche des preuves'):t('Checking blocks','Vérification des blocs'))+' · '+h+' / '+n)
   const result=await passage(w,state,cfg,root,{feed:hint||null,prior:previous,
    selected:tx||null,live:false,progress:report})
   height=result.height
   events=result.events
   last=events.at(-1)?.height===height?events.at(-1):null
   selected=tx?(result.chosen||events.find(e=>e.txid===tx)):last
   requireStream(Number.isSafeInteger(height)&&height>0&&
    result.anchor.height===height&&result.anchor.cid===root&&result.anchor.tip===result.tip&&
    (!tx||(selected&&selected.txid===tx&&rawID(selected.cid)))&&
    events.every(e=>rawID(e.cid)&&hashID(e.txid)&&e.height>0&&e.height<=height&&
     (e.height!==height||(e.cid===root&&e.block===result.tip))),'Unverified event')
   anchor={height,tip:result.tip,cid:root,linked:true}
   if(live){
    matchTail(hint,anchor,events)
    await advanceFloor(before,anchor)
   }else current.linked=true
  }else{
   m=manifestOf(raw||await blockText(location.origin,root,state))
"""+legacy+"""  }
  seen.clear()
"""+script[end:]
    edit("  text('height','#'+selected.height);text('latest',title(selected))",
         """  text('height','#'+(selected?.height??height))
  text('latest',selected?title(selected):t('No transactions in this block','Aucune transaction dans ce bloc'))""")
    edit("text('time',t('Certified ','Certifié le ')+when(selected.issued*1000)+' · '+selected.signed.length+' signatures')",
         "text('time',selected?t('Certified ','Certifié le ')+when(selected.issued*1000)+' · '+selected.signed.length+' signatures':t('Certificate verified','Certificat vérifié'))")
    edit("stamp(t('Last certificate','Dernier certificat'),last.signed.join(', '))",
         "if(last)stamp(t('Last certificate','Dernier certificat'),last.signed.join(', '))")
    edit("  if(tx)show(selected)", "  if(tx){requireStream(selected?.txid===tx,'Missing receipt');show(selected)}")
    edit("  if(latest)enforcePrefix(roots,", "  if(latest&&!latest.linked)enforcePrefix(roots,")
    edit("a.href=link(room,roots[e.height-1],e.txid)","a.href=link(room,linked?e.cid:roots[e.height-1],e.txid)")
    edit("text('count',seen.size+t(' verified',seen.size===1?' opération vérifiée':' opérations vérifiées'))",
         """text('count',linked?t('Showing ','À l’écran · ')+seen.size:
   seen.size+t(' verified',seen.size===1?' opération vérifiée':' opérations vérifiées'))""")
    edit("(2+3*roots.length)+t(' proof objects',' objets de preuve')",
         "linked?height+t(' certified blocks',' blocs certifiés'):(2+3*height)+t(' proof objects',' objets de preuve')")
    edit("""  deadline=(last.issued+3600)*1000
  verifiedTip=root;latest={roots,events,m};waiting=false""",
         """  verifiedTip=root;latest={height,roots,events,m,linked,anchor};waiting=false""")
    edit("state?.height!==latest.roots.length","state?.height!==latest.height")
    edit("   await check(f.entries.at(-1).cid,f)", """   const started=performance.now()
   await check(f.entries.at(-1).cid,f)
   // After a long catch-up the opening feed may already have expired.
   // Refresh it now and authenticate the renewal against this worker's tip.
   if(performance.now()-started>=5000){
    disable();waiting=true;lease=null;status(t('Checking quorum','Vérification du quorum'))
    continue
   }""")
    path.write_text(script,encoding='utf-8')


if __name__=='__main__':
    import sys
    patch(Path(sys.argv[1]))
