// The staging script prepends the immutable archive table. No wallet or peer.
'use strict'
importScripts('proof.js')

function check (valid) {
  if (!valid) throw Error('checkpoint rejected')
}

async function sha256 (data) {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', data))
  return Array.from(digest, x => x.toString(16).padStart(2, '0')).join('')
}

async function history (file) {
  if (file) {
    check(file.size === pin.bytes)
    return new Uint8Array(await file.arrayBuffer())
  }
  const response = await fetch(pin.zip, { credentials: 'omit', mode: 'same-origin', redirect: 'error' })
  check(response.status === 200)
  const reader = response.body.getReader()
  const bytes = new Uint8Array(pin.bytes)
  let offset = 0
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    bytes.set(value, offset)
    offset += value.length
  }
  check(offset === bytes.length)
  return bytes
}

self.onmessage = async ({ data }) => {
  try {
    const archive = await history(data)
    check(await sha256(archive) === pin.sha256)
    const records = new Map()
    for (const [name, offset, length, digest] of pin.files) {
      const bytes = archive.subarray(offset, offset + length)
      check(bytes.length === length && await sha256(bytes) === digest)
      records.set(name, bytes)
    }
    check(records.size === 31)
    postMessage('sealed')
    const result = await self.verifyHistory(records)
    check(result.height === 15 && result.validatorVotes === 45 && result.witnessVotes === 30 &&
      result.ownerSignatures === 14 && result.holderSignatures === 1 && result.signatures === 180)
    // Only the five pinned transfer envelopes contain exclusively safe numbers.
    // Ensure the parsed bytes round-trip exactly before hashing any envelope.
    const transfers = []
    const decoder = new TextDecoder('utf-8', { fatal: true })
    for (const height of [2, 3, 13, 14, 15]) {
      const text = decoder.decode(records.get('block-' + height))
      const block = JSON.parse(text)
      check(JSON.stringify(block) === text && block.body.transactions.length === 1)
      const [item] = block.body.transactions
      const { kind, actor, payload: { to, amount, fee } } = item.body
      check(kind === 'transfer' && Number.isSafeInteger(amount) && Number.isSafeInteger(fee))
      const id = await sha256(new TextEncoder().encode(JSON.stringify(item)))
      check(!transfers.some(row => row.id === id))
      transfers.push({ height, id, actor, to, amount, fee })
    }
    postMessage({ status: 'verified', transfers })
  } catch {
    postMessage('rejected')
  }
}
