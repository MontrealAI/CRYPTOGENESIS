// Only the source creates disposable TEST objects. Their random payload is not a key.
import { randomBytes } from 'node:crypto'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'

export async function generate (directory) {
  mkdirSync(directory, {mode:0o700})
  const store = async data => {
    const id = CID.createV1(0x55,await sha256.digest(data)).toString()
    writeFileSync(join(directory,id),data,{flag:'wx',mode:0o600})
    return id
  }
  const proofs = []
  for (let i=0;i<9;i++) proofs.push(await store(randomBytes(65536)))
  return store(Buffer.from(JSON.stringify({v:'private-four-test-1',proofs})))
}
