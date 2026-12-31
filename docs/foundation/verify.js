'use strict'
// Reuse the staged verifier, including its fixed file and signature checks.
// No identifier, receipt or key is sent to a server.
const get = id => document.getElementById(id)
const fr = document.documentElement.lang.startsWith('fr')
const say = (en, qc) => fr ? qc : en
const example = '352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0'
let worker
function result (state, text) {
  get('answer').dataset.state = state
  get('answer').textContent = text
}
function clear () {
  if (worker) worker.terminate()
  worker = null
  get('check').disabled = false
  result('idle', say('Ready to verify locally.', 'Prêt pour la vérification locale.'))
}
function run () {
  clear()
  const id = get('id').value.trim().toLowerCase()
  if (!/^[a-f0-9]{64}$/.test(id)) return result('invalid', say('Use all 64 characters of the original identifier.', 'Saisissez les 64 caractères de l’identifiant initial.'))
  const refuse = () => {
    clear()
    result('unknown', say('Verification incomplete. Keep your ID and do not resend.', 'Vérification incomplète. Gardez votre identifiant et ne renvoyez rien.'))
  }
  try {
    get('check').disabled = true
    result('pending', say('Checking the archive…', 'Vérification de l’archive…'))
    const w = new Worker('../test-y/check.js')
    worker = w
    w.onmessage = ({ data }) => {
      if (worker !== w) return
      if (data === 'sealed') return result('pending', say('31 records matched. Verifying signatures…', '31 fichiers concordent. Vérification des signatures…'))
      if (data?.status !== 'verified' || !Array.isArray(data.transfers)) return refuse()
      const matches = data.transfers.filter(row => row.id === id)
      clear()
      if (matches.length !== 1) return result('unknown', say('No unique matching transfer through block 15. Do not resend.', 'Aucun virement unique correspondant jusqu’au bloc 15. Ne renvoyez rien.'))
      const { height, actor, to, amount, fee } = matches[0]
      result('verified', say(
        `180 signatures verified. One transfer at block ${height}. ${actor} → ${to} · ${amount} atoms + ${fee} in fees. Do not resend.`,
        `180 signatures vérifiées. Un seul virement au bloc ${height}. ${actor} → ${to} · ${amount} atomes + ${fee} de frais. Ne renvoyez rien.`))
    }
    w.onerror = w.onmessageerror = () => { if (worker === w) refuse() }
    w.postMessage(null)
  } catch { refuse() }
}
get('example').onclick = () => { get('id').value = example; run() }
get('id').oninput = clear
get('id').onkeydown = e => { if (e.key === 'Enter') run() }
get('check').onclick = run
window.addEventListener('pagehide', clear)
clear()
