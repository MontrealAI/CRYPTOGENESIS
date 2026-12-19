// Private Linux TEST transport identity only. Never load a wallet or validator.
import { constants, openSync, closeSync, readFileSync, writeFileSync, fstatSync, fsyncSync, realpathSync } from 'node:fs'
import { join } from 'node:path'
import { generateKeyPair, privateKeyFromProtobuf, privateKeyToProtobuf } from '@libp2p/crypto/keys'
import { peerIdFromPrivateKey } from '@libp2p/peer-id'
import { transferWindow, startMeteredRelay } from './relay-window.mjs'

function secure (fd, directory) {
  const s = fstatSync(fd)
  if (!process.getuid() || s.uid !== process.getuid() || (s.mode & 0o077) ||
      !(directory ? s.isDirectory() : s.isFile() && s.nlink === 1 && s.size <= 256)) {
    throw Error('Private transport state required')
  }
}

function state (dir, flags, action) {
  if (realpathSync(dir) !== dir) throw Error('Use canonical state directory')
  const parent = openSync(dir, constants.O_DIRECTORY | constants.O_NOFOLLOW)
  try {
    secure(parent, true)
    const fd = openSync(join('/proc/self/fd', String(parent), 'transport.pb'),
      flags | constants.O_NOFOLLOW | constants.O_NONBLOCK, 0o600)
    try { secure(fd, false); return action(fd, parent) } finally { closeSync(fd) }
  } finally { closeSync(parent) }
}

export async function enroll (dir) {
  const key = await generateKeyPair('Ed25519')
  return state(dir, constants.O_WRONLY | constants.O_CREAT | constants.O_EXCL, (fd, parent) => {
    writeFileSync(fd, privateKeyToProtobuf(key))
    fsyncSync(fd)
    fsyncSync(parent)
    return peerIdFromPrivateKey(key).toString()
  })
}

export function resume (dir, expected) {
  return state(dir, constants.O_RDONLY, fd => {
    const key = privateKeyFromProtobuf(readFileSync(fd))
    if (key.type !== 'Ed25519' || peerIdFromPrivateKey(key).toString() !== expected) {
      throw Error('Unexpected transport identity')
    }
    return key
  })
}

// Host supplies independent archive pins, authorization, guarded callbacks and
// a digest of the full transfer policy. Never initialize a meter during start.
export async function startEntrance (dir, peer, relay, transfer, approval) {
  const identity = resume(dir, peer)
  if (!approval.native || transfer.start !== relay.start || transfer.end !== relay.end ||
      transfer.digest !== approval.transferDigest) throw Error('Wrong transfer approval')
  const meter = transferWindow(join(dir, 'transfers.db'), transfer)
  try {
    const handle = await startMeteredRelay(join(dir, 'relay.db'), relay, {
      ...approval, identity, allowed: () => meter.allowed() && approval.allowed() === true,
      native: { ...approval.native, charge: meter.charge }
    })
    return { ...handle, async stop () {
      try { meter.stop() } finally {
        try { await handle.stop() } finally { meter.close() }
      }
    } }
  } catch (err) { meter.close(); throw err }
}
