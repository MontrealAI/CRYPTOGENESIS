// Community 00001. Only verified native history supplies balances.
import {inWorker, recoverReceipts} from './wallet.mjs'

export const copy = {
  en: {
    steps:['Discover', 'Watch', 'Get TEST', 'Pay', 'Verify', 'Introduce'],
    waiting:'Check certified history before creating or recovering a wallet.',
    found:'Verified through block ',
    grant:'Request 25 valueless TEST. The sponsor pays 14 TEST for registration.',
    review:'Review the recipient and amount. The fee is 9 TEST.',
    pending:'Keep this payment ID. Verify it before any further action. Do not send again.',
    verified:'Verified on this device at block ',
    closed:'No invitation required. Keep your recovery code and receipts private.'
  },
  fr: {
    steps:['Découvrir', 'Suivre', 'Obtenir des TEST', 'Payer', 'Vérifier', 'Faire découvrir'],
    waiting:'Vérifiez l’historique certifié avant de créer ou de récupérer un portefeuille.',
    found:'Historique vérifié jusqu’au bloc ',
    grant:'Demandez 25 TEST sans valeur monétaire. Le parrain paie les 14 TEST d’inscription.',
    review:'Vérifiez le destinataire et le montant. Les frais sont de 9 TEST.',
    pending:'Conservez cet identifiant et vérifiez le paiement avant de poursuivre. Ne le renvoyez pas.',
    verified:'Paiement vérifié sur cet appareil au bloc ',
    closed:'Aucune invitation requise. Gardez votre code de récupération et vos reçus confidentiels.'
  }
}

function check(ok) {
  if (!ok) throw Error('TEST operation unavailable')
}

// Local nonce reservation across tabs on the same app origin, including a reload after a lost response.
// A crash during signing leaves a hold. There is deliberately no retry or automatic unlock.
export async function signOnce(secret, chain, request, {
  store = localStorage, locks = navigator.locks, signer = inWorker
} = {}) {
  try {
    const snapshot = structuredClone(request)
    const {from, nonce, kind, state} = snapshot
    check(kind === 'pay' && /^wallet-[a-f0-9]{40}$/.test(from) && Number.isSafeInteger(nonce) &&
      state.chain === chain && state.owner.account === from && state.owner.nonce === nonce)
    const key = 'sovereign-test-outgoing-v1:' + chain + ':' + from + ':' + nonce
    return await locks.request(key, async () => {
      check(store.getItem(key) === null)
      store.setItem(key, 'hold')
      check(store.getItem(key) === 'hold')
      const result = await signer(secret, chain, snapshot)
      check(typeof result.id === 'string' && /^[a-f0-9]{64}$/.test(result.id))
      store.setItem(key, result.id)
      check(store.getItem(key) === result.id)
      return result
    })
  } finally {
    if (secret?.byteLength) secret.fill(0)
  }
}

// Bind to #292's recover and payment, which re-execute the native reader locally.
// The UI only sees a receipt after every requested ID passes on one certified history.
export async function verifyReturn(lang, origins, floor, ids, recover, payment, options) {
  check(['en', 'fr'].includes(lang))
  const {origin, proofs} = await recoverReceipts(origins, floor, ids, recover, payment, options)
  return {origin, proofs, messages: proofs.map(p => copy[lang].verified + p.height),
    introduce: copy[lang].closed}
}

// Project only the frozen four-seat, payment-only trial. Input is the result of
// #292 recover(), never the NODE feed. A new operation type needs separate review.
export function certifiedState(history, floor, account, recipient = null, now = Math.floor(Date.now()/1000)) {
  const {rows, payload} = history
  const {genesis, chain} = JSON.parse(payload.profile)
  check(chain === floor.chain && rows[floor.height-1]?.receipt.block_hash === floor.tip &&
    genesis.native_asset.symbol === 'TEST' && genesis.native_asset.decimals === 0 &&
    genesis.native_fees.transfer === 9 && genesis.native_fees.registration === 14 &&
    genesis.native_fees.collector === 'fees' && /^wallet-[a-f0-9]{40}$/.test(account))
  const head = JSON.parse(payload.checkpoints.at(-1)).statement
  check(rows.length > 0 && rows.length === payload.seals.length && rows.length === payload.checkpoints.length &&
    head.chain_id === chain && head.height === rows.length && head.block_id === rows.at(-1).receipt.block_hash &&
    Number.isSafeInteger(now) && head.issued_at <= now && now < head.valid_until)
  let policy = null, grants = 0
  const registered = new Set()
  check(floor.height >= 5)
  for (const [index, row] of rows.entries()) {
    check(row.validators.length === 4 && row.certificate.length >= 3)
    for (const {body} of JSON.parse(payload.seals[index]).native_block.body.transactions) {
      check(body.kind === 'transfer' || body.kind === 'sponsor_account')
      if (body.kind === 'sponsor_account') {
        const original = index === 2 || index === 3
        check((original || index >= 5) && body.actor === 'sponsor' &&
          body.nonce === grants && grants < 102 && original === (grants < 2) &&
          body.payload.amount === (original ? 100 : 25) && body.payload.fee === 14 &&
          !registered.has(body.payload.account))
        registered.add(body.payload.account)
        grants++
        if (body.payload.account === account) policy = body.payload.policy
      }
    }
  }
  const {accounts} = rows.at(-1)
  check(Object.values(accounts).reduce((sum,[n])=>sum+n,0)===10000)
  check(Boolean(policy) === Object.hasOwn(accounts,account))
  if (recipient !== null) check(Object.hasOwn(accounts,recipient))
  const [sponsorBalance,sponsorNonce] = accounts.sponsor
  check(grants >= 2 && grants === sponsorNonce && sponsorBalance >= 9571 - 39 * (grants - 2))
  return {
    chain, height:rows.length, sponsorBalance, sponsorNonce, recipient,
    owner:policy ? {account, policy, balance:accounts[account][0], nonce:accounts[account][1]} : null
  }
}
