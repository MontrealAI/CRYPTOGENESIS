import {test} from 'node:test'
import assert from 'node:assert/strict'
import {openRecovery, sealRecovery, vaultBytes} from './vault.mjs'
import {createDecipheriv, pbkdf2Sync, randomBytes} from 'node:crypto'

const chain = 'a'.repeat(96) + ':' + 'b'.repeat(96)
const pass = 'Givre sur le fleuve · ' + randomBytes(16).toString('hex')

test('a separate Node decoder reads the exact versioned Web Crypto envelope', async () => {
  const code = crypto.getRandomValues(new Uint8Array(32))
  const packet = await sealRecovery(code, pass, chain)
  const bytes = Buffer.from(packet)
  assert.equal(bytes.length, 84)
  assert.equal(bytes.subarray(0, 8).toString(), 'LIGHT001')
  const key = pbkdf2Sync(pass, bytes.subarray(8, 24), 600000, 32, 'sha256')
  const decoder = createDecipheriv('aes-256-gcm', key, bytes.subarray(24, 36))
  decoder.setAAD(Buffer.from('SOVEREIGN/LIGHT/00001/TEST/recovery/v1/' + chain))
  decoder.setAuthTag(bytes.subarray(68))
  assert.ok(Buffer.concat([decoder.update(bytes.subarray(36, 68)), decoder.final()]).equals(code))
  const second = await sealRecovery(code, pass, chain)
  assert.ok(!Buffer.from(second.subarray(8, 24)).equals(bytes.subarray(8, 24)))
  assert.ok(!Buffer.from(second.subarray(24, 36)).equals(bytes.subarray(24, 36)))
  await assert.rejects(openRecovery(packet, pass, chain.replace('a', 'c')))
  await assert.rejects(openRecovery(packet, pass + '!', chain))
  for (const offset of [0, 8, 24, 36, 68, 83]) {
    const other = packet.slice()
    other[offset] ^= 1
    await assert.rejects(openRecovery(other, pass, chain))
  }
  for (const other of [packet.slice(1), new Uint8Array(85), null])
    await assert.rejects(openRecovery(other, pass, chain))
  for (const bad of ['short', ' '.repeat(18), pass + '\ud800', 'a'.repeat(257)])
    await assert.rejects(sealRecovery(code, bad, chain))
})

test('64 concurrent disposable codes round-trip with separate passwords', async () => {
  const blobs = new Set()
  await Promise.all(Array.from({length: 64}, async () => {
    const code = crypto.getRandomValues(new Uint8Array(32))
    const pw = randomBytes(24).toString('hex')
    const sealed = await sealRecovery(code, pw, chain)
    assert.equal(sealed.length, vaultBytes)
    assert.ok(!Buffer.from(sealed).includes(code))
    blobs.add(Buffer.from(sealed).toString('hex'))
    assert.deepEqual(await openRecovery(sealed, pw, chain), code)
  }))
  assert.equal(blobs.size, 64)
})
