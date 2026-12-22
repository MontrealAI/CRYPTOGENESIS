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
  let watching=false, timer, generation=0, watched=null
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
          requireThat(!watched || h.rows[watched.height-1]?.receipt.block_hash===watched.tip)
          watched={height:h.rows.length,tip:h.rows.at(-1).receipt.block_hash}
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
    source = replace(source, "  add(introduce,'p',words.closed)", """
  introduce.hidden=true
  add(get,'p',t(
    'Re-enter your code for each request or signature. Keep it private. On another device, open this same link and enter your code to find your last payment.',
    'Saisissez votre code pour chaque demande ou signature. Gardez-le secret. Sur un autre appareil, ouvrez ce même lien et saisissez le code pour retrouver votre dernier paiement.'))""")
    return source.encode()


def visitor_page(source, *, french):
    """Preserve the pinned stock verifier's required nodes and script integrity."""
    page = source.decode()
    if french:
        page = replace(page, 'APERÇU EN LECTURE SEULE', 'ESSAI LOCAL · SOUS LA DIRECTION DU FONDATEUR')
        page = replace(page,
            'Le réseau en direct est fermé. Vous pouvez déjà vérifier le reçu historique original dans votre navigateur.',
            'Les TEST sont sans valeur monétaire. Vérifiez les blocs, ouvrez votre portefeuille et envoyez des TEST à un autre portefeuille. Le réseau public reste fermé.')
    else:
        page = replace(page, 'READ-ONLY PREVIEW', 'LOCAL TEST · FOUNDER-OPERATED')
        page = replace(page,
            'The live network is closed. You can already check the original historical receipt in your browser.',
            'TEST has no monetary value. Verify the blocks, open your wallet and send TEST to another wallet. The public network remains closed.')
    for tag in ('<section class="panel" aria-labelledby="proofs">',
                '<section aria-labelledby="flow">', '<section id="participate" aria-labelledby="operator">'):
        page = replace(page, tag, tag[:-1]+' hidden>')
    return replace(page, '</style>', """
#walletCandidate .panel > section{padding:1.25rem 0;border-top:1px solid var(--line);margin-top:1rem}
#walletCandidate h3{color:var(--mint);margin-bottom:.75rem}
#walletCandidate label,#walletCandidate code:not(:empty){display:block;margin:.8rem 0}
#walletCandidate code:not(:empty){background:var(--base);padding:1rem;user-select:all}
#walletCandidate input{display:block;width:100%;font:inherit;padding:.75rem;border:1px solid var(--muted);
  color:var(--fg);background:var(--base);border-radius:.5rem;margin:.35rem 0}
#walletCandidate [role=status]{color:var(--fg);border-left:3px solid var(--mint);padding-left:.8rem}
#walletCandidate button{margin:.3rem .45rem .3rem 0;max-width:100%}
#walletCandidate button:disabled{cursor:default;opacity:.65}
@media(max-width:38rem){#walletCandidate button{width:100%;margin:.3rem 0}}
</style>""").encode()
