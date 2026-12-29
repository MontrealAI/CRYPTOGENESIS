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

function status (state) {
  get('result').dataset.state = state
  get('result').textContent = messages[state]
}

function verify (file) {
  let worker
  const finish = state => {
    if (worker) worker.terminate()
    status(state)
    get('start').disabled = get('local').disabled = false
    get('local').value = ''
  }
  get('start').disabled = get('local').disabled = true
  status('checking')
  try {
    worker = new Worker('check.js')
    worker.onmessage = ({ data }) => {
      if (data === 'sealed') status(data)
      else finish(data === 'verified' ? data : 'rejected')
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
get('query').addEventListener('input', event => {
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
