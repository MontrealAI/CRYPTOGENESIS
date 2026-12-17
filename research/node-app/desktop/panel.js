;(()=>{
  const el=id=>document.getElementById(id)
  let ticket=location.hash.slice(1)
  try{
    if(ticket)sessionStorage.setItem('session',ticket)
    else ticket=sessionStorage.getItem('session')
  }catch{}
  history.replaceState(null,'','/')
  let state={},busy=false,problem=false,ended=false
  // The desktop owns these fields across every reader render, including imports.
  const fields={}
  for(const id of ['off','traffic','quit']){
    const field=document.querySelector('[data-i="'+id+'"]')
    field.dataset.desktop=id
    field.removeAttribute('data-i')
    fields[id]=field
  }
  function paint(){
    const t=(en,fr)=>document.documentElement.lang.startsWith('fr')?fr:en
    const write=(id,en,fr)=>{el(id).textContent=t(en,fr)}
    write('keepTitle','Keep a copy of the TEST app','Conserver une copie de l’application TEST')
    write('keepNote','Check and store 52 public files from this kit on your device. Allow 96 MiB for content, plus storage overhead. No wallet or signing keys are needed.',
      'Vérifiez et conservez les 52 fichiers publics de cette trousse sur votre appareil. Prévoyez 96 Mio pour le contenu, plus les données de gestion. Aucun portefeuille ni clé de signature requis.')
    const status=ended?t('NODE stopped. You can close this tab.','Nœud arrêté. Vous pouvez fermer cet onglet.'):
      busy?t('Working…','En cours…'):problem?t('Could not confirm the change. Stop NODE from the launcher if needed.','Modification non confirmée. Au besoin, arrêtez le nœud depuis le lanceur.'):
      state.url?t('Serving on this device only','Diffusion sur cet appareil seulement'):
      state.verified?t('52 files verified and retained','52 fichiers vérifiés et conservés'):
      state.present?t('Saved copy found. Check it before use.','Copie enregistrée. Vérifiez-la avant utilisation.'):
      t('No copy verified yet','Aucune copie vérifiée')
    el('keepStatus').textContent=status
    el('keep').textContent=state.present?t('Check and repair','Vérifier et réparer'):t('Save on this device','Enregistrer sur cet appareil')
    el('local').textContent=state.url?t('Stop serving','Arrêter la diffusion'):t('Serve on this device','Diffuser sur cet appareil')
    el('local').hidden=!state.verified||ended
    el('visit').hidden=!state.url||ended
    if(state.url) el('visit').href=state.url
    else el('visit').removeAttribute('href')
    write('visit','Open the saved app','Ouvrir la copie')
    write('localNote','Local serving lets other programs on this device read public files. Limit 128 MiB per session. Stopping keeps your copy. No public sharing.',
      'La diffusion locale permet aux autres programmes de cet appareil de lire les fichiers publics. Limite de 128 Mio par session. L’arrêt conserve votre copie. Aucun partage public.')
    write('finish','Quit NODE','Quitter le nœud')
    el('finish').disabled=busy||ended
    el('keep').disabled=busy||ended||!!state.url
    el('local').disabled=busy||ended
    const field=id=>fields[id]
    field('off').textContent=state.url?t('Local only','Local seulement'):t('Off','Désactivé')
    field('traffic').textContent=status
    field('quit').textContent=t('Use Quit NODE to stop. Inactivity closes local access after 10 minutes.','Utilisez Quitter le nœud pour arrêter. Après 10 minutes d’inactivité, l’accès local se ferme.')
  }
  async function act(action){
    if(busy||ended)return
    busy=true; paint()
    try{
      const response=await fetch('/'+action,{method:'POST',headers:{'X-Node-Session':ticket},credentials:'omit',redirect:'error'})
      if(!response.ok) throw Error()
      state=await response.json()
      problem=false
      ended=action==='quit'
    }catch{problem=true}
    finally{busy=false;paint()}
  }
  el('keep').onclick=()=>act('keep')
  el('local').onclick=()=>act(state.url?'stop':'serve')
  el('finish').onclick=()=>act('quit')
  for(const id of ['en','fr','preserve']) el(id).addEventListener('click',paint)
  act('status')
})()
