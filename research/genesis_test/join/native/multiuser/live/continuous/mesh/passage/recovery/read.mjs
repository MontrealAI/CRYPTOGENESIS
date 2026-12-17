// Private pipe from an offline IPFS backup copy. No network transport is implied.
import { lstat } from 'node:fs/promises'
import { join } from 'node:path'
import { createInterface } from 'node:readline'
import { once } from 'node:events'
import { Archive, anchor, need, valid } from '../retention/archive.mjs'
import { floorCheck } from '../retention/operator.mjs'

process.umask(0o077)
async function read([dir,budget,path,pin]) {
  const floor=await anchor(path,pin)
  need((await lstat(join(dir,'custody.sqlite'))).isFile(),'Existing archive required')
  const db=await Archive.open(dir,Number(budget))
  try {
    await floorCheck(db,floor)
    const requests=createInterface({input:process.stdin,terminal:false,crlfDelay:Infinity})
    // Only the verified local reader writes requests. It allows one outstanding request.
    for await(const line of requests) {
      need(line.length<256,'Unexpected request')
      const q=JSON.parse(line)
      need(q.op==='get' && valid(q.cid),'Expected CID')
      const data=await db.get(q.cid)
      const reply={ok:true,path:'offline-ipfs',data:data.toString('base64')}
      if (!process.stdout.write(JSON.stringify(reply)+'\n')) await once(process.stdout,'drain')
    }
  } finally { await db.close() }
}
try { await read(process.argv.slice(2)) }
catch {
  process.stdout.write('{"ok":false}\n')
  process.exitCode=1
  process.stdin.destroy()
}
