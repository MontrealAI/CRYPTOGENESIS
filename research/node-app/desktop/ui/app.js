;(() => {
  'use strict'
  // Retain authority only in this tab's memory. No cookie, storage, URL or log.
  let token = location.hash.slice(1)
  history.replaceState(null, '', '/')
  const el = id => document.getElementById(id)
  const copy = {
    scope: ['TEST only · Unsigned preview', 'TEST seulement · Aperçu non signé'],
    title: ['Check a receipt on this device', 'Vérifiez un reçu sur cet appareil'],
    intro: [
      'Check a sample payment offline. No wallet needed. TEST has no monetary value.',
      'Vérifiez un exemple de paiement hors ligne, sans portefeuille. Les unités TEST n’ont aucune valeur monétaire.'
    ],
    verify: ['Verify history', 'Vérifier l’historique'],
    preserve: ['Help preserve the network', 'Aider à préserver le réseau'],
    pause: ['Pause sharing', 'Suspendre le partage'],
    resume: ['Resume sharing', 'Reprendre le partage'],
    stop: ['Stop sharing', 'Arrêter le partage'],
    quit: ['Quit', 'Quitter'],
    offer: ['Keep a proof mirror on this computer', 'Conserver un miroir de preuves sur cet ordinateur'],
    privacy: [
      'Save verified public proofs in Helia (IPFS) on this device. You can keep a copy without sharing. A mirror never votes.',
      'Enregistrez les preuves publiques vérifiées dans Helia (IPFS) sur cet appareil. Vous pouvez garder une copie sans la partager. Un miroir ne vote jamais.'
    ],
    external: ['Internet sharing is unavailable. No peer announcements or external proof downloads.', 'Le partage sur Internet est indisponible. Aucune annonce aux pairs ni aucun téléchargement externe de preuves.'],
    allowLocal: ['Optional · Allow other programs on this computer to request and keep copies.', 'Facultatif · Permettre aux autres programmes de cet ordinateur de demander et de conserver des copies.'],
    recheck: ['Check and repair saved copy', 'Vérifier et réparer la copie enregistrée'],
    save: ['Verify and save only', 'Vérifier et enregistrer sans partager'],
    saving: ['Saving a local copy…', 'Enregistrement d’une copie locale…'],
    saved: ['Public proofs saved on this device. Sharing is off.', 'Preuves publiques enregistrées sur cet appareil. Le partage est désactivé.'],
    history: ['Public sample', 'Exemple public'],
    sample: ['11 blocks · 46 objects', '11 blocs · 46 objets'],
    download: ['Initial download', 'Téléchargement initial'],
    included: ['0 bytes · Included', '0 octet · Fichiers inclus'],
    size: ['Proof data', 'Données de preuve'],
    estimate: ['7,249,097 bytes · 16 MiB cap', '7 249 097 octets · Limite de 16 Mio'],
    disk: ['Required free space', 'Espace libre requis'],
    reserve: ['128 MiB including overhead', '128 Mio, fichiers de travail compris'],
    budget: ['Daily sending limit', 'Limite quotidienne d’envoi'],
    small: ['16 MiB', '16 Mio'],
    medium: ['64 MiB', '64 Mio'],
    large: ['256 MiB', '256 Mio'],
    terms: [
      'Proof bytes count before sending, even on failure. Sharing pauses at the limit. The allowance resets at midnight UTC. No incoming proof downloads.',
      'Les octets de preuve sont comptés avant l’envoi, même en cas d’échec. Le partage est suspendu à la limite. Le compteur revient à zéro à minuit UTC. Aucun téléchargement de preuves.'
    ],
    retention: [
      'Pause to resume later. Stop to require new consent. Both keep your local copy. Other programs may retain their copies.',
      'Suspendez le partage pour le reprendre plus tard. Si vous l’arrêtez, vous devrez redonner votre accord. Votre copie locale est conservée dans les deux cas. Les autres programmes peuvent garder leurs copies.'
    ],
    consent: ['Keep a verified copy on this device.', 'Conserver une copie vérifiée sur cet appareil.'],
    start: ['Save and share on this computer', 'Enregistrer et partager sur cet ordinateur'],
    cancel: ['Cancel', 'Annuler'],
    verified: ['Sample receipt verified on this device', 'Reçu d’exemple vérifié sur cet appareil'],
    event: ['Bob received 7 TEST. The sender paid a 9 TEST fee.', 'Bob a reçu 7 TEST. L’expéditeur a payé 9 TEST de frais.'],
    another: ['Check another verified sample payment', 'Consulter un autre exemple de paiement vérifié'],
    only: ['Only the six payments in this verified history are available.', 'Seuls les six paiements de cet historique vérifié sont disponibles.'],
    network: ['Network', 'Réseau'],
    block: ['Certified block', 'Bloc certifié'],
    checked: [
      'This device checked signatures and replayed the payment. This historical receipt gives no spendable balance.',
      'Cet appareil a vérifié les signatures et rejoué le paiement. Ce reçu historique ne donne aucun solde à dépenser.'
    ],
    how: ['How was this verified?', 'Comment le reçu a-t-il été vérifié?'],
    explain: [
      'The native verifier checked the expected TEST history, authorized validators, quorum certificates, witnesses and payment settlement through block 11. A stored copy alone cannot confirm the live network.',
      'Le vérificateur natif a contrôlé l’historique TEST attendu, les validateurs autorisés, les certificats de quorum, les témoins et le règlement du paiement jusqu’au bloc 11. Une copie locale ne confirme pas l’état actuel du réseau.'
    ],
    transaction: ['Transaction', 'Transaction'],
    receipt: ['Receipt address', 'Adresse du reçu'],
    reads: ['Source reads in this check', 'Lectures de la source pendant la vérification'],
    verification: ['Verification', 'Vérification'],
    idle: ['Ready to verify the sample', 'Prêt à vérifier l’exemple'],
    none: ['No earlier check recorded', 'Aucune vérification antérieure enregistrée'],
    checking: ['Verifying history…', 'Vérification de l’historique…'],
    ready: ['Verified through block 11', 'Vérification réussie jusqu’au bloc 11'],
    previous: ['Last verified · ', 'Dernière vérification réussie · '],
    connection: ['Connectivity', 'Connexion'],
    offline: ['Offline · Read-only', 'Hors ligne · Lecture seule'],
    never: ['Live network never checked', 'Réseau en direct jamais vérifié'],
    sharing: ['Sharing', 'Partage'],
    off: ['Off', 'Désactivé'],
    starting: ['Starting…', 'Démarrage…'],
    serving: ['Serving on this computer', 'Partage sur cet ordinateur'],
    paused: ['Paused', 'Suspendu'],
    draining: ['Waiting for acknowledgement', 'En attente de l’accusé de réception'],
    drainingHelp: [
      'Daily sending limit reached. No new transfers. NODE will wait up to 60 seconds for the final acknowledgement. You can stop sharing now.',
      'Limite quotidienne d’envoi atteinte. Aucun nouveau transfert. NODE attendra jusqu’à 60 secondes pour recevoir le dernier accusé de réception. Vous pouvez arrêter le partage dès maintenant.'
    ],
    limit: ['Stopped at the limit', 'Limite atteinte'],
    pausedHelp: ['Sharing is paused. Resume to finish saving, check the proofs and share on this computer.', 'Le partage est suspendu. Reprenez-le pour terminer l’enregistrement, vérifier les preuves et les partager sur cet ordinateur.'],
    servingHelp: ['Pause before checking again. Stop to turn off sharing until you give consent again.', 'Suspendez le partage avant de vérifier de nouveau. Arrêtez-le pour exiger un nouvel accord.'],
    limitHelp: ['Try again after midnight UTC. NODE will recheck the proofs first.', 'Réessayez après minuit UTC. NODE vérifiera d’abord les preuves.'],
    partial: ['Saving may be incomplete. Check and repair the copy to resume.', 'L’enregistrement est peut-être incomplet. Vérifiez et réparez la copie pour reprendre.'],
    kept: ['Local data hasn’t been checked this session. Check and repair the copy before relying on it.', 'Les données locales n’ont pas été vérifiées pendant cette session. Vérifiez et réparez la copie avant de vous y fier.'],
    localOnly: ['No Internet transfers', 'Aucun transfert Internet'],
    usage: ['Proof mirror activity', 'Activité du miroir de preuves'],
    stored: ['Size of retained files including metadata', 'Taille des fichiers conservés, métadonnées comprises'],
    bytes: [' bytes', ' octets'],
    objects: [' objects at last audit', ' objets au dernier contrôle'],
    charged: ['Outgoing proof bytes today', 'Octets de preuve comptés aujourd’hui'],
    max: [' MiB per UTC day', ' Mio par jour UTC'],
    ack: ['Acknowledged deliveries', 'Envois avec accusé de réception'],
    acks: ['Does not count people or verified receipts.', 'Ce nombre ne mesure ni les personnes ni les reçus vérifiés.'],
    advanced: ['Advanced', 'Options avancées'],
    port: ['Local proof port', 'Port local du miroir'],
    local: [
      'Only programs on this computer can request a copy. The public archive contains no wallet or keys for signing.',
      'Seuls les programmes sur cet ordinateur peuvent demander une copie. L’archive publique ne contient ni portefeuille ni clés de signature.'
    ],
    closing: [
      'Quit stops this app and sharing. Closing the tab stops the app after two minutes without contact. Sharing never starts automatically.',
      'Quitter arrête l’application et le partage. Si vous fermez l’onglet, l’application s’arrête après deux minutes sans contact. Le partage ne démarre jamais automatiquement.'
    ],
    stopped: ['Quit requested. You can close this tab.', 'Arrêt demandé. Vous pouvez fermer cet onglet.'],
    waiting: ['Connecting to the local app…', 'Connexion à l’application locale…'],
    unknown: ['Unconfirmed', 'Non confirmé'],
    attention: ['Needs attention', 'À vérifier'],
    lost: [
      'Local controls unavailable. Sharing status is unknown. Close this tab, wait two minutes, then reopen NODE.',
      'Commandes locales indisponibles. L’état du partage est inconnu. Fermez cet onglet, attendez deux minutes, puis rouvrez NODE.'
    ],
    diskError: ['Free up space outside NODE until at least 128 MiB is available, then retry.', 'Libérez au moins 128 Mio d’espace en dehors de NODE, puis réessayez.'],
    verifyError: ['The proof could not be verified. Keep the original and retry Verify history.', 'La preuve n’a pas pu être vérifiée. Gardez l’original et choisissez de nouveau « Vérifier l’historique ».'],
    store: ['The proof store is unavailable. Keep the files and reopen NODE.', 'Les preuves locales sont inaccessibles. Conservez les fichiers et rouvrez NODE.'],
    storageError: ['Sharing has stopped. NODE could not save your choice. Check disk space before reopening, then choose Stop again if shown.', 'Le partage a cessé. NODE n’a pas pu enregistrer votre choix. Vérifiez l’espace libre avant de rouvrir NODE, puis choisissez Arrêter si cette option s’affiche.'],
    busy: ['A check is already running. Wait for it to finish.', 'Une vérification est en cours. Attendez la fin de l’opération.']
  }
  let lang = navigator.language.toLowerCase().startsWith('fr') ? 'fr' : 'en'
  let state = null, failed = !token, pending = false, quitting = false, timer, focusResult = false
  const tr = k => copy[k][lang === 'fr' ? 1 : 0]
  function write(id, value) {
    if (el(id).textContent !== String(value)) el(id).textContent = value
  }
  function translate() {
    document.documentElement.lang = lang === 'fr' ? 'fr-CA' : 'en'
    for (const id of ['en','fr']) el(id).setAttribute('aria-pressed',String(lang===id))
    for (const node of document.querySelectorAll('[data-i]')) node.textContent = tr(node.dataset.i)
  }
  function offer(show) {
    el('limits').hidden = !show
    el('preserve').setAttribute('aria-expanded',String(show))
    el('consent').checked = el('local').checked = false
    el('budgetBox').hidden = true
    if (show && state) el('limit').value = String(state.limitMiB)
    write('start',tr('save'))
    el('start').disabled = true
    if (show) el('offer').focus()
  }
  let selected = 7
  el('another').onchange = () => {selected = Number(el('another').value); render()}
  function payments(rows) {
    const block = lang === 'fr' ? 'Bloc' : 'Block'
    const choices = el('another')
    if (choices.lang !== lang || choices.length !== rows.length) {
      choices.replaceChildren(...rows.map(r=>new Option(block+' '+r.block+' · '+r.amount+' TEST', r.block)))
      choices.lang = lang
    }
    choices.value = String(selected)
    const row = rows.find(r=>r.block===selected)
    write('tx',row.tx)
    write('cid',row.cid)
    write('block',row.block)
    write('event',lang==='fr' ? 'Bob a reçu '+row.amount+' TEST. L’expéditeur a payé '+row.fee+' TEST de frais.' :
      'Bob received '+row.amount+' TEST. The sender paid a '+row.fee+' TEST fee.')
  }
  function render() {
    const s = state
    const linked = !!s && !failed && !quitting
    const mode = linked ? s.sharing : 'unknown'
    const checking = linked && s.state === 'checking'
    const verified = linked && s.state === 'ready' && s.verified === true
    const label = verified ? 'ready' : checking ? 'checking' :
      !linked ? 'unknown' : s.state === 'idle' ? 'idle' : 'attention'
    const number = n => Number.isSafeInteger(n) && n >= 0 ? n.toLocaleString(document.documentElement.lang) : '—'
    el('verified').dataset.state = linked ? s.state : 'unknown'
    el('sharing').dataset.sharing = mode
    write('verified',tr(label))
    write('sharing',tr(mode))
    const date = s?.lastVerified ? new Date(s.lastVerified) : null
    write('when', date && Number.isFinite(date.getTime()) ? tr('previous') + date.toLocaleString(document.documentElement.lang) : linked ? tr('none') : '')
    write('traffic', tr('localOnly'))
    write('help', mode === 'off' && s.saved && verified ? tr('saved') : mode === 'off' && (s.bytes || s.objects) ? tr(s.objects ? 'kept' : 'partial') : ['limit','paused','serving','draining'].includes(mode) ? tr(mode+'Help') : '')
    write('progress', quitting ? tr('stopped') : failed ? '' : !s ? tr('waiting') : checking ? tr('checking') : '')
    const reason = {disk:'diskError',verify:'verifyError',store:'store',busy:'busy'}[s?.error]
    write('error', failed ? tr(storageError ? 'storageError' : 'lost') : linked && (reason || s.state === 'error') ? tr(reason || 'verifyError') : '')
    el('en').disabled = el('fr').disabled = pending
    el('quit').disabled = !linked || pending
    el('verify').disabled = !linked || pending || checking || ['starting','serving','draining'].includes(mode)
    el('preserve').hidden = linked && mode !== 'off'
    el('recheck').hidden = !linked || mode !== 'off' || (!s.bytes && !s.objects)
    el('recheck').disabled = pending || checking
    el('preserve').disabled = !linked || pending || checking
    if (mode !== 'off' && !el('limits').hidden) offer(false)
    const local = el('local').checked
    el('budgetBox').hidden = !local
    write('start',tr(local ? 'start' : 'save'))
    el('start').disabled = el('preserve').disabled || !el('consent').checked
    el('pause').hidden = mode !== 'serving'
    el('resume').hidden = !['paused','limit'].includes(mode)
    el('stop').hidden = ['off','unknown'].includes(mode)
    el('pause').disabled = el('stop').disabled = pending
    el('resume').disabled = pending || checking
    if (verified) payments(s.receipts)
    el('result').hidden = !verified
    write('reads', verified ? number(s.sourceReads) : '—')
    el('usage').hidden = !linked || (mode === 'off' && !s.bytes && !s.used && !s.deliveries)
    write('bytes',number(s?.bytes) + tr('bytes'))
    write('objects',number(s?.objects) + tr('objects'))
    write('used',number(s?.used))
    write('allowance',number(s?.limitMiB) + tr('max'))
    write('deliveries',number(s?.deliveries))
    write('port', mode === 'serving' && s.port ? s.port : '—')
    if (focusResult && verified && !pending) {
      focusResult = false
      el('outcome').focus()
    }
    if (failed || (!pending && s?.state === 'error')) focusResult = false
  }
  let failures = 0, storageError = false
  let queue = Promise.resolve()
  function request(action, fields={}) {
    clearTimeout(timer)
    if (quitting || !token) return
    if (action !== 'status') {
      if (pending) return
      pending = true
      if (action === 'verify' || action === 'retain') {focusResult = true; selected = 7}
      render()
    }
    queue = queue.then(async () => {
      try {
        const response = await fetch('/api',{
          method:'POST', headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},
          body:JSON.stringify({action,...fields}), cache:'no-store', credentials:'omit',
          redirect:'error', signal:AbortSignal.timeout(10000)
        })
        if (response.status === 507) storageError = true
        if (!response.ok) throw new Error('Unavailable')
        if (action === 'quit') {
          quitting = true
          token = ''
          state = null
        } else {
          const next = await response.json()
          if (!['idle','checking','ready','error'].includes(next.state) ||
              !['off','saving','starting','serving','draining','paused','limit'].includes(next.sharing)) throw new Error('Unexpected status')
          state = next
          if (['en','fr'].includes(next.language) && lang !== next.language) {
            lang = next.language
            translate()
          }
        }
        failures = 0
        failed = false
      } catch {
        failures++
        failed = true
      } finally {
        if (action !== 'status') pending = false
        render()
        if (!quitting && !pending && failures < 3 && !storageError) timer = setTimeout(()=>request('status'),state?.state==='checking' ? 400 : 1000)
      }
    })
  }
  for (const language of ['en','fr']) el(language).onclick = () => {
    lang = language
    translate()
    render()
    request('language',{language})
  }
  el('recheck').onclick = () => {offer(false);request('retain',{consent:true})}
  el('preserve').onclick = () => offer(el('limits').hidden)
  el('cancel').onclick = () => {offer(false);el('preserve').focus()}
  el('consent').onchange = render
  el('local').onchange = render
  el('limit').onchange = () => {el('consent').checked=false;render()}
  el('start').onclick = () => {
    if (!el('consent').checked || state?.sharing !== 'off') return
    const local = el('local').checked
    const cap = Number(el('limit').value)
    offer(false)
    if (local) request('preserve',{consent:true,local:true,limitMiB:cap})
    else request('retain',{consent:true})
  }
  for (const id of ['verify','pause','resume','stop','quit']) el(id).onclick = () => request(id)
  translate()
  render()
  request('status')
})()
