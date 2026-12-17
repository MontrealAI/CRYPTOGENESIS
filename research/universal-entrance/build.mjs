// Node 24. Use a trusted, immutable checkout and a fresh destination.
import {readFile,realpath,stat,mkdir,writeFile} from 'node:fs/promises'
import {resolve,join,sep} from 'node:path'
import {createHash} from 'node:crypto'
import {check,pack,recover} from './core.mjs'
const [mode,input,output,pin]=process.argv.slice(2)
const sha=b=>createHash('sha256').update(b).digest('hex')
const parent='f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470'
const files=new Map()
let remaining=128<<20
async function asset(name,path,digest) {
  check(await realpath(path)===path,'linked input')
  const s=await stat(path)
  check(s.isFile() && s.size<=remaining,'file or size')
  const b=await readFile(path)
  check(sha(b)===digest,'digest '+name)
  remaining-=b.length
  files.set(name,b)
}
if (mode==='reader') {
  await asset('index.html',resolve(input),'e25bb38d2cbb5624466135e270458604911c35242b3baab33c2039f4b0622589')
} else {
  check(['static','payments'].includes(mode),'mode')
  const dir=resolve(input,'site')
  const raw=await readFile(join(input,mode==='static'?'STATIC.json':'PAYMENTS.json'))
  check(sha(raw)===(mode==='static'?parent:pin),'inventory digest')
  const doc=JSON.parse(raw)
  check(mode==='static'?doc.schema==='node-static-test-1':
    doc.schema==='private-test-payment-links-1' && doc.parent===parent,'inventory type')
  for (const [name,digest] of Object.entries(doc.files)) {
    const path=resolve(dir,name)
    check(path.startsWith(dir+sep) && path===dir+sep+name.split('/').join(sep) &&
      !name.includes('\\') && name!=='trust.json','expected immutable asset')
    await asset(name,path,digest)
  }
  for (const p of ['index.html','wallet.html','discovery.js','phone.js','watch.js'])
    check(files.has(p),'missing '+p)
}
const {root,blocks}=pack(files)
await recover(root,[k=>blocks.get(k)],(128<<20)+262144)
await mkdir(output,{mode:0o700})
for (const [key,b] of blocks) await writeFile(join(output,key),b,{flag:'wx',mode:0o600})
console.log(JSON.stringify({mode,root,files:files.size,blocks:blocks.size}))
