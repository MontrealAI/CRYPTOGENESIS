// Experimental disposable TEST only. One worker per operation. No network submission.
const enc = new TextEncoder()
const requireThat = value => { if (!value) throw Error('TEST wallet refused') }
const hex = bytes => [...new Uint8Array(bytes)].map(x => x.toString(16).padStart(2, '0')).join('')
const digest = async bytes => hex(await crypto.subtle.digest('SHA-256', bytes))
const wire = obj => {
  if (typeof obj === 'object' && obj !== null) {
    requireThat(Object.getPrototypeOf(obj) === Object.prototype)
    return '{' + Object.keys(obj).sort().map(k => wire(k) + ':' + wire(obj[k])).join(',') + '}'
  }
  requireThat(Number.isSafeInteger(obj) || (typeof obj === 'string' && /^[ -~]+$/.test(obj)))
  return JSON.stringify(obj)
}
const chainPattern = /^[a-f0-9]{96}:[a-f0-9]{96}$/
const policyForm = /^wallet-[a-f0-9]{40}$/
const integer = n => Number.isSafeInteger(n) && n >= 0
const suites = [
  ['ml-dsa-65', 32, '308207b2300b0609608648016503040312038207a100'],
  ['slh-dsa-sha2-128f', 48, '3030300b0609608648016503040315032100']
]
export function createRecovery() {
  return crypto.getRandomValues(new Uint8Array(32))
}

// Reuse the #276 derivation and the #295 PQ bundle. Never feed operator keys here.
async function derive(secret, chain) {
  requireThat(secret instanceof Uint8Array && secret.length === 32)
  const seed = await crypto.subtle.importKey('raw', secret, 'HKDF', false, ['deriveBits'])
  secret.fill(0)
  const keys = {}, handles = new Map()
  globalThis.walletSeeds = new Map()
  try {
    for (const [suite, length, der] of suites) {
      const bytes = await crypto.subtle.deriveBits({
        name: 'HKDF', hash: 'SHA-256', salt: enc.encode(chain),
        info: enc.encode('JOIN-1 / valueless TEST / wallet 1 / ' + suite)
      }, seed, 8 * length)
      walletSeeds.set(suite, new Uint8Array(bytes))
      const handle = pq.create(suite)
      handles.set(suite, handle)
      const prefix = der.match(/../g).map(pair => String.fromCharCode(parseInt(pair, 16))).join('')
      keys[suite] = btoa(prefix + atob(pq.pub(handle)))
    }
  } finally {
    for (const seed of walletSeeds.values()) seed.fill(0)
    delete globalThis.walletSeeds
  }
  const policy = {keys, threshold: 2, version: 1}
  const account = 'wallet-' + (await digest(enc.encode(wire(policy)))).slice(0, 40)
  function sign(domain, body) {
    const encoded = btoa('CRYPTOGENESIS/' + domain + '/v1\0' + wire(body))
    const signatures = {}
    for (const [name, handle] of handles)
      signatures[name] = pq.sign(name, handle, encoded, 'CRYPTOGENESIS-v1')
    return signatures
  }
  return {account, policy, sign}
}

