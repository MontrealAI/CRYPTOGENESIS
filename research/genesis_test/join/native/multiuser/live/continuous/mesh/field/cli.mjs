import { run } from './field.mjs'
import { readFile } from 'node:fs/promises'
import { binding } from './routes.mjs'
import { gateway } from './gate.mjs'

const [role,...args]=process.argv.slice(2)
if (role==='gateway') {
  const [source,pin,upstream,port]=args
  const server=await gateway(binding(await readFile(source),pin),upstream,Number(port))
  for (const signal of ['SIGTERM','SIGINT']) process.once(signal,()=>server.close())
} else await run([role,...args])
