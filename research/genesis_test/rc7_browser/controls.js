  // Compiled into mount(). Recovery never selects a gateway or imports spending authority.
  let viewing=false, hideTimer=null
  const recovery=add(box,'section')
  recovery.dataset.light='recovery'
  add(recovery,'h3',t('Your encrypted backup','Votre sauvegarde chiffrée'))
  const restoreHint=t(
    'A backup holds your code only. Keep the original device and pending records. Never repeat a request or payment.',
    'Le fichier contient uniquement votre code. Gardez l’appareil d’origine et les traces en attente. Ne renvoyez aucune demande ni aucun paiement.')
  add(recovery,'p',restoreHint)
  const savePanel=add(recovery,'details')
  add(savePanel,'summary',t('Save this wallet','Sauvegarder ce portefeuille'))
  add(savePanel,'p',t('Open the wallet, then enter your code above again. Choose a unique passphrase of at least 16 characters. Keep it separate from the file.',
    'Ouvrez le portefeuille et ressaisissez votre code ci-dessus. Choisissez une phrase secrète unique d’au moins 16 caractères. Conservez-la séparément du fichier.'))
  const password=input(savePanel,t('New passphrase','Nouvelle phrase secrète'),'password')
  const repeat=input(savePanel,t('Repeat passphrase','Répéter la phrase secrète'),'password')
  const loadPanel=add(recovery,'details')
  add(loadPanel,'summary',t('Recover from a file','Récupérer à partir d’un fichier'))
  add(loadPanel,'p',t('Open a backup in read-only mode. Check the wallet address and the last payment. Close the original wallet before moving.',
    'Ouvrez une sauvegarde en lecture seule. Vérifiez l’adresse et le dernier paiement. Fermez le portefeuille d’origine avant tout transfert.'))
  const source=input(loadPanel,t('LIGHT backup','Sauvegarde LIGHT'),'file')
  const pass=input(loadPanel,t('Backup passphrase','Phrase secrète de la sauvegarde'),'password')
  for (const item of [password,repeat,pass]) {
    item.autocomplete='new-password'
    item.maxLength=256
  }
  const reveal=input(loadPanel,t('Show my recovery code privately for 30 seconds',
    'Afficher mon code de récupération en privé pendant 30 secondes'),'checkbox')
  // Never announce a recovery secret as a status update.
  const exposed=add(loadPanel,'span')
  exposed.setAttribute('data-recovery-code','')
  exposed.setAttribute('aria-live','off')
  const banner=add(recovery,'p')
  banner.setAttribute('aria-live','polite')
  const clearExposed=()=>{
    clearTimeout(hideTimer)
    exposed.textContent=''
    reveal.checked=false
  }
  function wipeBackup() {
    for(const item of [password,repeat,pass,source]) item.value=''
    clearExposed()
    banner.textContent=''
  }
  root.ownerDocument.addEventListener('visibilitychange',()=>{
    if(root.ownerDocument.hidden) {
      wipeBackup()
      code.value=''
      buttons()
    }
  })
  const save=button(savePanel,t('Download encrypted file','Télécharger le fichier chiffré'),async()=>{
    requireThat(armed && current() && history && identity && !viewing && !uncertain)
    const phrase=password.value, match=phrase===repeat.value
    wipeBackup()
    if(!match || phrase.trim().length<16) {
      banner.textContent=t('Use the same passphrase twice, at least 16 characters.',
        'Saisissez deux fois la même phrase secrète d’au moins 16 caractères.')
      note.textContent=banner.textContent
      return
    }
    const secret=await reauthenticate()
    try {
      const packet=await sealRecovery(secret,phrase,chain)
      const check=await openRecovery(packet,phrase,chain)
      try { requireThat(check.every((v,i)=>v===secret[i])) } finally { check.fill(0) }
      checkAge()
      requireThat(current() && history && journalMatches() && !root.ownerDocument.hidden)
      const link=add(savePanel,'a')
      link.href=URL.createObjectURL(new Blob([packet],{type:'application/octet-stream'}))
      link.download='SOVEREIGN-LIGHT-TEST.wallet'
      try { link.click() } finally {
        link.remove()
        setTimeout(()=>URL.revokeObjectURL(link.href),60000)
      }
      banner.textContent=t('Check your downloads. Test the file before relying on it.',
        'Vérifiez vos téléchargements. Essayez le fichier avant de vous y fier.')
      note.textContent=banner.textContent
    } finally { secret.fill(0) }
  })
  const load=button(loadPanel,t('Open read-only','Ouvrir en lecture seule'),async()=>{
    requireThat(armed && history && current() && !identity && !backup.textContent && !uncertain)
    const file=source.files?.[0], phrase=pass.value, show=reveal.checked
    wipeBackup()
    let secret
    try {
      requireThat(file && file.size===vaultBytes)
      secret=await openRecovery(new Uint8Array(await file.arrayBuffer()),phrase,chain)
      requireThat(current() && history && !root.ownerDocument.hidden)
      await openIdentity(secret.slice())
      requireThat(current())
      bindReservation()
      followOpening()
      viewing=true
      if (latest.value && !uncertain) await verifySelected()
      checkAge()
      requireThat(current() && history && !root.ownerDocument.hidden)
      if (show) {
        exposed.textContent=hex(secret)
        hideTimer=setTimeout(clearExposed,30000)
      }
      banner.textContent=t('Read only. Check the address above.','Lecture seule. Vérifiez l’adresse ci-dessus.')
      note.textContent=banner.textContent+' '+(uncertain ? words.pending : result.textContent || words.found+history.rows.length)
    } catch {
      if(!current()) return
      clearWallet()
      note.textContent=banner.textContent=t('Cannot open. Check the file, passphrase and certified history.',
        'Ouverture impossible. Vérifiez le fichier, la phrase secrète et l’historique certifié.')
    } finally { if(secret?.byteLength) secret.fill(0) }
  })
  const close=button(recovery,t('Lock wallet','Verrouiller le portefeuille'),async()=>{
    clearWallet()
    note.textContent=t('Locked. Pending records are preserved.','Portefeuille verrouillé. Les traces en attente sont conservées.')
  })
  function backupButtons() {
    if(viewing) {
      for(const item of [unlock,grant,prepare,send,to,amount,code]) item.disabled=true
      grantHelp.textContent=t('Read only. No requests or payments.','Lecture seule. Aucune demande ni aucun paiement.')
    }
    save.disabled=!identity || !history || uncertain || viewing
    load.disabled=!!identity || !!backup.textContent || !history || uncertain
    for(const item of [password,repeat]) item.disabled=save.disabled
    for(const item of [source,pass,reveal]) item.disabled=load.disabled
    close.disabled=!identity && !backup.textContent
    recovery.hidden=!armed
  }
  for(const item of controls) {
    Object.assign(item.style,{maxWidth:'100%',boxSizing:'border-box',minHeight:'44px',fontSize:'1rem'})
    if(item.type!=='checkbox') item.style.width='100%'
  }
  for(const item of [account,review,result,banner,exposed,backup]) {
    Object.assign(item.style,{display:'block',overflowWrap:'anywhere',fontVariantNumeric:'tabular-nums',fontWeight:'600'})
  }
  for(const item of [savePanel,loadPanel]) {
    Object.assign(item.style,{paddingBlock:'.8rem',borderTop:'1px solid currentColor'})
    item.firstChild.style.cursor='pointer'
  }
  account.setAttribute('aria-live','polite')
  review.setAttribute('aria-live','polite')
  add(discover,'p',t('LIGHT 00001 · TEST only · Automatic local verification',
                     'LIGHT 00001 · TEST uniquement · Vérification locale automatique'))
  box.insertBefore(recovery,introduce)
  const shortcut=add(get,'a',t('Save or restore an encrypted file','Sauvegarder ou restaurer un fichier chiffré'))
  recovery.id='light-backup'
  shortcut.href='#light-backup'
  shortcut.hidden=!armed
  Object.assign(shortcut.style,{display:armed?'block':'none',marginBlock:'.65rem'})
  for (const panel of [...panels,recovery]) {
    Object.assign(panel.style,{paddingBlock:'1rem',borderBlockStart:'1px solid var(--line,#92a9bd)'})
  }
  for (const item of [password,repeat,pass,code,to,amount,earlier,latest]) {
    Object.assign(item.style,{display:'block',border:'1px solid #7591a4',borderRadius:'.65rem',
      padding:'.65rem',marginBlock:'.4rem .9rem',background:'#0b1322',color:'#f4f6fc'})
  }
  for(const item of [review,result,account]) {
    Object.assign(item.style,{color:'var(--mint,#17665a)',marginBlock:'.8rem',lineHeight:'1.5'})
  }
