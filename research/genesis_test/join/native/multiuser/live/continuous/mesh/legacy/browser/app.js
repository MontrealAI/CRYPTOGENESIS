'use strict'
const el = name => document.getElementById(name)
const fr = navigator.language.startsWith('fr')
document.documentElement.lang = fr ? 'fr' : 'en'
const say = (en, french) => fr ? french : en
const cold = location.hash === '#restore'
const random = n => crypto.getRandomValues(new Uint8Array(n))
const hex = bytes => Array.from(bytes, x => x.toString(16).padStart(2, '0')).join('')
const unhex = text => Uint8Array.from(text.match(/../g), x => parseInt(x, 16))
const enc = new TextEncoder()
const ensure = ok => { if (!ok) throw Error('Verification') }
const worker = role()
const action = el('action')
let pins, holder, record, next
const api = async (path, body) => {
  const response = await fetch(path, {
    cache: 'no-store', redirect: 'error', credentials: 'omit',
    ...(body ? {method: 'POST', body: JSON.stringify(body)} : {})
  })
  ensure(response.ok)
  return response.json()
}
function ready(fn, label) {
  next = fn
  action.textContent = label
  action.disabled = false
}
async function graph() {
  const head = await api('/head')
  ensure(Number.isInteger(head.height) && head.height >= 1 && head.height <= 4)
  const anchor = {...head, pins}
  const {parts} = await fetchParts('', anchor.root, anchor.height)
  return [parts, anchor]
}
async function verify() {
  const [parts, anchor] = await graph()
  const nonce = hex(random(32))
  const answer = await api('/witness', {nonce})
  const result = await worker('verify', parts, anchor, nonce, answer)
  el('status').textContent = say('Grant verified', 'Attribution vérifiée') +
    ' · ' + result.claim.reward + ' TEST · #' + result.claim.height + '\n' +
    say('Certified balance', 'Solde certifié') + ' · ' + result.balance + ' TEST · #' + result.height
  el('proof').textContent = result.claim.receipt + (result.payment ? ' · ' + result.payment.receipt : '')
  return result
}
async function cipher(pass, salt) {
  ensure(pass.length >= 16 && pass.length <= 1024)
  const material = await crypto.subtle.importKey('raw', enc.encode(pass), 'PBKDF2', false, ['deriveKey'])
  return crypto.subtle.deriveKey({name:'PBKDF2', hash:'SHA-256', iterations:600000, salt},
    material, {name:'AES-GCM', length:256}, false, ['encrypt','decrypt'])
}
const options = iv => ({name:'AES-GCM', iv, additionalData:enc.encode('LEGACY / TEST / 1 / ' + pins.chain + '/' + pins.cid)})
async function activate(seed) {
  try {
    ensure(seed.length === 32)
    await worker('unlock', seed, pins.chain)
    await worker('activate')
    el('inputs').hidden = true
  } finally { seed.fill(0) }
}
async function save(pass) {
  const seed = random(32), salt = random(16), iv = random(12)
  try {
    const box = await crypto.subtle.encrypt(options(iv), await cipher(pass, salt), seed)
    const file = {format:'legacy-test-1', salt:hex(salt), iv:hex(iv), box:hex(new Uint8Array(box))}
    const link = document.createElement('a')
    link.download = 'LEGACY-TEST.json'
    link.href = URL.createObjectURL(new Blob([JSON.stringify(file)], {type:'application/json'}))
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 30000)
    await activate(seed)
    el('status').textContent = say('Keep the file and passphrase separately.', 'Gardez le fichier et la phrase secrète séparément.')
    ready(claim, say('Claim 100 TEST', 'Réclamer 100 TEST'))
  } finally { seed.fill(0) }
}
async function claim() {
  const {body, proof, challenge} = await worker('prepare', ...await graph(), record)
  const recognition = hex(new Uint8Array(await crypto.subtle.sign('Ed25519', holder.privateKey, unhex(challenge))))
  holder = null
  await api('/claim', {body, proof, recognition})
  const result = await verify()
  action.hidden = true
  return result
}
async function restore(pass) {
  const file = el('file').files[0]
  el('file').value = ''
  let seed
  try {
    ensure(file && file.size <= 1024)
    const {format, salt, iv, box} = JSON.parse(await file.text())
    ensure(format === 'legacy-test-1' && /^[a-f0-9]{32}$/.test(salt) &&
           /^[a-f0-9]{24}$/.test(iv) && /^[a-f0-9]{96}$/.test(box))
    seed = new Uint8Array(await crypto.subtle.decrypt(options(unhex(iv)), await cipher(pass, unhex(salt)), unhex(box)))
  } catch {
    el('status').textContent = say('Check your backup and passphrase.', 'Vérifiez votre sauvegarde et votre phrase secrète.')
    action.disabled = false
    return
  }
  await activate(seed)
  const result = await verify()
  ready(pay, say('Send Bob 5 TEST · Fee 9 TEST', 'Envoyer 5 TEST à Bob · Frais de 9 TEST'))
  return result
}
async function pay() {
  await api('/transfer', await worker('pay'))
  const result = await verify()
  action.hidden = true
  return result
}
action.onclick = async () => {
  action.disabled = true
  const pass = el('phrase').value
  el('phrase').value = ''
  el('status').textContent = say('Checking…', 'Vérification…')
  try {
    window.observation = await next(pass)
  } catch (error) {
    el('status').textContent = say('Unconfirmed. Check the history before retrying.', 'Sans confirmation. Vérifiez l’historique avant de réessayer.')
    throw error
  }
}
async function start() {
  pins = await api('/pins')
  el('file').hidden = el('fileLabel').hidden = !cold
  el('title').textContent = cold ? say('Verify my ownership', 'Vérifier mes droits') : say('Your recognition', 'Votre reconnaissance')
  el('fileLabel').textContent = say('Encrypted backup', 'Sauvegarde chiffrée')
  el('phraseLabel').textContent = say('TEST passphrase · 16+ characters', 'Phrase secrète TEST · 16 caractères ou plus')
  el('note').textContent = say('Private exercise · Synthetic eligibility · TEST has no monetary value.', 'Essai privé · Admissibilité fictive · Les TEST sont sans valeur monétaire.')
  if (cold) {
    el('info').textContent = say('Recover from the native chain without the recognition portal.', 'Retrouvez votre attribution sur la chaîne native, sans le portail.')
    ready(restore, say('Restore and verify', 'Restaurer et vérifier'))
  } else {
    holder = await crypto.subtle.generateKey('Ed25519', false, ['sign','verify'])
    const pub = hex(new Uint8Array(await crypto.subtle.exportKey('raw', holder.publicKey)))
    record = await api('/eligibility', {holder:pub})
    ensure(record.holder === pub && record.chain === pins.chain)
    el('info').textContent = say('Eligible for 100 TEST. Save your wallet before claiming.', 'Vous pouvez réclamer 100 TEST. Sauvegardez votre portefeuille avant de continuer.')
    ready(save, say('Save encrypted backup', 'Enregistrer la sauvegarde chiffrée'))
  }
}
start()
