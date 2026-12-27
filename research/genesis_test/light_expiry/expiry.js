  // A certified history can expire while this page is idle or suspended.
  // Only a new native replay can set a new deadline. The timer never sends.
  let expiryTimer=null, liveTimes=null, expired=false
  const staleMessage=()=>t(
    'Checkpoint expired. Refresh certified blocks to continue.',
    'Attestation expirée. Actualisez les blocs certifiés pour continuer.')
  function disarm() {
    if(expiryTimer!==null) clearTimeout(expiryTimer)
    expiryTimer=null
    liveTimes=null
  }
  function invalidate(expiry) {
    disarm()
    expired=expiry
    history=null
    draft=null
    code.value=''
    for(const node of [block,account,grantReceipt,review,result]) node.textContent=''
    // Keep wallet identity, receipt inputs, backup, pending IDs and all local holds.
    if(expired) note.textContent=staleMessage()+(uncertain ? ' '+words.pending : '')
  }
  function checkAge() {
    if(liveTimes===null) return
    const now=Math.floor(Date.now()/1000)
    if(!Number.isSafeInteger(now) || now<liveTimes.start || now>=liveTimes.end)
      invalidate(true)
  }
  function wake() {
    checkAge()
    buttons()
  }
  function watchHistory(h) {
    const s=JSON.parse(h.payload.checkpoints.at(-1)).statement
    const now=Math.floor(Date.now()/1000)
    requireThat(Number.isSafeInteger(now) && Number.isSafeInteger(s.issued_at) &&
      Number.isSafeInteger(s.valid_until) && s.issued_at<=now && now<s.valid_until &&
      s.chain_id===chain && s.height===h.rows.length &&
      s.block_id===h.rows.at(-1).receipt.block_hash)
    disarm()
    expired=false
    history=h
    liveTimes={start:s.issued_at,end:s.valid_until}
    const scheduled=liveTimes
    function inspectDeadline() {
      if(scheduled!==liveTimes) return
      checkAge()
      if(!liveTimes){ buttons(); return }
      expiryTimer=setTimeout(inspectDeadline,Math.max(1,Math.min(30000,1000*scheduled.end-Date.now())))
    }
    inspectDeadline()
    requireThat(history===h)
  }
  root.ownerDocument.addEventListener('visibilitychange',wake)
  root.ownerDocument.defaultView.addEventListener('focus',wake)
  root.ownerDocument.defaultView.addEventListener('pageshow',wake)