// Private boundary for the worker and the offline native interoperability test.
// The caller supplies a locally verified, current, anchored state. Never trust RPC JSON here.
export async function operate(secret, chain, request) {
  try {
    requireThat(typeof chain === 'string' && chainPattern.test(chain))
    const {account, policy, sign} = await derive(secret, chain)
    if (request.kind === 'identify') return {account, policy}
    const {state} = request
    requireThat(state.chain === chain && integer(state.height) && state.height >= 1)
    const base = {protocol: 1, chain_id: chain, policy_version: 1}
    if (request.kind === 'visitor_grant') {
      // This creates possession proof only; the sponsor controls its own TEST funding.
      const {ttlBlocks} = request
      requireThat(request.account === account && state.owner === null &&
        integer(state.sponsorNonce) && integer(state.sponsorBalance) && state.sponsorBalance >= 114 &&
        integer(ttlBlocks) && ttlBlocks > 0 && integer(state.height + ttlBlocks))
      const body = {...base, kind: 'sponsor_account', actor: 'sponsor', nonce: state.sponsorNonce,
        valid_until: state.height + ttlBlocks, payload: {account, policy, amount: 100, fee: 14}}
      return {body, proof: sign('possession', body)}
    }
    if (request.kind === 'grant') {
      const {slot} = request
      requireThat(state.height < 100 && (slot === 0 || slot === 1) &&
        request.account === account && state.sponsorNonce === slot &&
        state.sponsorBalance === 9799 - slot * 114 && state.owner === null)
      const body = {...base, kind: 'sponsor_account', actor: 'sponsor', nonce: slot,
        valid_until: 100, payload: {account, policy, amount: 100, fee: 14}}
      return {body, proof: sign('possession', body)}
    }
    requireThat(request.kind === 'pay' && state.owner.account === account &&
      wire(state.owner.policy) === wire(policy) && integer(state.owner.nonce))
    const {amount, to, fee, nonce, from} = request
    const allowedPayee=typeof to==='string' && (policyForm.test(to) ||
      (to===request.reviewedNativeRecipient && /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.test(to)))
    requireThat(from === account && fee === 9 && nonce === state.owner.nonce &&
      allowedPayee && to !== account && state.recipient === to &&
      integer(amount) && amount > 0 && integer(state.owner.balance) &&
      state.owner.balance >= amount + fee && integer(state.height + 100))
    const body = {...base, kind: 'transfer', actor: account, nonce,
      valid_until: state.height + 100, payload: {amount, fee, to}}
    const item = {approvals: {}, proof: {}, body, signatures: sign('transaction', body)}
    const signed = wire(item)
    return {wire: signed, id: await digest(enc.encode(signed))}
  } finally {
    if (secret instanceof Uint8Array) secret.fill(0)
  }
}

export function inWorker(secret, chain, request) {
  return new Promise((resolve, reject) => {
    const w = new Worker(new URL('./local.mjs', import.meta.url), {type: 'module'})
    const timeout = setTimeout(fail, 30000)
    function finish() { clearTimeout(timeout); w.terminate() }
    function fail() { finish(); reject(Error('TEST wallet refused')) }
    w.onerror = w.onmessageerror = fail
    w.onmessage = ({data}) => { if (!data.ok) return fail(); finish(); resolve(data.result) }
    try { w.postMessage({secret, chain, request}, [secret.buffer]) } catch { fail() }
  })
}

// Read-only reconciliation across already approved gateways. Queries never send a transaction.
// replay() and receipt() must be the native verifier callbacks, not gateway verdicts.
export async function recoverReceipts(origins, floor, ids, replay, receipt, {privateSingle = false} = {}) {
  requireThat(Array.isArray(origins) &&
    (privateSingle ? origins.length === 1 : origins.length >= 2 && origins.length <= 4) &&
    origins.every(s => new URL(s).protocol === 'https:' && new URL(s).origin === s) &&
    new Set(origins).size === origins.length)
  requireThat(chainPattern.test(floor.chain) && integer(floor.height) && floor.height >= 1 &&
    typeof floor.tip === 'string' && floor.tip.length > 0 && Array.isArray(ids) && ids.length > 0 &&
    new Set(ids).size === ids.length && ids.every(id => typeof id === 'string' && /^[0-9a-f]{64}$/.test(id)))
  for (const origin of origins) {
    try {
      const history = await replay(origin)
      requireThat(history.origin === origin && JSON.parse(history.payload.profile).chain === floor.chain &&
        history.rows[floor.height - 1]?.receipt.block_hash === floor.tip)
      const proofs = []
      for (const id of ids) {
        const proof = await receipt(history, id)
        const row = history.rows[proof.height - 1]
        requireThat(proof.id === id && row.receipt.block_hash === proof.tip &&
          row.ids.includes(id) && row.certificate.length === proof.signed && proof.signed >= 3 &&
          row.settlements[row.ids.indexOf(id)] === proof.settlement)
        proofs.push(proof)
      }
      return {origin, proofs}
    } catch { /* No negative inference from an unavailable route. */ }
  }
  throw Error('Unknown. Keep the IDs and reconcile read-only.')
}
