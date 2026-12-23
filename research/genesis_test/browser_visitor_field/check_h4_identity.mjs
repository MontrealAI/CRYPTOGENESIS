import fs from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const html=fs.readFileSync(process.argv[2],'utf8')
const script=html.split('<script>')[1].split('</script>')[0]
assert(html.includes("sha256-"+createHash("sha256").update(script).digest("base64")))
new vm.Script(script)
const worker=atob(script.match(/atob\('([^']+)'/)[1])
let result
const ctx=vm.createContext({crypto, TextEncoder, Uint8Array,atob,btoa,close(){},postMessage(v){result=v}})
vm.runInContext(worker,ctx)
await ctx.onmessage({data:new Uint8Array(32)})
assert.equal(result,"NO MATCH")
const chain=worker.match(/derive\(e.data,"([^"]+)"/)[1]
const id=await ctx.derive(new Uint8Array(32),chain)
vm.runInContext(worker.slice(worker.lastIndexOf('onmessage=')).replace(/wallet-[a-f0-9]{40}/,id),ctx)
await ctx.onmessage({data:new Uint8Array(32)})
assert.equal(result,"MATCH")
await ctx.onmessage({data:new Uint8Array(32).fill(1)})
assert.equal(result,"NO MATCH")
console.log('Worker + CSP hash PASS')
