   lease=f
   const track=cfg.purpose==='pilot'?'pilot':'show'
   const count=new Set(f.entries.filter(x=>x.track===track).flatMap(x=>x.ids).filter(x=>seen.has(x))).size
   const panel=el('progress')
   panel.hidden=false
   panel.replaceChildren()
   line(panel,'span',track==='pilot'?t('Separate preflight','Essai distinct')+' · '+count:
    t('Shared demonstration','Démonstration partagée')+' · '+count+' / 20')
   if(!count&&track==='show'&&health(f,Date.now(),deadline)==='ready')
    line(panel,'small',t('Waiting for the viewer to start. Wallet actions are counted separately.','En attente du signal de départ. Les opérations du portefeuille sont comptées séparément.'))
   if(hashID(f.retry)&&seen.has(f.retry)&&f.entries.filter(x=>x.ids.includes(f.retry)).length===1)
    line(panel,'small',t('Controller reported an identical retry. One verified receipt for ','Nouvel envoi identique signalé. Un seul reçu vérifié pour ')+short(f.retry))
