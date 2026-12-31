'use strict'

const get = id => document.getElementById(id)
const english = document.documentElement.lang === 'en'
const messages = english ? {
  checking: 'Checking archive and record fingerprints…',
  sealed: '31 records match. Verifying post-quantum signatures…',
  verified: 'Verified through block 15. Both signature families passed for 45 validator votes, 30 witness attestations and 15 authorizations. Use the observer for execution and balances.',
  rejected: 'Could not verify this copy. Check the connection and archive, or use the independent observer. No payment was submitted.'
} : {
  checking: 'Comparaison des empreintes de l’archive et des fichiers…',
  sealed: '31 fichiers conformes. Vérification des signatures postquantiques…',
  verified: 'Vérification réussie jusqu’au bloc 15. Les deux familles de signatures confirment 45 votes de validation, 30 attestations et 15 autorisations. Utilisez l’observateur pour vérifier l’exécution et les soldes.',
  rejected: 'Vérification impossible. Vérifiez votre connexion et l’archive ou utilisez l’observateur indépendant. Aucun paiement transmis.'
}

let payments = null
const query = get('query')
const recovery = get('recovery')
const save = get('saveReceipt')
function clearReceipt () {
  if (save.hasAttribute('href')) URL.revokeObjectURL(save.href)
  save.removeAttribute('href')
  save.removeAttribute('download')
  get('portable').hidden = true
}
window.addEventListener('pagehide', clearReceipt)
const lookupId = () => query.value.trim().toLowerCase()
function recover () {
  clearReceipt()
  const id = lookupId()
  recovery.dataset.state = 'pending'
  if (!/^[a-f0-9]{64}$/.test(id)) {
    recovery.dataset.state = ''
    recovery.textContent = english
      ? 'Use the full 64-character ID of the original payment, or try the block 13 example.'
      : 'Utilisez les 64 caractères de l’identifiant du paiement d’origine ou essayez le bloc 13.'
    return
  }
  if (!payments) {
    recovery.textContent = english
      ? 'Checking the original records and signatures. Nothing will be sent.'
      : 'Vérification des fichiers et signatures d’origine. Aucun paiement ne sera transmis.'
    verify(null)
    return
  }
  const payment = payments.find(row => row.id === id)
  if (!payment) {
    recovery.dataset.state = 'unresolved'
    recovery.textContent = english
      ? 'No verified payment with this ID through block 15. Do not resend.'
      : 'Aucun paiement vérifié pour cet identifiant jusqu’au bloc 15. Ne le renvoyez pas.'
    return
  }
  const { height, actor, to, amount, fee } = payment
  if (payment.receipt && typeof URL.createObjectURL === 'function') {
    save.href = URL.createObjectURL(new Blob([payment.receipt], { type: 'application/json' }))
    save.download = 'TEST-Y-H' + height + '-' + id + '.json'
    get('portable').hidden = false
  }
  recovery.dataset.state = 'verified'
  recovery.textContent = english
    ? `One signed payment at block ${height}. ${actor} → ${to} · ${amount} atoms + ${fee} fee. Do not resend.`
    : `Un seul paiement signé au bloc ${height}. ${actor} → ${to} · ${amount} atomes + ${fee} de frais. Ne le renvoyez pas.`
}

function status (state) {
  get('result').dataset.state = state
  get('result').textContent = messages[state]
}

function verify (file) {
  clearReceipt()
  let worker
  const requested = recovery.dataset.state === 'pending' ? lookupId() : null
  payments = null
  recovery.dataset.state = ''
  if (requested === null) recovery.textContent = ''
  const finish = (state, transfers) => {
    if (worker) worker.terminate()
    status(state)
    get('recover').disabled = get('example').disabled = false
    get('start').disabled = get('local').disabled = false
    payments = state === 'verified' ? transfers : null
    if (requested !== null && requested === lookupId()) {
      if (payments) recover()
      else recovery.textContent = messages.rejected
    }
    get('local').value = ''
  }
  get('recover').disabled = get('example').disabled = true
  get('start').disabled = get('local').disabled = true
  status('checking')
  try {
    worker = new Worker('check.js')
    worker.onmessage = ({ data }) => {
      if (data === 'sealed') status(data)
      else if (data?.status === 'verified' && Array.isArray(data.transfers) && data.transfers.length === 5) {
        finish('verified', data.transfers)
      } else finish('rejected')
    }
    worker.onerror = worker.onmessageerror = () => finish('rejected')
    worker.postMessage(file)
  } catch {
    finish('rejected')
  }
}

get('start').addEventListener('click', () => verify(null))
get('local').addEventListener('change', event => {
  if (event.target.files.length === 1) verify(event.target.files[0])
})

const rows = [...document.querySelectorAll('#blocks details')]
get('recover').addEventListener('click', recover)
get('example').addEventListener('click', () => {
  query.value = '352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0'
  query.dispatchEvent(new Event('input'))
  recover()
})
query.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.isComposing && !get('recover').disabled) recover()
})
query.addEventListener('input', event => {
  clearReceipt()
  recovery.textContent = ''
  recovery.dataset.state = ''
  const value = event.target.value.trim().toLowerCase()
  let found = 0
  for (const row of rows) {
    const show = !value || value === row.dataset.height || value === row.dataset.height.padStart(2, '0') || value === row.dataset.id
    row.hidden = !show
    if (show && value) row.open = true
    if (show) found++
  }
  get('absent').hidden = found > 0
})
get('tools').hidden = false
get('lookup').hidden = false
