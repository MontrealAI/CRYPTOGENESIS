;(() => {
  'use strict'
  const el = id => document.getElementById(id)
  const copy = {
    scope: ['TEST only · Unsigned preview', 'TEST seulement · Aperçu non signé'],
    title: ['Check a receipt on this device', 'Vérifiez un reçu sur cet appareil'],
    intro: [
      'Try a sample payment from an 11-block history. No connection or wallet needed. TEST has no monetary value.',
      'Essayez un paiement tiré d’un historique de 11 blocs. Aucune connexion ni aucun portefeuille requis. Les unités TEST n’ont aucune valeur monétaire.'
    ],
    verify: ['Verify history', 'Vérifier l’historique'],
    preserve: ['Help preserve the network', 'Aider à préserver le réseau'],
    unavailable: ['Sharing is unavailable in this preview', 'Le partage n’est pas offert dans cet aperçu'],
    privacy: [
      'A proof mirror stores public records and sends them to other devices. It uses disk space and data. Peers may see your IP address and retain copies. A mirror never votes.',
      'Un miroir de preuves conserve des données publiques et les transmet à d’autres appareils. Il utilise de l’espace disque et de la bande passante. Les autres participants pourraient voir votre adresse IP et garder des copies. Un miroir ne vote jamais.'
    ],
    consent: [
      'Nothing was enabled. You can still check the sample offline. Sharing will require your consent after you review the history, storage needs and traffic limits.',
      'Rien n’a été activé. Vous pouvez vérifier l’exemple hors ligne. Le partage exigera votre accord après la présentation de l’historique, de l’espace requis et des limites de transfert.'
    ],
    bundled: ['Sample receipt checked on this device. Sharing is off.', 'Reçu d’exemple vérifié sur cet appareil. Le partage est désactivé.'],
    imported: ['Sample receipt checked from your file. Sharing is off.', 'Reçu d’exemple vérifié à partir de votre fichier. Le partage est désactivé.'],
    network: ['Network', 'Réseau'],
    block: ['Historical block', 'Bloc historique'],
    checked: [
      'This device checked the receipt against the sample history. It did not verify validator signatures. This is a historical record only.',
      'Cet appareil a comparé le reçu à l’historique de l’exemple sans vérifier les signatures des validateurs. Il s’agit d’un relevé historique seulement.'
    ],
    how: ['How was this verified?', 'Comment le reçu a-t-il été vérifié?'],
    explain: [
      'The local checks cover the expected chain, content addresses, receipt links, recorded voters, TEST payments and fees. They cannot confirm live finality or a spendable balance.',
      'Les vérifications locales portent sur la chaîne prévue, les adresses de contenu, les liens vers les reçus, les votants inscrits, les paiements TEST et les frais. Elles ne confirment ni la finalité en direct ni un solde disponible.'
    ],
    chain: ['Chain identifier', 'Identifiant de la chaîne'],
    transaction: ['Transaction', 'Transaction'],
    receipt: ['Receipt address', 'Adresse du reçu'],
    root: ['History root', 'Racine de l’historique'],
    another: ['View another checked receipt', 'Voir un autre reçu vérifié'],
    verification: ['Verification', 'Vérification'],
    ready: ['Ready to check the sample', 'Prêt à vérifier l’exemple'],
    none: ['No checks yet', 'Aucune vérification effectuée'],
    progress: ['Verifying history…', 'Vérification de l’historique…'],
    through: ['Sample through block ', 'Exemple jusqu’au bloc '],
    local: ['Local check · ', 'Vérification locale · '],
    connection: ['Connectivity', 'Connexion'],
    offline: ['Offline · Read-only', 'Hors ligne · Lecture seule'],
    never: ['Live network never checked', 'Réseau en direct jamais vérifié'],
    sharing: ['Sharing', 'Partage'],
    off: ['Off · 0 deliveries', 'Désactivé · 0 envoi'],
    traffic: ['0 network bytes · No mirror store', '0 octet transféré · Aucun stockage miroir'],
    advanced: ['Advanced', 'Options avancées'],
    accept: [
      'Only the exact public 11-block history.json for this example is supported. Choose it to check it locally. Never select a wallet backup or private file.',
      'Seul le fichier public history.json de cet exemple de 11 blocs est pris en charge. Sélectionnez-le pour le vérifier sur cet appareil. Ne choisissez jamais de sauvegarde de portefeuille ni de fichier privé.'
    ],
    import: ['Check a local copy', 'Vérifier une copie locale'],
    error: [
      'Check failed. Use Verify history to retry with the bundled sample.',
      'Échec de la vérification. Sélectionnez « Vérifier l’historique » pour réessayer avec l’exemple inclus.'
    ],
    retained: ['The last successful result remains below.', 'Le dernier résultat vérifié reste affiché ci-dessous.'],
    language: ['Only your language choice is saved by the app.', 'L’application conserve uniquement votre choix de langue.'],
    temporary: ['Language choice applies to this session only.', 'Le choix de langue s’applique uniquement à cette session.'],
    quit: [
      'Close this tab to quit. Nothing runs in the background. Reopen the app to check the sample again.',
      'Fermez cet onglet pour quitter. Rien ne fonctionne en arrière-plan. Rouvrez l’application pour vérifier de nouveau l’exemple.'
    ]
  }
  const key = 'sovereign.node.sample.language'
  let lang = navigator.language.toLowerCase().startsWith('fr') ? 'fr' : 'en'
  let persistent = true
  try {
    const saved = localStorage.getItem(key)
    if (saved === 'fr' || saved === 'en') lang = saved
  } catch { persistent = false }
  let previous, selected, progress = '', busy = false, failed = false
  const tr = id => copy[id][lang === 'fr' ? 1 : 0]
  const write = (id, value) => { el(id).textContent = value }
  function displayReceipt() {
    const item = previous.data.receipts.find(r => r.height === selected)
    write('outcome', tr(previous.source))
    write('event', item.description[lang])
    write('block', item.height)
    write('tx', item.tx)
    write('cid', item.receipt)
    write('network', previous.data.network)
    write('root', previous.data.root)
  }
  function status() {
    write('progress', busy ? tr('progress') + progress : '')
    write('verified', previous ? tr('through') + previous.data.height : tr('ready'))
    write('when', previous ? tr('local') + previous.date.toLocaleString(document.documentElement.lang) : tr('none'))
    write('error', failed ? tr('error') + (previous ? ' ' + tr('retained') : '') : '')
  }
  function render() {
    document.documentElement.lang = lang === 'fr' ? 'fr-CA' : 'en'
    for (const id of ['en','fr']) el(id).setAttribute('aria-pressed', String(lang === id))
    document.querySelectorAll('[data-i]').forEach(node => { node.textContent = tr(node.dataset.i) })
    write('storage', tr(persistent ? 'language' : 'temporary'))
    status()
    if (!previous) return
    el('choose').replaceChildren(...previous.data.receipts.map(r =>
      new Option(tr('block') + ' ' + r.height, String(r.height), false, r.height === selected)))
    displayReceipt()
  }
  async function run(file) {
    if (busy) return
    busy = true
    failed = false
    progress = ''
    el('verify').setAttribute('aria-disabled','true')
    el('file').disabled = true
    status()
    await new Promise(resolve => setTimeout(resolve, 0))
    try {
      const data = await verifySample((current,total) => {
        progress = ' ' + current + ' / ' + total
        write('progress', tr('progress') + progress)
      }, file)
      previous = {data, date: new Date(), source: file ? 'imported' : 'bundled'}
      selected = 7
      el('result').hidden = false
    } catch {
      failed = true
    } finally {
      busy = false
      el('file').value = ''
      el('file').disabled = false
      el('verify').removeAttribute('aria-disabled')
      render()
      if (failed) el('error').scrollIntoView({block:'nearest'})
      else el('outcome').focus()
    }
  }
  for (const id of ['en','fr']) el(id).onclick = () => {
    lang = id
    try {
      localStorage.setItem(key, lang)
      persistent = true
    } catch { persistent = false }
    render()
  }
  el('choose').onchange = () => {
    selected = Number(el('choose').value)
    displayReceipt()
  }
  el('preserve').onclick = () => {
    el('limits').hidden = !el('limits').hidden
    el('preserve').setAttribute('aria-expanded', String(!el('limits').hidden))
  }
  el('verify').onclick = () => run()
  el('file').onchange = () => {
    const file = el('file').files[0]
    if (file) run(file)
  }
  render()
  for (const id of ['verify','preserve','file']) el(id).disabled = false
})()
