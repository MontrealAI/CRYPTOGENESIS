  // The request commitment covers the visitor's exact body and possession
  // proof, before the sponsor adds its own signatures. Use the wallet's
  // restricted canonical JSON subset. Never store the proof or code here.
  const requestKey=()=> 'test-grant-request-v1:'+chain+':'+identity.account
  const requestsByHistory=new WeakMap()
  async function requestDigest({body,proof}) {
    function encode(x) {
      if(x && typeof x==='object') {
        requireThat(Object.getPrototypeOf(x)===Object.prototype)
        return '{'+Object.keys(x).sort().map(k=>encode(k)+':'+encode(x[k])).join(',')+'}'
      }
      requireThat(Number.isSafeInteger(x) || (typeof x==='string' && /^[ -~]+$/.test(x)))
      return JSON.stringify(x)
    }
    const wire=new TextEncoder().encode(encode({body,proof}))
    return hex(new Uint8Array(await crypto.subtle.digest('SHA-256',wire)))
  }
  async function indexRequests(h) {
    if(requestsByHistory.has(h)) return
    const map=new Map()
    for(const seal of h.payload.seals.slice(5)) {
      for(const item of JSON.parse(seal).native_block.body.transactions) {
        if(item.body.kind!=='sponsor_account') continue
        const account=item.body.payload.account
        requireThat(!map.has(account))
        map.set(account,await requestDigest(item))
      }
    }
    requestsByHistory.set(h,map)
  }
  function showRequest() {
    requestStatus.textContent=''
    if(!identity) return
    let saved,held
    try {
      saved=localStorage.getItem(requestKey())
      held=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null
    } catch {
      requestStatus.textContent=t('Local record unavailable.','Trace locale inaccessible.')
      return
    }
    const certified=history && registered && grantReceipt.textContent &&
      requestsByHistory.get(history)?.get(identity.account)
    if(saved===null) {
      if(held || certified) requestStatus.textContent=t(
        'No saved request ID to compare. Do not request again.',
        'Aucun identifiant de demande enregistré à comparer. Ne refaites pas la demande.')
      return
    }
    if(!held || !validId(saved) || (certified && certified!==saved)) {
      requestStatus.textContent=t(
        'Request records disagree. Keep both records. Do not request again.',
        'Les traces de la demande divergent. Conservez les deux traces. Ne refaites pas la demande.')
      return
    }
    requestStatus.textContent=(certified===saved ? t(
      'Certified registration matches the request saved on this device.',
      'L’inscription certifiée correspond à la demande enregistrée sur cet appareil.') : t(
      'Request saved. No verified match yet. Do not request again.',
      'Demande enregistrée. Aucune correspondance vérifiée pour le moment. Ne refaites pas la demande.'))+
      ' · '+saved
  }
