'use strict'
// An untrusted payment hint. Neither QR rendering nor review needs a key or a network call.
const paymentRequests = (() => {
 const profile = /* QR_PROFILE */null
 const digest = s => typeof s === 'string' && /^[a-f0-9]{64}$/.test(s)
 const guest = s => typeof s === 'string' && /^guest-[a-f0-9]{20}$/.test(s)
 const amount = s => typeof s === 'string' && /^[1-9][0-9]{0,15}$/.test(s) && Number.isSafeInteger(+s)

 function link(root, pin, room, lang, to, value) {
  if (!root.startsWith('https://') || !digest(pin) || !digest(room) ||
      !['en','fr'].includes(lang) || !guest(to) || !amount(value)) return ''
  const url = new URL(root)
  if (url.username || url.password || url.search || url.hash || !root.endsWith('/') || url.href !== root) return ''
  const s = root + 'wallet.html?' + lang + '&net=' + pin + '#' + room + '/pay1/' + to + '/' + value
  return s.length <= 512 ? s : ''
 }

 function parse(raw, root, pin, room) {
  if (typeof raw !== 'string' || !raw || raw.length > 512) return null
  const [to, value] = raw.split('/').slice(-2)
  // Compare the entire unmodified string. Never follow, normalize or fetch pasted input.
  if (!['en','fr'].some(lang => link(root, pin, room, lang, to, value) === raw)) return null
  return {to, value}
 }

 function payable(item, wallet) {
  return !!item && wallet.known && item.to !== wallet.address && wallet.accounts.includes(item.to) &&
    Number.isSafeInteger(+item.value + wallet.fee) && +item.value + wallet.fee <= wallet.balance
 }

 // QR version 13-M, byte mode. The build supplies the masked blank grid,
 // data placement, block count and Reed-Solomon divisor from the project encoder.
 function matrix(text) {
  const {count, groups, divisor, pattern, slots} = profile
  const bytes = new TextEncoder().encode(text)
  if (bytes.length > count - 3) return null
  const data = [64 | (bytes.length >>> 12), (bytes.length >>> 4) & 255]
  let next = (bytes.length & 15) << 4
  for (const b of bytes) {
   data.push(next | (b >>> 4))
   next = (b & 15) << 4
  }
  data.push(next)
  for (let pad = 0; data.length < count; pad++) data.push(pad % 2 ? 17 : 236)
  function product(a, b) {
   let out = 0
   while (b) {
    if (b & 1) out ^= a
    b >>>= 1
    a = (a << 1) ^ (a & 128 ? 0x11d : 0)
   }
   return out
  }
  const blocks = [], parity = []
  for (let i = 0; i < groups; i++) {
   const size = Math.floor((count + i) / groups)
   const block = data.splice(0, size)
   let remainder = divisor.map(() => 0)
   for (const b of block) {
    const factor = b ^ remainder.shift()
    remainder.push(0)
    remainder = divisor.map((d,j) => remainder[j] ^ product(d, factor))
   }
   blocks.push(block)
   parity.push(remainder)
  }
  const pixels = pattern.slice()
  let bit = 0
  for (const rows of [blocks, parity]) for (let i = 0; i < rows.at(-1).length; i++) {
   for (const row of rows) if (i < row.length) {
    for (let j = 7; j >= 0; j--) pixels[slots[bit++]] ^= (row[i] >>> j) & 1
   }
  }
  return pixels
 }

 function paint(canvas, url) {
  const pixels = matrix(url)
  if (!pixels) return false
  const side = profile.side, scale = 4
  canvas.width = canvas.height = scale * (side + 8)
  const ctx = canvas.getContext('2d')
  if (!ctx) return false
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.fillStyle = '#000'
  pixels.forEach((black,i) => {
   if (black) ctx.fillRect((i % side + 4) * scale, (Math.floor(i / side) + 4) * scale, scale, scale)
  })
  return true
 }

 // The original wallet reads the room from the fragment. Retain only its standard
 // fragment before phone.js starts. Recheck the request against authenticated routes later.
 let incoming = ''
 if (typeof location !== 'undefined' && location.hash.includes('/pay1/')) {
  const room = location.hash.slice(1).split('/')[0]
  if (digest(room)) {
   incoming = location.href.length <= 512 ? location.href : '—'
   history.replaceState(null, '', '#' + room)
  }
 }

 function ready() {
  return !!view && view.known && !busy && !pending && writable() &&
   scope === routes.status().room && digest(scope)
 }
 function outgoing() {
  if (!ready()) return ''
  return link(siteRoot, networkPin, scope, fr ? 'fr' : 'en', view.address, $('ask').value)
 }
 function receive() {
  const url = outgoing(), canvas = $('payQR')
  $('copyRequest').disabled = !url
  canvas.hidden = !url || !paint(canvas, url)
  $('qrHint').textContent = !url ? tr('Enter a whole amount when ready.', 'Saisissez un montant entier lorsque le portefeuille est prêt.') :
    canvas.hidden ? tr('Use the link instead.', 'Utilisez le lien.') :
    tr('Scan with a phone camera. Check the site first.', 'Scannez avec la caméra du téléphone. Vérifiez d’abord le site.')
 }
 function review() {
  const raw = $('requestURL').value
  const item = parse(raw, siteRoot, networkPin, routes.status().room)
  const ok = ready() && payable(item, view)
  $('reviewRequest').disabled = !ok
  $('requestSummary').textContent = !raw ? '' :
   !item ? tr('Invalid link or different network.', 'Lien invalide ou réseau différent.') :
   !ready() ? tr('Wait for a ready wallet.', 'Attendez que le portefeuille soit prêt.') :
   !ok ? tr('Check recipient and available balance.', 'Vérifiez le destinataire et le solde disponible.') :
   item.to + ' · ' + item.value + ' TEST · ' + tr('Fee ', 'Frais ') + view.fee + ' TEST · Total ' +
    (+item.value + view.fee) + tr(' TEST. Confirm the address separately. Check activity for earlier payments.',
     ' TEST. Confirmez l’adresse séparément. Vérifiez les paiements antérieurs dans Activité.')
  return ok ? item : null
 }
 function state() {
  const label = $('networkState')
  if (globalThis.navigator?.onLine === false) {
   label.textContent = tr('Offline', 'Hors ligne')
  } else if (typeof readonly !== 'undefined' && readonly) {
   label.textContent = tr('Read-only · Receipt', 'Lecture seule · Reçu')
  } else if (typeof syncPhase !== 'undefined' && syncPhase) {
   label.textContent = tr('Synchronizing', 'Synchronisation')
  } else if (typeof msg !== 'undefined' && (msg === 'closed' || msg === 'fail')) {
   label.textContent = tr('Paused · Cannot confirm current state', 'En pause · État actuel non confirmé')
  } else if (writable()) {
   label.textContent = tr('Live', 'En direct') + ' · #' + view.height
  } else if (busy) {
   label.textContent = tr('Synchronizing', 'Synchronisation')
  } else {
   label.textContent = tr('Read-only', 'Lecture seule')
  }
  if (pending) label.textContent += tr(' · Pending', ' · En attente')
 }
 function draw() {
  state()
  $('askLabel').textContent = tr('Request TEST', 'Demander des TEST')
  $('copyRequest').textContent = tr('Copy payment link', 'Copier le lien de paiement')
  $('payQR').setAttribute('aria-label', tr('Payment request QR code', 'Code QR de demande de paiement'))
  $('requestLabel').textContent = tr('Payment link (optional)', 'Lien de paiement (facultatif)')
  $('reviewRequest').textContent = tr('Review in Send', 'Examiner avant l’envoi')
  $('clearRequest').textContent = tr('Discard link', 'Effacer le lien')
  if (!view) return
  if (!$('address').hidden) receive()
  if ($('requestURL').value || !$('form').hidden) $('requestPanel').hidden = false
  review()
 }
 function install() {
  $('requestURL').value = incoming
  incoming = ''
  $('ask').oninput = receive
  $('receive').addEventListener('click', () => {
   $('requestPanel').hidden = true
   receive()
  })
  $('pay').addEventListener('click', () => {
   $('requestPanel').hidden = false
   if ($('requestURL').value) $('form').hidden = true
   review()
  })
  $('copyRequest').onclick = () => {
   const url = outgoing()
   if (url) copy(url)
  }
  $('requestURL').oninput = () => {
   $('form').hidden = true
   $('to').value = $('amount').value = ''
   cost()
   review()
  }
  $('clearRequest').onclick = () => {
   $('requestURL').value = ''
   $('requestPanel').hidden = true
   $('form').hidden = true
  }
  $('reviewRequest').onclick = () => {
   const item = review()
   if (!item) return
   $('requestURL').value = ''
   $('requestPanel').hidden = true
   $('address').hidden = $('proof').hidden = true
   $('form').hidden = false
   $('to').value = item.to
   $('amount').value = item.value
   cost()
   $('to').focus()
  }
 }
 return {install, draw, state, parse, link, matrix, payable}
})()
