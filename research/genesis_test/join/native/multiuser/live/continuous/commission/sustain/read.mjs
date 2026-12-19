// Offline, previously pinned raw blocks only. No signing, network or admission role.
import {createHeliaLight} from 'helia/light'
import {FsBlockstore} from 'blockstore-fs'
import {FsDatastore} from 'datastore-fs'
import {CID} from 'multiformats/cid'
import {sha256} from 'multiformats/hashes/sha2'
import {createInterface} from 'node:readline'
import {join} from 'node:path'
import {stat} from 'node:fs/promises'
import {once} from 'node:events'
const dir=process.argv[2]
for (const name of ['data','index']) if (!(await stat(join(dir,name))).isDirectory()) throw Error('Missing pins')
const node=createHeliaLight({
 blockstore:new FsBlockstore(join(dir,'data')), datastore:new FsDatastore(join(dir,'index'))
})
await node.start()
try {
 for await (const key of createInterface({input:process.stdin})){
  if (!/^bafkrei[a-z2-7]{52}$/.test(key)) throw Error('Expected raw CID')
  const id=CID.parse(key)
  if (!await node.pins.isPinned(id)) throw Error('Unpinned')
  const body=Buffer.concat(await Array.fromAsync(node.blockstore.get(id,{offline:true})))
  if (body.length>1048576 || !CID.createV1(0x55,await sha256.digest(body)).equals(id)) throw Error('Proof mismatch')
  const size=Buffer.alloc(4)
  size.writeUInt32BE(body.length)
  if (!process.stdout.write(Buffer.concat([size,body]))) await once(process.stdout,'drain')
 }
} finally {await node.stop()}
