"""Compile the disposable peer wallet from the already pin-checked entrance."""
from gateway import replace


def peer_wallet(source):
    source = replace(source.decode(),
        "const namedRecipient=privateSingle && nativeName(profile.privateRecipient) ? profile.privateRecipient : null",
        "const namedRecipient=null")
    # Rebuild the reference from the same replay used for the balance. Local
    # reservations still take priority. No ID hints, secrets or POSTs on return.
    source = replace(source, "        if (validId(previous)) {", """
        let recovered=previous
        if (previous===null) {
          for (const [i,raw] of history.payload.seals.entries()) {
            const txs=JSON.parse(raw).native_block.body.transactions
            requireThat(txs.length===history.rows[i].ids.length)
            for (const [j,{body}] of txs.entries()) {
              if (body.actor!==id.account || body.kind!=='transfer' || body.nonce!==s.owner.nonce-1) continue
              requireThat(recovered===null)
              recovered=history.rows[i].ids[j]
              requireThat(validId(recovered))
            }
          }
        }
        if (validId(recovered)) {""")
    source = replace(source, "latest.value=previous", "latest.value=recovered")
    source = replace(source, "  const backup=add(get,'code')", """
  // Read only. Never move a review, signing reservation or wallet history
  // under the visitor while a payment is being prepared.
  let watching=false, timer, generation=0
  const label=()=>watching ? t('Pause live blocks','Suspendre le suivi')
                            : t('Watch live blocks','Suivre les blocs en direct')
  const live=add(watch,'p')
  live.setAttribute('aria-live','polite')
  const toggle=add(watch,'button',label())
  toggle.type='button'
  toggle.disabled=!enabled
  function pause() {
    generation++
    clearTimeout(timer)
    watching=false
    toggle.textContent=label()
  }
  toggle.onclick=()=>{
    if (!enabled || watching) return pause()
    watching=true
    toggle.textContent=label()
    const token=++generation
    async function poll() {
      if (token!==generation) return
      if (!busy && !root.ownerDocument.hidden) {
        try {
          const h=await recover(profile.origins[0])
          if (token!==generation) return
          requireThat(h.origin===profile.origins[0] &&
            JSON.parse(h.payload.profile).chain===chain &&
            h.rows[floorHeight-1]?.receipt.block_hash===profile.pins.tip &&
            (!history || h.rows[history.rows.length-1]?.receipt.block_hash===history.rows.at(-1).receipt.block_hash))
          live.textContent=words.found+h.rows.length
        } catch {
          if (token!==generation) return
          live.textContent=t('Unable to verify the latest block.','Impossible de vérifier le dernier bloc.')
        }
      }
      timer=setTimeout(poll,10000)
    }
    poll()
  }
  root.ownerDocument.defaultView.addEventListener('pagehide',pause)
  const backup=add(get,'code')""")
    return source.encode()
