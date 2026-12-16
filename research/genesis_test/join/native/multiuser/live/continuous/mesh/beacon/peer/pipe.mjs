import { once } from 'node:events'
import { ensure } from './swarm.mjs'

export async function* lines() {
  let carry = ''
  process.stdin.setEncoding('utf8')
  for await (const chunk of process.stdin) {
    carry += chunk
    let i
    while ((i = carry.indexOf('\n')) >= 0) {
      ensure(i <= 8192, 'Message size')
      yield carry.slice(0,i)
      carry = carry.slice(i+1)
    }
    ensure(carry.length <= 8192, 'Message size')
  }
  ensure(!carry.length, 'Incomplete request')
}

export async function commands(sub, extension) {
  try {
    for await (const line of lines()) {
      let reply, stop
      try {
        const req = JSON.parse(line)
        let value
        switch (req.op) {
          case 'next': value = {target:await sub.next(req.after, req.wait)}; break
          case 'get': value = await sub.get(req.cid); break
          case 'refresh': await sub.refresh(); break
          case 'stop': stop = true; break
          case 'stats': break
          default:
            ensure(extension, 'Unsupported command')
            value = await extension(req)
        }
        reply = {ok:true, ...(value ?? {stats:{...sub.stats, maxRssKiB:process.resourceUsage().maxRSS}})}
      } catch (e) {
        if (process.env.MESH_TRACE) console.error(e)
        reply = {ok:false,error:e.message}
      }
      if (!process.stdout.write(JSON.stringify(reply)+'\n')) await once(process.stdout,'drain')
      if (stop) break
    }
  } finally { await sub.close() }
}
