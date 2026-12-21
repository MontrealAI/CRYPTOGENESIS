// Inactive candidate. Only the reviewed application build can pass bindings.
// No URL parameters, postMessage bridge, gateway-provided callback or local overrides.
import {createRecovery, inWorker} from './wallet.mjs'
import {certifiedState, copy, signOnce, verifyReturn} from './journey.mjs'

class ProofUnavailable extends Error {}
// Grant schema is fixed ASCII keys, hex bytes, and integers; reject coercions.
const ordered = v => {
  if (typeof v==='string' && /^[\x20-\x7e]*$/.test(v)) return JSON.stringify(v)
  if (Number.isSafeInteger(v)) return String(v)
  if (v && Object.getPrototypeOf(v)===Object.prototype)
    return '{'+Object.keys(v).sort().map(k=>ordered(k)+':'+ordered(v[k])).join(',')+'}'
  throw Error('Unexpected grant format')
}
const grantId = async v => hex(new Uint8Array(await crypto.subtle.digest('SHA-256',
  new TextEncoder().encode(ordered(v)))))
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
      if (ended()) { expire(); return }
      if (busy || el.disabled) return
      busy=true
      buttons()
      note.textContent=guided && (el===create || el===unlock)
        ? t('Checking the latest certified history on this device. Please wait here.',
            'Vérification de l’historique certifié sur cet appareil. Patientez ici.')
        : t('Checking on this device…','Vérification sur cet appareil…')
      try {
        await action()
        if (el===unlock && !guided) bindReservation()
      }
      catch (error) {
        if (el===unlock) clearWallet()
        draft=null
        if (guided && (el===create || el===unlock)) {
          note.textContent=error instanceof ProofUnavailable
            ? t('No fresh certified proof was available. This private link or proof may have expired. Ask for a fresh link. No grant or payment was requested.',
              'Aucune preuve certifiée récente n’est disponible. Le lien privé ou la preuve a peut-être expiré. Demandez un nouveau lien. Aucun TEST ni paiement n’a été demandé.')
            : t('This wallet could not be opened. Check your local recovery code if you entered one. No grant or payment was requested.',
              'Ce portefeuille n’a pas pu être ouvert. Vérifiez votre code local si vous en avez saisi un. Aucun TEST ni paiement n’a été demandé.')
        } else if (guided && el===grant) {
          note.textContent=t('TEST was not confirmed. The proof may have expired. Do not request again; ask the operator to check this session.',
            'L’attribution de TEST n’est pas confirmée. La preuve a peut-être expiré. Ne refaites pas la demande; demandez à l’opérateur de vérifier cette session.')
        } else note.textContent=uncertain ? words.pending : t(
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
  let sessionSecret=null, pageEpoch=0, recoveryMode=false, funded=false
  let busy=false, history=null, identity=null, draft=null, uncertain=false, activeId=null
  const visitor=profile?.wallet==='visitor-disposable-1'
  const ttlBlocks=visitor ? profile.funding?.ttlBlocks : null
  // Explicitly compiled for one private field route. It does not prove failover.
  const privateSingle=visitor && profile.readMode==='private-single-test'
  const guided=privateSingle && profile.guidedWallet===true && bindings?.guidedWallet===true
  const exactEnd=guided && Number.isSafeInteger(profile.guidedEndsAt) &&
    profile.guidedEndsAt===bindings.guidedEndsAt ? profile.guidedEndsAt : null
  const ended=()=>guided && (exactEnd===null || Date.now()>=exactEnd*1000)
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
  const box=add(root,'section')
  box.className='panel'
  box.style.overflowWrap='anywhere'
  add(box,'h2',t('My TEST wallet','Mon portefeuille TEST'))
  const guide=t('Create a wallet to get started. This device will check the network first.','Créez un portefeuille pour commencer. Cet appareil vérifiera d’abord le réseau.')
  const note=add(box,'p',enabled ? (guided && armed ? guide : words.waiting) : t(
    'Preview only. This entrance is closed. Do not enter any code.',
    'Aperçu seulement. Cette entrée est fermée. Ne saisissez aucun code.'))
  note.setAttribute('role','status')
  if (guided) note.id='private-wallet-status'
  const panels=words.steps.map((name,i)=>{
    const panel=add(box,'section')
    add(panel,'h3',(i+1)+' · '+name)
    return panel
  })
  const [discover,watch,get,pay,verify,introduce]=panels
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
        return h
      } catch { /* Retry reads only. */ }
    }
    history=null
    block.textContent=''
    throw new ProofUnavailable('No fresh certified history')
  }
  async function currentGuided(epoch) {
    if (ended()) throw new ProofUnavailable('Private session ended')
    const h=await read()
    if (ended() || epoch!==pageEpoch) throw new ProofUnavailable('Private session unavailable')
    // Check freshness before local key material is generated or used.
    try { certifiedState(h,profile.pins,'wallet-'+'0'.repeat(40)) }
    catch { throw new ProofUnavailable('Certified head not fresh') }
    return h
  }
  const refresh=async()=>{
    draft=null
    const h=await read()
    note.textContent=words.found+h.rows.length
    if (identity) {
      const state=certifiedState(h,profile.pins,identity.account)
      display(state)
      if (guided && grantHeld()) await statusGrant()
    }
  }
  const find=button(discover,t('Find approved NODEs','Trouver les NŒUDS approuvés'),refresh)
  const block=add(watch,'p')
  const update=button(watch,t('Refresh certified blocks','Actualiser les blocs certifiés'),refresh)
  if (!guided) add(get,'p',t('Disposable TEST only. Record your new code privately and re-enter it below. Never share it.',
    'TEST jetable uniquement. Conservez votre nouveau code en privé et ressaisissez-le ci-dessous. Ne le partagez jamais.'))
  const create=button(get,guided ? t('Create wallet','Créer un portefeuille') : t('Create a wallet code','Créer un code de portefeuille'),async()=>{
    requireThat(armed && !identity && !backup.textContent)
    if (!guided) {
      requireThat(history)
      const secret=createRecovery()
      try { backup.textContent=hex(secret) } finally { secret.fill(0) }
      note.textContent=t('Save this code before leaving.','Conservez ce code avant de partir.')
      return
    }
    const epoch=pageEpoch
    const h=await currentGuided(epoch)
    const secret=createRecovery()
    try {
      await openGuided(secret,h,epoch)
      backupPanel.hidden=false
    } catch (error) { clearWallet(); throw error }
    finally { secret.fill(0) }
  })
  const returning=guided && button(get,t('Recover a wallet','Récupérer un portefeuille'),async()=>{
    requireThat(!identity)
    recoveryMode=!recoveryMode
    note.textContent=recoveryMode ? t('Enter your recovery code on this device only.',
      'Saisissez votre code de récupération sur cet appareil seulement.') : guide
  })
  const backupPanel=guided ? add(get,'details') : get
  if (guided) {
    add(backupPanel,'summary',t('Recovery backup (optional)','Sauvegarde de récupération (facultative)'))
    add(backupPanel,'p',t('Save this code in your own password manager or offline to recover this wallet later; this site never stores it remotely.',
      'Conservez ce code dans votre propre gestionnaire de mots de passe ou hors ligne pour récupérer ce portefeuille; ce site ne l’enregistre jamais à distance.'))
    backupPanel.hidden=true
  }
  const backup=add(backupPanel,'code')
  if (guided) {
    backup.style.display='block'
    backup.style.overflowWrap='anywhere'
    backup.style.userSelect='text'
    backupPanel.ontoggle=()=>{ backup.textContent=backupPanel.open && sessionSecret ? hex(sessionSecret) : '' }
  }
  const recoveryPanel=guided ? add(get,'div') : get
  const code=input(recoveryPanel,t('Local TEST recovery code','Code de récupération TEST local'),'password')
  if (guided) {
    code.style.display='block'
    code.style.width='100%'
    code.style.boxSizing='border-box'
    code.style.marginBlock='.5rem'
    code.autocomplete='off'
    code.setAttribute('aria-describedby','private-recovery-hint')
    const hint=add(recoveryPanel,'p',t('Paste the 64-character code you saved privately. Never send it to anyone.',
      'Collez le code de 64 caractères gardé en privé. Ne l’envoyez à personne.'))
    hint.id='private-recovery-hint'
  }
  code.maxLength=64
  function take() {
    const v=(guided ? code.value.trim() : code.value).toLowerCase()
    code.value=''
    requireThat(validId(v) && (!backup.textContent || backup.textContent===v))
    return Uint8Array.from(v.match(/../g),pair=>parseInt(pair,16))
  }
  async function reauthenticate() {
    const epoch=pageEpoch, expected=identity
    requireThat(!guided || sessionSecret?.byteLength===32)
    const secret=guided ? sessionSecret.slice() : take()
    try {
      const id=await inWorker(secret.slice(),chain,{kind:'identify'})
      requireThat(epoch===pageEpoch && identity===expected && id.account===identity.account && samePolicy(id.policy,identity.policy))
      return secret
    } catch (error) { secret.fill(0); throw error }
  }
  // The private coordinator authorizes one H2 grant, then only the H3
  // visitor's nonce-zero payment. A fresh profile has no local hold to consult.
  let grantAvailable=false, paymentAvailable=false, highestSeen=0
  function observe(s) {
    highestSeen=Math.max(highestSeen,s.height)
    grantAvailable=highestSeen===2 && s.height===2 && !s.owner
    paymentAvailable=highestSeen===3 && s.height===3 && s.owner?.nonce===0
  }
  const account=add(get,'p')
  function display(s) {
    requireThat(!s.owner || samePolicy(s.owner.policy,identity.policy))
    funded=!!s.owner
    if (guided) observe(s)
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
  async function openGuided(secret,h,epoch) {
    const id=await inWorker(secret.slice(),chain,{kind:'identify'})
    requireThat(epoch===pageEpoch && !ended())
    const s=certifiedState(h,profile.pins,id.account)
    openIdentity(id,s)
    sessionSecret=secret.slice()
    bindReservation()
    if (grantHeld()) await statusGrant()
  }
  const unlock=button(recoveryPanel,guided ? t('Open recovered wallet','Ouvrir le portefeuille récupéré') : t('Open or recover','Ouvrir ou récupérer'),async()=>{
    requireThat(armed && (guided ? recoveryMode && !identity : history))
    draft=null
    if (guided) {
      const epoch=pageEpoch, secret=take()
      try {
        const h=await currentGuided(epoch)
        await openGuided(secret,h,epoch)
      } finally { secret.fill(0) }
      return
    }
    const id=await inWorker(take(),chain,{kind:'identify'})
    openIdentity(id,certifiedState(history,profile.pins,id.account))
  })
  function openIdentity(id,s) {
    requireThat(!s.owner || samePolicy(s.owner.policy,id.policy))
    clearWallet()
    identity=id
    backup.textContent=''
    display(s)
    note.textContent=s.owner ? words.review : guided ? t('Wallet open. Request TEST when you’re ready.','Portefeuille ouvert. Demandez des TEST quand vous êtes prêt.') : words.grant
    if (guided && !grantAvailable && !paymentAvailable) note.textContent=t(
      'This wallet cannot send in this trial. Verify your receipt using its payment ID.',
      'Aucun envoi possible pour ce portefeuille pendant cet essai. Vérifiez le reçu avec son identifiant de paiement.')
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
  }
  const grantHelp=add(get,'p',words.grant)
  const grantRecord=add(get,'p')
  const grantKey=()=> 'test-grant-v1:'+chain+':'+identity.account
  function grantReceived(id) {
    grantRecord.textContent=t('Grant request received. Awaiting a certified balance.',
      'Demande de TEST reçue. En attente d’un solde certifié.')+' '+id
  }
  // Only use seals from the same independently replayed history as the balance.
  // The request digest excludes the sponsor signature, unlike the native txid.
  async function matchGrant(h) {
    const key=grantKey(), id=localStorage.getItem(key), epoch=pageEpoch
    if (id===null) return // New browser without a stored request reference.
    paymentAvailable=false
    const items=JSON.parse(h.payload.seals[2]).native_block.body.transactions
    const matches=items.filter(tx=>tx.body.kind==='sponsor_account' &&
      tx.body.actor==='sponsor' && tx.body.payload.account===identity.account)
    requireThat(matches.length===1 && validId(id))
    const {body,proof}=matches[0]
    requireThat(await grantId({body,proof})===id && epoch===pageEpoch &&
      !ended() && localStorage.getItem(key)===id)
    observe(certifiedState(h,profile.pins,identity.account))
  }
  async function statusGrant() {
    const key=grantKey(), id=localStorage.getItem(key), epoch=pageEpoch
    if (funded) {
      grantRecord.textContent=t('Verifying the saved request…','Vérification de la demande enregistrée…')
      try { await matchGrant(history) }
      catch {
        if (epoch===pageEpoch && !ended()) grantRecord.textContent=t(
          'Saved request could not be verified. Do not send again.',
          'Demande enregistrée non vérifiée. Ne la renvoyez pas.')
        return
      }
      grantRecord.textContent=t('TEST balance verified on this device.',
        'Solde TEST vérifié sur cet appareil.')
      return
    }
    grantRecord.textContent=t('Grant pending or unconfirmed. Do not request again.',
      'Demande de TEST en attente ou non confirmée. Ne la renvoyez pas.')+(validId(id) ? ' '+id : '')
    // Even a positive operator status cannot certify a grant; only native history can.
    if (validId(id) && typeof bindings.status==='function') {
      try {
        const ack=await bindings.status(id)
        if (epoch===pageEpoch && !ended() && ack?.id===id)
          grantRecord.textContent=t('Grant request received; native confirmation pending.',
            'Demande de TEST reçue; confirmation native en attente.')+' '+id
      } catch { /* Keep exact-ID hold and read-only recovery. */ }
    }
  }
  const checkGrant=button(get,t('Check TEST grant','Vérifier la demande de TEST'),refresh)
  function grantHeld() {
    if (!guided || !identity) return false
    try { return localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null }
    catch { return true }
  }
  const grant=button(get,t('Request TEST once','Demander des TEST une fois'),async()=>{
    requireThat(armed && identity && !uncertain)
    const epoch=pageEpoch
    const h=await read()
    requireThat(epoch===pageEpoch)
    const s=certifiedState(h,profile.pins,identity.account)
    requireThat(!s.owner && (visitor || bindings.roster?.[s.sponsorNonce]===identity.account))
    if (guided) { observe(s); requireThat(grantAvailable) }
    const key=grantKey()
    await navigator.locks.request(key,async()=>{
      requireThat(localStorage.getItem(key)===null)
      const secret=await reauthenticate()
      try {
        const proof=await inWorker(secret,chain,visitor
          ? {kind:'visitor_grant',state:s,account:identity.account,ttlBlocks}
          : {kind:'grant',state:s,account:identity.account,slot:s.sponsorNonce})
        requireThat(epoch===pageEpoch && !ended())
        const id=guided ? await grantId(proof) : 'hold'
        requireThat(epoch===pageEpoch && !ended())
        localStorage.setItem(key,id)
        requireThat(localStorage.getItem(key)===id)
        if (guided) {
          grantRecord.textContent=t('Grant pending or unconfirmed. Do not request again.',
            'Demande de TEST en attente ou non confirmée. Ne la renvoyez pas.')+' '+id
          const ack=await bindings.grant(proof)
          requireThat(ack?.id===id)
          if (epoch===pageEpoch && !ended()) grantReceived(id)
          note.textContent=t('Use Check TEST grant to verify progress without resending.',
            'Vérifiez la demande de TEST sans la renvoyer.')
        } else await bindings.grant(proof)
      } finally { if (secret.byteLength) secret.fill(0) }
    })
    if (!guided) await refresh()
  })
  const payHelp=add(pay,'p',words.review)
  const to=input(pay,t('Receiving wallet','Portefeuille destinataire'))
  if (namedRecipient) { to.value=namedRecipient; to.readOnly=true }
  const amount=input(pay,t('Amount in TEST','Montant en TEST'))
  amount.inputMode='numeric'
  // The guided route is bound to the existing private 7 TEST authorization.
  // Reject drift before creating a draft or reserving a nonce in signOnce.
  const privateAmount='7'
  if (guided) { amount.value=privateAmount; amount.readOnly=true }
  const review=add(pay,'p')
  to.oninput=amount.oninput=()=>{draft=null;review.textContent='';buttons()}
  const prepare=button(pay,t('Review payment','Examiner le paiement'),async()=>{
    requireThat(armed && identity && !uncertain && (namedRecipient ? to.value===namedRecipient : address(to.value)) &&
      to.value!==identity.account &&
      (guided ? amount.value===privateAmount : /^[1-9][0-9]{0,4}$/.test(amount.value)))
    const reviewedAmount=amount.value, reviewedTo=to.value
    const s=certifiedState(await read(),profile.pins,identity.account,reviewedTo)
    if (guided) { observe(s); await matchGrant(history); requireThat(paymentAvailable) }
    requireThat(amount.value===reviewedAmount && to.value===reviewedTo)
    requireThat(s.owner && samePolicy(s.owner.policy,identity.policy) && s.owner.balance>=Number(amount.value)+9)
    draft={kind:'pay',from:identity.account,to:to.value,amount:Number(amount.value),fee:9,nonce:s.owner.nonce,
      reviewedNativeRecipient:to.value===namedRecipient ? namedRecipient : null}
    review.textContent=draft.from+' → '+draft.to+' · '+draft.amount+' TEST + 9 TEST = '+(draft.amount+9)+' TEST'
    note.textContent=guided ? t('Check the recipient and total, then sign and send once.','Vérifiez le destinataire et le total, puis signez et envoyez une seule fois.') : t('Re-enter your local code, then sign once.','Ressaisissez votre code local, puis signez une fois.')
  })
  const send=button(pay,t('Sign and send once','Signer et envoyer une fois'),async()=>{
    requireThat(armed && draft && !uncertain && draft.amount===Number(amount.value) && draft.to===to.value)
    requireThat(!guided || (draft.amount===Number(privateAmount) && draft.to===namedRecipient))
    const intent=draft, epoch=pageEpoch
    draft=null
    const h=await read()
    requireThat(epoch===pageEpoch)
    const state=certifiedState(h,profile.pins,intent.from,intent.to)
    if (guided) {
      observe(state)
      await matchGrant(h)
      requireThat(paymentAvailable && intent.nonce===0 && !ended())
    }
    const secret=await reauthenticate()
    try {
      requireThat(epoch===pageEpoch && !ended())
      const signed=await signOnce(secret,chain,{...intent,state})
      requireThat(epoch===pageEpoch && !ended())
      uncertain=true
      activeNonce=intent.nonce
      activeId=signed.id
      latest.value=signed.id
      latest.readOnly=true
      note.textContent=words.pending
      await bindings.submit(signed.wire)
    } finally { if (secret.byteLength) secret.fill(0) }
    // An HTTP answer never establishes admission or finality.
  })
  const earlier=input(verify,t('Earlier ID (optional)','Identifiant antérieur (facultatif)'))
  const latest=input(verify,t('Payment ID','Identifiant du paiement'))
  const result=add(verify,'p')
  const check=button(verify,t('Verify receipts locally','Vérifier les reçus localement'),async()=>{
    result.textContent=''
    const ids=[earlier.value.trim(),latest.value.trim()].filter(Boolean)
    requireThat(enabled && (!activeId || ids.includes(activeId)))
    let verifiedState
    const epoch=pageEpoch
    const v=await verifyReturn(lang,profile.origins,profile.pins,ids,recover,async(h,id)=>{
      const proof=await payment(h,id)
      if (guided) {
        requireThat(identity && proof.sender===identity.account && proof.height===4)
        verifiedState=certifiedState(h,profile.pins,identity.account)
        requireThat(verifiedState.owner?.nonce===1)
      }
      if (activeId===id) {
        const index=h.rows[proof.height-1].ids.indexOf(id)
        const tx=JSON.parse(h.payload.seals[proof.height-1]).native_block.body.transactions[index]
        requireThat(identity && proof.sender===identity.account && tx.body.actor===identity.account &&
          tx.body.nonce===activeNonce && tx.body.kind==='transfer')
      }
      return proof
    },{privateSingle})
    requireThat(epoch===pageEpoch && !ended())
    if (guided) display(verifiedState)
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
    if (guided) {
      recoveryPanel.hidden=!recoveryMode || !!identity
      create.hidden=recoveryMode || !!identity
      returning.hidden=!!identity
      returning.textContent=recoveryMode ? t('Back to wallet creation','Revenir à la création') : t('Recover a wallet','Récupérer un portefeuille')
      checkGrant.hidden=!identity || funded || !grantHeld()
      grantRecord.hidden=!identity
      grant.hidden=grantHelp.hidden=!identity || funded
      for (const panel of [discover,watch,pay,verify,introduce]) panel.hidden=!identity
      pay.hidden=!identity || !funded
      payHelp.textContent=paymentAvailable ? words.review : t(
        'Payment closed. Only receipt verification is available.',
        'Paiement terminé. Seule la vérification du reçu reste disponible.')
    }
    if (ended()) {
      for (const control of controls) control.disabled=true
      note.textContent=t('This private test link has expired. Ask for a fresh link. If you already sent a request or payment, do not send it again.',
        'Ce lien d’essai privé a expiré. Demandez un nouveau lien. Si vous avez déjà envoyé une demande ou un paiement, ne le renvoyez pas.')
      return
    }
    if (!armed || busy) return
    create.disabled=(guided ? recoveryMode : !history) || !!identity || !!backup.textContent
    unlock.disabled=(guided ? !recoveryMode || !!identity || !validId(code.value.trim().toLowerCase()) : !history) || uncertain
    code.disabled=(guided ? !recoveryMode || !!identity : !history) || uncertain
    const held=grantHeld()
    grant.disabled=!identity || uncertain || (guided && (!grantAvailable || held))
    if (guided) grantHelp.textContent=!grantAvailable && !funded ? t(
      'The grant stage has closed. Recover the original wallet to check its receipt.',
      'L’attribution est terminée. Récupérez le portefeuille initial pour vérifier son reçu.') : held ? t('The grant may already have been requested, or local storage is unavailable. Do not request again.',
      'L’attribution a peut-être déjà été demandée, ou le stockage local est indisponible. Ne refaites pas la demande.') : words.grant
    prepare.disabled=!identity || uncertain || (guided && !paymentAvailable)
    send.disabled=!draft || uncertain || (guided && !paymentAvailable)
  }
  function clearWallet() {
    if (sessionSecret) sessionSecret.fill(0)
    sessionSecret=null
    funded=false
    paymentAvailable=grantAvailable=false
    if (guided) { backupPanel.hidden=true; backupPanel.open=false }
    draft=null
    identity=null
    activeId=null
    activeNonce=null
    uncertain=false
    for (const item of [code,to,amount,earlier,latest]) item.value=''
    to.value=namedRecipient??''
    if (guided) amount.value=privateAmount
    latest.readOnly=false
    for (const item of [backup,account,review,result,grantRecord]) item.textContent=''
  }
  root.ownerDocument.defaultView.addEventListener('pagehide',()=>{
    pageEpoch++
    recoveryMode=false
    clearWallet()
    history=null
    block.textContent=''
    note.textContent=enabled ? (guided && armed ? guide : words.waiting) : ''
    buttons()
  })
  function expire() {
    pageEpoch++
    recoveryMode=false
    clearWallet()
    history=null
    buttons()
  }
  if (guided) {
    for (const el of [create,unlock,grant]) el.setAttribute('aria-describedby','private-wallet-status')
    code.oninput=buttons
    if (exactEnd!==null) {
      const timer=setTimeout(expire,Math.max(0,Math.min(2147483647,exactEnd*1000-Date.now())))
      root.ownerDocument.defaultView.addEventListener('pagehide',()=>clearTimeout(timer))
    }
  }
  buttons()
}
