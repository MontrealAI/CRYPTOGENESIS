'use strict'
const byId = id => document.getElementById(id)
const fr = document.documentElement.lang === 'fr'
const say = (en, french) => fr ? french : en
const verify = byId('verify'), saved = byId('saved'), result = byId('result')
const initial = result.textContent, label = verify.textContent
let active, deadline, slow, generation = 0

function reset() {
  ++generation
  active?.terminate()
  active = null
  clearTimeout(slow)
  clearTimeout(deadline)
  verify.textContent = label
  byId('sharebox').hidden = byId('readback').hidden = true
  byId('copied').textContent = byId('answer').textContent = ''
  delete byId('answer').dataset.correct
  result.dataset.state = 'unchecked'
  result.textContent = initial
}
function finish(ok) {
  reset()
  if (!ok) {
    result.dataset.state = 'failed'
    result.textContent = say('Could not verify. Retry with the original ZIP or replay locally.',
      'Vérification impossible. Réessayez avec le ZIP original ou rejouez en local.')
    return
  }
  result.dataset.state = 'verified'
  result.textContent = say('Verified archive · 7 certificates · D → E · 3 receipts',
    'Archive vérifiée · 7 certificats · D → E · 3 reçus')
  byId('sharebox').hidden = byId('readback').hidden = false
}
function run(file) {
  reset()
  const attempt = generation
  result.dataset.state = 'checking'
  result.textContent = file ? say('Reading local ZIP…', 'Lecture du ZIP local…')
    : say('Fetching TEST archive…', 'Chargement de l’archive TEST…')
  verify.textContent = say('Cancel check', 'Annuler la vérification')
  slow = setTimeout(() => {
    result.textContent = say('Still checking. You can cancel and retry.',
      'Vérification en cours. Vous pouvez annuler et réessayer.')
  }, 5000)
  deadline = setTimeout(() => finish(false), 90000)
  let height = 0, archive = false
  try {
    active = new Worker('check-h7.js')
    active.onerror = active.onmessageerror = () => {
      if (generation === attempt) finish(false)
    }
    active.onmessage = ({data}) => {
      if (generation !== attempt) return
      if (data?.phase === 'archive' && !archive) {
        archive = true
        result.textContent = say('ZIP matched. Checking signatures…', 'ZIP conforme. Vérification des signatures…')
      } else if (archive && data?.phase === 'block' && data.height === height + 1) {
        result.textContent = say('Checking block ', 'Vérification du bloc ') + (++height) + ' / 7'
      } else {
        finish(archive && height === 7 && data?.phase === 'verified' &&
          data.tx === 'fc13629f2dbd86eabc61386ef9393e9c2ef85c71dab9333a78cbb8f7e6db76da' &&
          data.checkpoint === 'f17a1fdfae7d7f08fd122821e6a1933e7a1dbdaad270afa0d289493cd8d757d8')
      }
    }
    active.postMessage({file})
  } catch { finish(false) }
}
verify.onclick = () => active ? reset() : run(null)
saved.onchange = () => {
  const file = saved.files[0]
  saved.value = ''
  if (file) run(file)
}
byId('copy').onclick = async () => {
  const attempt = generation
  const link = byId('permanent')
  try {
    await navigator.clipboard.writeText(link.href)
    if (generation === attempt) byId('copied').textContent = say('Copied', 'Copié')
  } catch {
    if (generation !== attempt) return
    link.focus()
    byId('copied').textContent = say('Copy the archive link above.', 'Copiez le lien ci-dessus.')
  }
}
byId('answers').onclick = ({target}) => {
  const choice = target.dataset.choice
  if (!choice) return
  const response = byId('answer')
  response.dataset.correct = String(choice === 'scope')
  response.textContent = choice === 'scope'
    ? say('Exactly. D handed its seat to E. The original payment is still in the same certified history.',
      'Exact. E a remplacé D. Le paiement initial figure toujours dans le même historique certifié.')
    : choice === 'ledger'
      ? say('To recompute balances and fees, replay the ledger below.', 'Pour recalculer soldes et frais, rejouez le registre ci-dessous.')
      : say('These signatures cover a past TEST exercise. The public wallet is closed.',
        'Ces signatures couvrent un essai passé. Le portefeuille public est fermé.')
}
document.querySelector('a[href="#pins"]').onclick = () => { byId('pins').open = true }
window.addEventListener('pagehide', reset)
verify.disabled = saved.disabled = false
byId('fallback').hidden = true

// The diagnostic never reads file names, URLs, error messages or wallet state.
function previewReport(){
  const index=byId('where').selectedIndex
  const stages=['receipt','offline','wallet','install','discovery','sync','move']
  const code=index===0 && result.dataset.state==='failed'?'UNVERIFIED':
    index===2?'CLOSED':'HELP'
  byId('preview').textContent=JSON.stringify({build:'continuity-h7-v1.1',stage:stages[index]||'receipt',code})
  byId('report-state').textContent=''
}
byId('help').ontoggle=byId('where').onchange=previewReport
new MutationObserver(previewReport).observe(result,{attributes:true,attributeFilter:['data-state']})
byId('copy-report').onclick=async()=>{
  previewReport()
  try{
    await navigator.clipboard.writeText(byId('preview').textContent)
    byId('report-state').textContent=say('Copied','Copié')
  }catch{
    byId('report-state').textContent=say('Select the preview to copy it.','Sélectionnez l’aperçu pour le copier.')
  }
}
previewReport()
