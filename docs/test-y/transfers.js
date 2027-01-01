// Called only after the H15 archive pin, chain, authorizations and votes pass.
// The receipt is a comparison file. It carries no signatures or spend authority.
async function historicalTransfers (records, archiveHash) {
  async function hash (bytes) {
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
    return Array.from(digest, b => b.toString(16).padStart(2, '0')).join('')
  }
  const rows = []
  const genesis = await hash(records.get('genesis.json'))
  const decoder = new TextDecoder('utf-8', { fatal: true })
  // Only these five transfers in the pinned history contain exclusively safe
  // numbers. Require an exact byte round trip before hashing the envelope.
  for (const height of [2, 3, 13, 14, 15]) {
    const text = decoder.decode(records.get('block-' + height))
    const block = JSON.parse(text)
    if (JSON.stringify(block) !== text || block.body.transactions.length !== 1) throw Error()
    const [item] = block.body.transactions
    const { kind, actor, payload: { to, amount, fee } } = item.body
    const id = await hash(new TextEncoder().encode(JSON.stringify(item)))
    if (kind !== 'transfer' || !Number.isSafeInteger(amount) || !Number.isSafeInteger(fee) ||
        rows.some(row => row.id === id)) throw Error()
    const witness = records.get('witness-' + height)
    const { claim } = JSON.parse(decoder.decode(witness))
    const payment = { height, id, actor, to, amount, fee }
    const receipt = JSON.stringify({
      schema: 'sovereign.test-y.transfer-check.v1', genesis_sha256: genesis,
      archive_sha256: archiveHash, through: 15, freshness: 'UNKNOWN',
      block: claim.tip, witness_sha256: await hash(witness), payment,
      permissions: [], retry: false
    }) + '\n'
    rows.push({ ...payment, receipt })
  }
  return rows
}
