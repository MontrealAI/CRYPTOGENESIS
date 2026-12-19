import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { resolve, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { pack, car } from './unixfs.mjs'
import { need } from '../archive.mjs'

const repo = fileURLToPath(new URL('../../../../../../../../../../../',import.meta.url))
const [source,out] = process.argv.slice(2).map(p=>resolve(p))
const files = new Map()
const hash = b=>createHash('sha256').update(b).digest('hex')
const manifest = await readFile(join(source,'STATIC.json'))
need(hash(manifest)==='f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470','Wallet inventory')
for (const [path,sha] of Object.entries(JSON.parse(manifest).files)) {
  const data = await readFile(join(source,'site',path))
  need(hash(data)===sha,path)
  files.set('test/'+path,data)
}
const pages = 'docs-fr.html docs-search.js docs.css docs.html fr.html index.html interface-en.webp interface-fr.webp ledger.jsonl snapshot.json sovereign-civilization.webp style.css validators-fr.html validators.html verify-release.html worldwide-fr.html worldwide-operator-field-guide.pdf worldwide-operator-kit.zip worldwide.css worldwide.html'
for (const name of pages.split(' ')) files.set('guide/'+name,await readFile(join(repo,'explorer',name)))
files.set('reader.html',execFileSync('python3',['-I','-B','-c',
  "import sys;sys.path.insert(0,sys.argv[1]);import build;sys.stdout.buffer.write(build.assemble())",
  join(repo,'research/node-app')],{maxBuffer:64<<20}))
files.set('index.html',await readFile(new URL('./index.html',import.meta.url)))
const app = await pack(files)
const bytes = car(app)
const body = {schema:'sovereign-test-app-1',compat:'node-access-1',version:1,previous:null,
  root:app.root,entries:app.entries}
await mkdir(out,{mode:0o700})
await writeFile(join(out,'app.car'),bytes)
await writeFile(join(out,'manifest.json'),JSON.stringify(body))
console.log(app.root,files.size,app.blocks.size,bytes.length,hash(bytes))
