// No secret, account or passphrase is persisted by this page.
;(() => {
  'use strict'
  const api = globalThis.testIdentity
  if (location.protocol !== 'file:' || location.hostname || window.top !== window ||
      !isSecureContext || !globalThis.crypto?.subtle || !api ||
      api.genesis !== snapshot.genesis || api.chain !== snapshot.chain ||
      typeof globalThis.verifyHistory !== 'function' ||
      typeof String.prototype.isWellFormed !== 'function') return

  const get = id => document.getElementById(id)
  const fr = {
    purpose: 'Créez une identité TEST locale ou récupérez celle créée avec cet outil. Les inscriptions et paiements publics sont fermés.',
    create: 'Créer', recover: 'Récupérer',
    scope: 'Utilisez une phrase secrète inédite réservée à TEST. Ne saisissez jamais de mots de récupération ni de mot de passe réel. Conservez la sauvegarde chiffrée et la phrase séparément.',
    vault: 'Sauvegarde TEST-Y', secret: 'Phrase secrète unique · de 16 à 256 caractères',
    confirm: 'Répétez la phrase secrète', createAction: 'Créer la sauvegarde chiffrée',
    recoverAction: 'Récupérer mon identité', public: 'Identité locale', account: 'Compte proposé',
    fingerprint: 'Empreinte de la fiche publique',
    checkAgain: 'Après récupération dans un autre navigateur vierge, comparez toute l’empreinte. Cette identité n’a aucun solde TEST et ne peut pas signer pour un autre participant.',
    save: 'Enregistrer la sauvegarde chiffrée ↓', done: 'Effacer',
    independent: 'Vérification indépendante', history: 'Vérifier un historique enregistré',
    explain: 'Choisissez TEST-Y-H15.zip. Vérifiez les 31 fichiers, puis cherchez l’identifiant d’une enveloppe. La vérification porte sur les blocs 1 à 15. Si le reçu manque, le paiement reste en suspens. Ne le renvoyez jamais.',
    saved: 'Facultatif · Comparer un reçu TEST-Y enregistré (.json)',
    hint: 'Choisissez le reçu public du lecteur de blocs. Utilisez l’identifiant d’origine que vous avez conservé. Ne sélectionnez jamais une sauvegarde de portefeuille.',
    id: 'Identifiant complet de l’enveloppe · SHA-256'
  }
  const en = { recoverAction: 'Recover my identity' }
  for (const node of document.querySelectorAll('[data-phrase]')) en[node.dataset.phrase] = node.textContent
  let french = navigator.language.toLowerCase().startsWith('fr')
  let restore = false
  let url
  let downloadRequested = false
  let generation = 0
  let verified = false
  let transfers = []
  let comparison = 0
  const t = (english, translated) => french ? translated : english
  const messages = new Map()
  function message (id, english, translated) {
    messages.set(id, [english, translated])
    get(id).textContent = t(english, translated)
  }
  const status = (english, translated) => message('status', english, translated)

  function reset (recover) {
    generation++
    restore = recover
    if (url) URL.revokeObjectURL(url)
    url = undefined
    downloadRequested = false
    get('save').removeAttribute('href')
    get('save').hidden = true
    get('account').textContent = get('fingerprint').textContent = ''
    status('', '')
    get('form').reset()
    get('inputs').disabled = false
    get('form').hidden = false
    get('result').hidden = true
    get('new').setAttribute('aria-pressed', String(!restore))
    get('return').setAttribute('aria-pressed', String(restore))
    get('restore').hidden = !restore
    get('vault').required = restore
    get('newOnly').hidden = restore
    get('confirm').required = !restore
    get('go').textContent = (french ? fr : en)[restore ? 'recoverAction' : 'createAction']
  }

  function language () {
    document.documentElement.lang = t('en', 'fr')
    get('lang').lang = t('fr', 'en')
    get('lang').textContent = t('Français', 'English')
    for (const node of document.querySelectorAll('[data-phrase]')) {
      node.textContent = (french ? fr : en)[node.dataset.phrase]
    }
    get('go').textContent = (french ? fr : en)[restore ? 'recoverAction' : 'createAction']
    for (const [id, words] of messages) get(id).textContent = t(...words)
    if (verified) lookup(false)
  }

  function switchMode (recover) {
    if (url && !downloadRequested && !window.confirm(t(
      'Discard this identity without downloading the backup?',
      'Abandonner cette identité sans télécharger la sauvegarde ?'))) return
    reset(recover)
  }
  get('save').onclick = () => {
    downloadRequested = true
    status('Confirm that the backup file was saved before clearing or closing.',
      'Vérifiez que la sauvegarde a bien été enregistrée avant d’effacer ou de fermer.')
  }
  get('new').onclick = () => switchMode(false)
  get('return').onclick = get('forget').onclick = () => switchMode(true)
  get('lang').onclick = () => { french = !french; language() }
  get('form').onsubmit = async event => {
    event.preventDefault()
    if (get('inputs').disabled || get('form').hidden) return
    const ticket = ++generation
    const pass = get('secret').value
    const file = get('vault').files[0]
    if (!restore && pass !== get('confirm').value) {
      status('Passphrases differ. Please retype them.', 'Les phrases diffèrent. Saisissez-les à nouveau.')
      return
    }
    if (!restore && !api.accepts(pass)) {
      status('Use 16–256 characters with at least 8 distinct non-space characters. Avoid leading or trailing spaces.',
        'Utilisez de 16 à 256 caractères, dont 8 différents hors espaces, sans espace au début ni à la fin.')
      return
    }
    const recovering = restore
    get('inputs').disabled = true
    get('form').reset()
    status('Working offline…', 'Traitement hors ligne…')
    try {
      if (recovering && (!file || file.size !== api.size)) throw Error()
      const id = recovering ? await api.recover(new Uint8Array(await file.arrayBuffer()), pass) : await api.create(pass)
      if (generation !== ticket) return
      if (!recovering) {
        url = URL.createObjectURL(new Blob([id.backup], { type: 'application/octet-stream' }))
        get('save').href = url
        get('save').download = 'TEST-Y-' + id.account.slice(0, 12) + '.testy'
        get('save').hidden = false
      }
      get('account').textContent = id.account
      get('fingerprint').textContent = id.fingerprint
      get('form').hidden = true
      get('result').hidden = false
      if (recovering) status('Recovered locally.', 'Identité récupérée localement.')
      else status('Save your backup before closing or changing modes.', 'Enregistrez la sauvegarde avant de fermer ou de changer de mode.')
    } catch {
      if (generation === ticket) status('Could not open this identity. Check the file, passphrase and browser.',
        'Ouverture impossible. Vérifiez le fichier, la phrase secrète et le navigateur.')
    } finally {
      if (generation === ticket) get('inputs').disabled = false
    }
  }

  function clearComparison () {
    comparison++
    get('saved').value = ''
    get('compare').hidden = true
    message('match', '', '')
  }
  const originalId = () => get('envelope').value.trim().toLowerCase()
  function lookup (changed = true) {
    if (changed) clearComparison()
    const id = originalId()
    const payment = transfers.find(r => r.id === id)
    const row = payment || snapshot.receipts.find(r => r.id === id)
    get('compare').hidden = !verified || !payment
    get('receipt').textContent = !verified || !id ? '' : !row ?
      t('No match through block 15. Do not resend.', 'Aucun résultat jusqu’au bloc 15. Ne renvoyez rien.') :
      t('Block ', 'Bloc ') + row.height + ' · ' + row.id + (payment ?
        ' · ' + row.actor + ' → ' + row.to + ' · ' + row.amount +
        t(' atoms + fee of ', ' atomes + frais de ') + row.fee +
        t(' atoms. Do not resend.', ' atomes. Ne renvoyez rien.') : '')
  }

  get('saved').onchange = async () => {
    const ticket = ++comparison
    const id = originalId()
    const payment = transfers.find(r => r.id === id)
    const file = get('saved').files[0]
    get('saved').value = ''
    message('match', '', '')
    if (!verified || !payment || !file) return
    // Compare with the locally reconstructed bytes. Never parse imported data
    // or use its ID, filename or fields to choose the transaction.
    const expected = new TextEncoder().encode(payment.receipt)
    let matched = false
    try {
      if (file.size === expected.length) {
        const bytes = new Uint8Array(await file.arrayBuffer())
        matched = bytes.length === expected.length && expected.every((b, i) => b === bytes[i])
      }
    } catch { /* Leave the comparison unconfirmed. */ }
    if (ticket !== comparison || id !== originalId()) return
    if (matched) {
      message('match', 'Exact match with the signed history through block 15. Current network status unknown.',
        'Correspondance exacte avec l’historique signé jusqu’au bloc 15. L’état actuel du réseau demeure inconnu.')
    } else {
      message('match', 'Receipt could not be matched. Check the file and original ID. Do not resend.',
        'Correspondance impossible à confirmer. Vérifiez le fichier et l’identifiant d’origine. Ne renvoyez rien.')
    }
  }

  function showHistory () {
    message('checked', '15 blocks linked. 180 signatures verified. Use the observer for state replay.',
      '15 blocs liés. 180 signatures vérifiées. Utilisez l’observateur pour rejouer les états.')
    get('lookup').hidden = false
    lookup()
  }
  get('envelope').oninput = lookup
  get('history').onchange = async () => {
    if (get('history').disabled) return
    const file = get('history').files[0]
    get('history').disabled = true
    verified = false
    transfers = []
    clearComparison()
    get('lookup').hidden = true
    get('receipt').textContent = get('envelope').value = ''
    message('checked', 'Checking…', 'Vérification…')
    try {
      if (!file || file.size !== snapshot.bytes) throw Error()
      const raw = new Uint8Array(await file.arrayBuffer())
      const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', raw))
      if (Array.from(hash, b => b.toString(16).padStart(2, '0')).join('') !== snapshot.sha256) throw Error()
      const records = new Map(snapshot.files.map(([name, start, size]) => [name, raw.subarray(start, start + size)]))
      const proof = await globalThis.verifyHistory(records)
      if (proof.chain !== api.chain || proof.height !== 15 || proof.signatures !== 180) throw Error()
      transfers = await historicalTransfers(records, snapshot.sha256)
      verified = true
      showHistory()
    } catch {
      message('checked', 'History check failed.', 'Échec de la vérification.')
    } finally {
      get('history').disabled = false
      get('history').value = ''
    }
  }

  window.addEventListener('pagehide', () => {
    reset(false)
    clearComparison()
    get('history').value = get('envelope').value = get('receipt').textContent = ''
  })
  language()
  reset(false)
  get('blocked').hidden = true
  get('ready').hidden = get('lang').hidden = false
})()
