  // Track one selected wallet's current slot. A storage event only wakes
  // the view. It never supplies a receipt, a balance or signing authority.
  let slot=null, journalFault=false
  function follow(nonce,value=null) {
    const key=nonce===null ? 'test-grant-v1:'+chain+':'+identity.account :
      'sovereign-test-outgoing-v1:'+chain+':'+identity.account+':'+nonce
    slot={key,nonce,value}
  }
  function journalMatches() {
    if(journalFault || !slot) return false
    try { return localStorage.getItem(slot.key)===slot.value }
    catch { return false }
  }
  function followOpening() {
    const owner=certifiedState(history,profile.pins,identity.account).owner
    if(!owner) {
      const key='test-grant-v1:'+chain+':'+identity.account
      // A grant already on hold cannot be repeated. Watch the first
      // payment as well if registration completes in another window.
      const held=localStorage.getItem(key)
      if(held===null) follow(null)
      else {
        requireThat(held==='hold')
        follow(0)
      }
    } else if(activeId) follow(activeNonce,activeId)
    else follow(activeNonce??owner.nonce)
  }
  function reconcileSlot() {
    // Our own signing worker can temporarily leave 'hold'. Recheck once
    // it returns, before enabling any control, even if no event reached us.
    if(busy || !identity || !slot || journalFault) return
    let value
    try { value=localStorage.getItem(slot.key) }
    catch { value=undefined }
    if(value===slot.value) return
    invalidate(false)
    if(slot.nonce===null && slot.value===null && value==='hold') {
      follow(0)
      note.textContent=t(
        'A registration was reserved. Refresh certified blocks. Do not request again.',
        'Une inscription a été réservée. Actualisez les blocs certifiés. Ne refaites pas la demande.')
      reconcileSlot()
      return
    }
    uncertain=true
    if(slot.nonce!==null && !activeId && (slot.value===null || slot.value==='hold')) {
      if(validId(value)) {
        slot.value=value
        activeNonce=slot.nonce
        activeId=value
        latest.value=value
        latest.readOnly=true
        note.textContent=words.pending
        return
      }
      if(value==='hold') {
        slot.value=value
        note.textContent=t(
          'Signing is incomplete. Keep this wallet on hold. Do not send again.',
          'La signature est incomplète. Gardez ce portefeuille en attente. Ne renvoyez rien.')
        return
      }
    }
    // A missing or changed ID, unreadable store or malformed marker can
    // never release the original reservation or select a different ID.
    journalFault=true
    note.textContent=t(
      'Payment record unavailable or changed. Keep your receipt and reconcile before continuing.',
      'Trace du paiement inaccessible ou modifiée. Conservez votre reçu et vérifiez le paiement avant de poursuivre.')
  }
  root.ownerDocument.defaultView.addEventListener('storage',()=>{
    if(identity && !busy) buttons()
  })
