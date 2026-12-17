// Private console. Supply policy independently from the distribution.
import { createInterface } from 'node:readline/promises'
import { createPublicKey } from 'node:crypto'
import { lstat, mkdir } from 'node:fs/promises'
import { file, need } from '../archive.mjs'
import { openStore } from './preserve.mjs'
import { serve, remote, source } from './delivery.mjs'

const [folder,policyFile,releaseFile,location]=process.argv.slice(2)
const policy=JSON.parse(await file(policyFile,8192))
const anchor={keys:policy.keys.map(pem=>createPublicKey(pem)),start:policy.start}
const ui=createInterface({input:process.stdin,output:process.stdout})
const yes=async q=>(await ui.question(q+' [y/o/N] ')).match(/^[oy]$/i)!==null
if (!await yes('Help preserve the network? / Aider à préserver le réseau ?')) {
  ui.close()
} else {
  process.umask(0o077)
  await mkdir(folder,{recursive:true,mode:0o700})
  const stat=await lstat(folder)
  need(stat.isDirectory()&&stat.uid===process.getuid()&&!(stat.mode&0o077),'Private store required')
  const store=await openStore(folder,anchor,policy.payloadBytes)
  let server
  try {
    const old=store.latest()
    const envelope=releaseFile==='-' ? JSON.parse(old.envelope) : JSON.parse(await file(releaseFile,70000))
    let reader
    const snapshot=await store.preserve(envelope,async key=>{
      if (!reader) reader=location?.startsWith('https://') ? remote(location) :
        source(await file(location,70<<20))
      return reader(key)
    },true)
    const share=await yes('Serve verified chunks on this device? / Partager les fragments sur cet appareil ?')
    server=await serve(store,snapshot,{share,budget:policy.serveBytes})
    console.log('Local TEST ·',server.url)
    await ui.question('Enter to stop / Entrée pour arrêter ')
  } finally {
    await server?.close()
    await store.close()
    ui.close()
  }
}
