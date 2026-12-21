// Inactive candidate. Only the reviewed application build can pass bindings.
// No URL parameters, postMessage bridge, gateway-provided callback or local overrides.
import {createRecovery, inWorker} from './wallet.mjs'
import {certifiedState, copy, signOnce, verifyReturn} from './journey.mjs'

const requireThat = ok => { if (!ok) throw Error('Unavailable') }
const validId = s => typeof s === 'string' && /^[0-9a-f]{64}$/.test(s)
const hex = b => Array.from(b,n=>n.toString(16).padStart(2,'0')).join('')
const address = s => /^wallet-[0-9a-f]{40}$/.test(s)
const nativeName = s => typeof s === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.test(s)
const samePolicy = (a,b) => a.version === b.version && a.threshold === b.threshold &&
  Object.keys(a.keys).length === 2 && Object.keys(b.keys).length === 2 &&
  Object.keys(a.keys).every(k=>a.keys[k]===b.keys[k])

export function mount(root, lang, profile, recover, payment, bindings = null) {
  const fr = lang === 'fr', t = (en,frText) => fr ? frText : en
  const words = copy[lang]
  const controls = []
  function add(parent,tag,text='') {
    const node = root.ownerDocument.createElement(tag)
    node.textContent = text
    parent.append(node)
    return node
  }
  function input(parent,label,type='text') {
    const el = add(add(parent,'label',label),'input')
    el.type=type
    el.autocomplete='off'
    el.spellcheck=false
    el.autocapitalize='none'
    controls.push(el)
    return el
  }
  function button(parent,label,action) {
    const el=add(parent,'button',label)
    el.type='button'
    controls.push(el)
    el.onclick=async()=>{
      if (busy || el.disabled) return
      busy=true
      buttons()
      note.textContent=t('Checking on this device…','Vérification sur cet appareil…')
      try {
        await action()
        if (el===unlock) bindReservation()
      }
      catch {
        if (el===unlock) clearWallet()
        draft=null
        note.textContent=uncertain ? words.pending : t(
          'Unable to verify. Check the selected wallet, network and history.',
          'Vérification impossible. Vérifiez le portefeuille, le réseau et l’historique.')
      } finally {
        code.value=''
        busy=false
        buttons()
      }
    }
    return el
  }
  let activeNonce=null
  let busy=false, history=null, identity=null, draft=null, uncertain=false, activeId=null
  const visitor=profile?.wallet==='visitor-disposable-1'
  const ttlBlocks=visitor ? profile.funding?.ttlBlocks : null
  // Explicitly compiled for one private field route. It does not prove failover.
  const privateSingle=visitor && profile.readMode==='private-single-test'
  const namedRecipient=privateSingle && nativeName(profile.privateRecipient) ? profile.privateRecipient : null
  const floorHeight=profile?.pins?.height
  const enabled=profile?.mode==='certified-history' &&
    (visitor ? Number.isSafeInteger(floorHeight) && floorHeight>=1 : floorHeight===1) &&
    Array.isArray(profile.origins) &&
    (privateSingle ? profile.origins.length===1 : profile.origins.length>=2 && profile.origins.length<=4) &&
    new Set(profile.origins).size===profile.origins.length &&
    profile.origins.every(s=>new URL(s).protocol==='https:' && new URL(s).origin===s) &&
    typeof recover==='function' && typeof payment==='function' && globalThis.isSecureContext===true
  const armed=enabled && bindings!==null &&
    (profile.wallet==='disposable-return-1' || (visitor && Number.isSafeInteger(ttlBlocks) &&
      ttlBlocks>0 && ttlBlocks===bindings.funding?.ttlBlocks)) &&
    (!namedRecipient || bindings.privateRecipient===namedRecipient) &&
    profile.submission===undefined && bindings.chain===profile.pins.chain &&
    bindings.head===profile.pins.head && typeof bindings.grant==='function' &&
    typeof bindings.submit==='function'
  // Only the bound, single-origin, named-payee build offers guided creation.
  const guided=!!(armed && namedRecipient)
  const box=add(root,'section')
  box.className='panel'
  box.style.overflowWrap='anywhere'
  add(box,'h2',t('My TEST wallet','Mon portefeuille TEST'))
  const note=add(box,'p',enabled ? words.waiting : t(
    'Preview only. This entrance is closed. Do not enter any code.',
    'Aperçu seulement. Cette entrée est fermée. Ne saisissez aucun code.'))
  note.setAttribute('role','status')
  const panels=words.steps.map((name,i)=>{
    const panel=add(box,'section')
    add(panel,'h3',(i+1)+' · '+name)
    return panel
  })
  const [discover,watch,get,pay,verify,introduce]=panels
  if (guided) {
    note.textContent=t('Your device checks the certified history before opening a wallet.',
      'Votre appareil vérifie l’historique certifié avant d’ouvrir un portefeuille.')
    discover.hidden=true
    get.querySelector('h3').textContent=t('Your wallet','Votre portefeuille')
    watch.querySelector('h3').textContent=t('Certified history','Historique certifié')
    pay.querySelector('h3').textContent=t('Payment','Paiement')
    verify.querySelector('h3').textContent=t('Receipt','Reçu')
    introduce.hidden=true
    box.insertBefore(get,watch)
  }
  const chain=profile?.pins?.chain
  async function read() {
    requireThat(enabled)
    for (const origin of profile.origins) {
      try {
        const h=await recover(origin)
        requireThat(h.origin===origin && JSON.parse(h.payload.profile).chain===chain &&
          h.rows[floorHeight-1]?.receipt.block_hash===profile.pins.tip)
        history=h
        block.textContent=words.found+h.rows.length+' · '+new URL(origin).host
        if (guided) {
          const until=JSON.parse(h.payload.checkpoints.at(-1)).statement.valid_until
          requireThat(Number.isSafeInteger(until) && until*1000>Date.now())
          block.textContent+=t(' · Witness expires at ',' · Expiration du témoignage à ')+
            new Date(until*1000).toLocaleTimeString(fr?'fr-CA':'en-CA')
        }
        return h
      } catch { /* Retry reads only. */ }
    }
    history=null
    block.textContent=''
    throw Error('Unknown')
  }
  const refresh=async()=>{
    draft=null
    const h=await read()
    note.textContent=words.found+h.rows.length
    if (identity) display(certifiedState(h,profile.pins,identity.account))
  }
  const find=button(discover,t('Find approved NODEs','Trouver les NŒUDS approuvés'),refresh)
  const block=add(watch,'p')
  const update=button(watch,t('Refresh certified blocks','Actualiser les blocs certifiés'),refresh)
  const guidance=add(get,'p',guided ? '' : t(
    'Disposable TEST only. Record your new code privately and re-enter it below. Never share it.',
    'TEST jetable uniquement. Conservez votre nouveau code en privé et ressaisissez-le ci-dessous. Ne le partagez jamais.'))
  const backup=add(get,'code')
  const create=button(get,guided ? t('Create a TEST wallet','Créer un portefeuille TEST') :
    t('Create a wallet code','Créer un code de portefeuille'),async()=>{
    requireThat(armed && !identity && !backup.textContent)
    if (guided) await read()
    requireThat(history)
    const secret=createRecovery()
    try {
      if (guided) {
        const id=await inWorker(secret.slice(),chain,{kind:'identify'})
        const state=certifiedState(history,profile.pins,id.account)
        requireThat(!state.owner)
        identity=id
        display(state)
      }
      backup.textContent=hex(secret)
    } finally { secret.fill(0) }
    note.textContent=t('Save this code before leaving.','Conservez ce code avant de partir.')
  })
  let recovering=false
  const chooseRecovery=guided ? button(get,'',async()=>{
    recovering=!recovering
    note.textContent=t('Your device verifies the chain when you open the wallet.',
      'Votre appareil vérifie la chaîne à l’ouverture du portefeuille.')
  }) : null
  const recovery=guided ? add(get,'p',t('Already have a wallet? Enter your saved code below.',
    'Vous avez déjà un portefeuille? Saisissez votre code ci-dessous.')) : null
  const code=input(get,t('Local TEST recovery code','Code de récupération TEST local'),'password')
  code.maxLength=64
  function take(saved=false) {
    // Only the explicit backup confirmation may use the just-created code.
    // Payments always require a new entry. Never persist or copy it to a clipboard.
    const v=saved ? backup.textContent : code.value.toLowerCase()
    if (saved) backup.textContent=''
    code.value=''
    requireThat(validId(v) && (!backup.textContent || backup.textContent===v))
    return Uint8Array.from(v.match(/../g),pair=>parseInt(pair,16))
  }
  async function reauthenticate(saved=false) {
    const secret=take(saved)
    try {
      const id=await inWorker(secret.slice(),chain,{kind:'identify'})
      requireThat(id.account===identity.account && samePolicy(id.policy,identity.policy))
      return secret
    } catch (error) { secret.fill(0); throw error }
  }
  const account=add(get,'p')
  function display(s) {
    requireThat(!s.owner || samePolicy(s.owner.policy,identity.policy))
    account.textContent=identity.account+' · '+(s.owner ? s.owner.balance+' TEST' :
      t('Registration unverified','Inscription non vérifiée'))
  }
  function bindReservation() {
    // Never release a hold on the strength of an unrelated valid receipt.
    const owner=certifiedState(history,profile.pins,identity.account).owner
    if (!owner) return
    const prefix='sovereign-test-outgoing-v1:'+chain+':'+identity.account+':'
    let nonce=owner.nonce
    let recorded=localStorage.getItem(prefix+nonce)
    if (recorded===null && nonce>0) {
      nonce-=1
      recorded=localStorage.getItem(prefix+nonce)
    }
    if (recorded===null) return
    uncertain=true
    if (!validId(recorded) || latest.value!==recorded) {
      activeId=null
      note.textContent=words.pending
      return
    }
    activeNonce=nonce
    activeId=recorded
  }
  const unlock=button(get,guided ? t('Recover my wallet','Récupérer mon portefeuille') :
    t('Open or recover','Ouvrir ou récupérer'),async()=>{
    if (guided) await read()
    requireThat(armed && history)
    draft=null
    const id=await inWorker(take(),chain,{kind:'identify'})
    const s=certifiedState(history,profile.pins,id.account)
    requireThat(!s.owner || samePolicy(s.owner.policy,id.policy))
    clearWallet()
    identity=id
    backup.textContent=''
    display(s)
    note.textContent=s.owner ? words.review : words.grant
    // A recovered reference is not finality. Verify it against native history before presenting a receipt.
    latest.value=''
    latest.readOnly=false
    result.textContent=''
    if (s.owner) {
      const prefix='sovereign-test-outgoing-v1:'+chain+':'+id.account+':'
      const pending=localStorage.getItem(prefix+s.owner.nonce)
      if (pending!==null) {
        uncertain=true
        if (validId(pending)) {
          activeId=pending
          latest.value=pending
          latest.readOnly=true
          note.textContent=words.pending
        } else {
          note.textContent=t('Signing stopped. Reconcile this wallet before proceeding.',
            'Signature interrompue. Vérifiez ce portefeuille avant de continuer.')
        }
      } else if (s.owner.nonce>0) {
        const previous=localStorage.getItem(prefix+(s.owner.nonce-1))
        if (validId(previous)) {
          latest.value=previous
          note.textContent=t(
            'Your last payment ID was restored. Verify the receipt on this device.',
            'Votre dernier identifiant de paiement a été récupéré. Vérifiez le reçu sur cet appareil.')
        }
      }
    }
  })
  const terms=add(get,'p',words.grant)
  const grant=button(get,t('Request TEST once','Demander des TEST une fois'),async()=>{
    requireThat(armed && identity && !uncertain)
    const s=certifiedState(await read(),profile.pins,identity.account)
    requireThat(!s.owner && (visitor || bindings.roster?.[s.sponsorNonce]===identity.account))
    const key='test-grant-v1:'+chain+':'+identity.account
    await navigator.locks.request(key,async()=>{
      requireThat(localStorage.getItem(key)===null)
      const secret=await reauthenticate(guided && !!backup.textContent)
      try {
        localStorage.setItem(key,'hold')
        requireThat(localStorage.getItem(key)==='hold')
        const proof=await inWorker(secret,chain,visitor
          ? {kind:'visitor_grant',state:s,account:identity.account,ttlBlocks}
          : {kind:'grant',state:s,account:identity.account,slot:s.sponsorNonce})
        await bindings.grant(proof)
      } finally { if (secret.byteLength) secret.fill(0) }
    })
    await refresh()
  })
  add(pay,'p',words.review)
  const to=input(pay,t('Receiving wallet','Portefeuille destinataire'))
  if (namedRecipient) { to.value=namedRecipient; to.readOnly=true }
  const amount=input(pay,t('Amount in TEST','Montant en TEST'))
  amount.inputMode='numeric'
  const review=add(pay,'p')
  to.oninput=amount.oninput=()=>{draft=null;review.textContent='';buttons()}
  const prepare=button(pay,t('Review payment','Examiner le paiement'),async()=>{
    requireThat(armed && identity && !uncertain && (namedRecipient ? to.value===namedRecipient : address(to.value)) &&
      to.value!==identity.account &&
      /^[1-9][0-9]{0,4}$/.test(amount.value))
    const s=certifiedState(await read(),profile.pins,identity.account,to.value)
    requireThat(s.owner && samePolicy(s.owner.policy,identity.policy) && s.owner.balance>=Number(amount.value)+9)
    draft={kind:'pay',from:identity.account,to:to.value,amount:Number(amount.value),fee:9,nonce:s.owner.nonce,
      reviewedNativeRecipient:to.value===namedRecipient ? namedRecipient : null}
    review.textContent=draft.from+' → '+draft.to+' · '+draft.amount+' TEST + 9 TEST = '+(draft.amount+9)+' TEST'
    note.textContent=t('Re-enter your local code, then sign once.','Ressaisissez votre code local, puis signez une fois.')
  })
  const send=button(pay,t('Sign and send once','Signer et envoyer une fois'),async()=>{
    requireThat(armed && draft && !uncertain && draft.amount===Number(amount.value) && draft.to===to.value)
    const intent=draft
    draft=null
    const state=certifiedState(await read(),profile.pins,intent.from,intent.to)
    const signed=await signOnce(await reauthenticate(),chain,{...intent,state})
    uncertain=true
    activeNonce=intent.nonce
    activeId=signed.id
    latest.value=signed.id
    latest.readOnly=true
    note.textContent=words.pending
    await bindings.submit(signed.wire)
    // An HTTP answer never establishes admission or finality.
  })
  const earlier=input(verify,t('Earlier ID (optional)','Identifiant antérieur (facultatif)'))
  const latest=input(verify,t('Payment ID','Identifiant du paiement'))
  const result=add(verify,'p')
  const check=button(verify,t('Verify receipts locally','Vérifier les reçus localement'),async()=>{
    result.textContent=''
    const ids=[earlier.value.trim(),latest.value.trim()].filter(Boolean)
    requireThat(enabled && (!activeId || ids.includes(activeId)))
    const v=await verifyReturn(lang,profile.origins,profile.pins,ids,recover,async(h,id)=>{
      const proof=await payment(h,id)
      if (activeId===id) {
        const index=h.rows[proof.height-1].ids.indexOf(id)
        const tx=JSON.parse(h.payload.seals[proof.height-1]).native_block.body.transactions[index]
        requireThat(identity && proof.sender===identity.account && tx.body.actor===identity.account &&
          tx.body.nonce===activeNonce && tx.body.kind==='transfer')
      }
      return proof
    },{privateSingle})
    result.textContent=v.proofs.map((p,i)=>v.messages[i]+' · '+p.amount+' TEST · '+p.id).join(' / ')
    note.textContent=v.messages.at(-1)
    if (activeId) {
      uncertain=false
      activeId=null
      activeNonce=null
      latest.readOnly=false
    }
    draft=null
  })
  add(introduce,'p',words.closed)
  function buttons() {
    for (const item of controls) item.disabled=busy || !armed
    for (const item of [find,update,earlier,latest,check]) item.disabled=busy || !enabled
    if (!armed || busy) return
    if (guided) {
      const fresh=!!backup.textContent
      let funded=false,held=false
      if (identity) {
        try {
          held=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null
          if (history) funded=!!certifiedState(history,profile.pins,identity.account).owner
        } catch {
          history=null
          draft=null
          note.textContent=uncertain ? words.pending : t('Stop. Refresh certified history before continuing.',
            'Arrêtez. Actualisez l’historique certifié avant de continuer.')
        }
      }
      chooseRecovery.hidden=!!identity
      chooseRecovery.textContent=recovering ? t('Back to creation','Retour à la création') :
        t('Recover a wallet','Récupérer un portefeuille')
      create.hidden=!!identity || recovering
      recovery.hidden=unlock.hidden=!!identity || !recovering
      backup.hidden=!fresh
      watch.hidden=!identity && !history
      pay.hidden=!funded || uncertain
      verify.hidden=!funded && !uncertain
      code.parentElement.hidden=(!identity && !recovering) || fresh || uncertain || !!identity && !funded && held
      if (funded) pay.insertBefore(code.parentElement,send)
      else if (code.parentElement.parentElement!==get) get.insertBefore(code.parentElement,unlock)
      grant.hidden=terms.hidden=!identity || funded || held
      grant.textContent=fresh ? t('I saved my code · Request 100 TEST','Code sauvegardé · Demander 100 TEST') :
        t('Request TEST once','Demander des TEST une fois')
      guidance.textContent=fresh ? t('Save this code privately. You will need it to sign. Never share it.',
        'Gardez ce code en lieu sûr. Vous en aurez besoin pour signer. Ne le partagez jamais.') :
        held && !funded ? t('Grant already requested. Refresh history only. Do not request again.',
        'Demande déjà envoyée. Actualisez seulement l’historique. Ne renvoyez rien.') : ''
      create.disabled=create.hidden
      unlock.disabled=unlock.hidden
      grant.disabled=grant.hidden || uncertain || !history
      prepare.disabled=pay.hidden
      send.disabled=pay.hidden || !draft
      code.disabled=code.parentElement.hidden
      return
    }
    create.disabled=!history || !!identity || !!backup.textContent
    unlock.disabled=!history || uncertain
    code.disabled=!history || uncertain
    grant.disabled=prepare.disabled=!identity || uncertain
    send.disabled=!draft || uncertain
  }
  function clearWallet() {
    draft=null
    identity=null
    recovering=false
    activeId=null
    activeNonce=null
    uncertain=false
    for (const item of [code,to,amount,earlier,latest]) item.value=''
    to.value=namedRecipient??''
    latest.readOnly=false
    for (const item of [backup,account,review,result]) item.textContent=''
  }
  root.ownerDocument.defaultView.addEventListener('pagehide',()=>{
    clearWallet()
    history=null
    block.textContent=''
    note.textContent=enabled ? words.waiting : ''
    buttons()
  })
  buttons()
}
