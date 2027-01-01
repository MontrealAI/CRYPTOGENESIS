// Used by both the sealed offline worker and the headless tool. No private inputs.
const accept = condition => { if (!condition) throw Error('checkpoint rejected') }
async function sum(bytes) {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)),
    x => x.toString(16).padStart(2, '0')).join('')
}
async function inspect(bytes, report = () => {}) {
  accept(bytes.byteLength === pin.bytes && await sum(bytes) === pin.sha256)
  const records = new Map()
  for (const [name, start, size, hash] of pin.files) {
    const piece = bytes.subarray(start, start + size)
    accept(piece.length === size && await sum(piece) === hash)
    records.set(name, piece)
    report(records.size)
  }
  const v = await globalThis.verifyHistory(records)
  accept(v.height === 15 && v.signatures === 180 && v.validatorVotes === 45 &&
    v.witnessVotes === 30 && v.chain === pin.chain && v.stateRoot === pin.root && v.tip === pin.tip)
  const receipts = []
  for (const height of [2, 3, 13, 14, 15]) {
    const text = new TextDecoder('utf-8', { fatal: true }).decode(records.get('block-' + height))
    const block = JSON.parse(text)
    // Only these five canonical envelopes round trip without numeric precision loss.
    accept(JSON.stringify(block) === text && block.body.transactions.length === 1)
    const item = block.body.transactions[0]
    const { actor, kind, payload: { amount, fee, to } } = item.body
    const id = await sum(new TextEncoder().encode(JSON.stringify(item)))
    accept(kind === 'transfer' && !receipts.some(x => x.id === id) &&
      Number.isSafeInteger(amount) && Number.isSafeInteger(fee))
    const witness = records.get('witness-' + height)
    const {claim} = JSON.parse(new TextDecoder().decode(witness))
    receipts.push({id, height, actor, to, amount, fee, tip: claim.tip,
      state_root: block.body.state_root, witness_sha256: await sum(witness)})
  }
  return {schema: 'sovereign.node.observer.1', status:'VERIFIED_PREFIX', network:'TEST-Y',
    freshness:'UNKNOWN', execution:'NOT_REPLAYED', permissions:[], genesis_sha256:pin.files[0][3],
    archive_sha256:pin.sha256, ...v, receipts}
}
