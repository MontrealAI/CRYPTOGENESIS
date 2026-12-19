// Private offline TEST reader. Never binds a socket or handles keys.
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { lstatSync, mkdtempSync, readFileSync, realpathSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const root = 'bafkreielvyr2gi6hqhlrfkrokhxkkfbkbih4v4fkybz7zzci4izlpgrzri'
const [action, state] = process.argv.slice(2)
const home = import.meta.dirname
function check (ok) {
  if (!ok) throw new Error('NODE inventory unavailable / Inventaire indisponible')
}
check(process.getuid() !== 0 && ['open', 'keep', 'recover'].includes(action))
process.umask(0o077)
const owner = lstatSync(state)
check(realpathSync(state) === state && owner.isDirectory() &&
  owner.uid === process.getuid() && !(owner.mode & 0o077))
const temporary = mkdtempSync(join(state, '.build-'))
const store = join(state, 'helia')
const source = join(home, 'blocks')
const recovered = join(temporary, 'readback')
const path = action === 'open' ? source : recovered

function engine (mode, directory) {
  const report = JSON.parse(execFileSync(process.execPath, [
    join(home, 'preserve-reader.mjs'), mode, store, directory
  ], { timeout: 120000, maxBuffer: 65536, encoding: 'utf8' }))
  check(report.root === root && report.verified === 21 && report.bytes === 11334052)
  return report
}
function block (key) {
  const filename = join(path, key)
  const info = lstatSync(filename)
  check(info.isFile() && info.size <= 1048576)
  const body = readFileSync(filename)
  const hash = createHash('sha256').update(body).digest()
  const alphabet = 'abcdefghijklmnopqrstuvwxyz234567'
  let name = 'b', buffer = 0, bits = 0
  for (const octet of Buffer.concat([Buffer.from([1, 85, 18, 32]), hash])) {
    buffer = (buffer << 8) | octet
    bits += 8
    while (bits >= 5) name += alphabet[(buffer >>> (bits -= 5)) & 31]
  }
  if (bits) name += alphabet[(buffer << (5 - bits)) & 31]
  check(name === key)
  return body
}
function page () {
  const manifest = JSON.parse(block(root))
  const asset = key => Buffer.concat(manifest.app[key].map(block))
  const template = asset('/').toString()
  const files = { '/app.bin': asset('/app.bin').toString('base64') }
  for (const key of manifest.proofs) files['/ipfs/' + key + '?format=raw'] = block(key).toString('base64')
  const start = template.indexOf('async function checked(')
  const end = template.indexOf('async function verifyDigest(')
  check(start > 0 && end > start && Object.keys(files).length === 10)
  const local = `const content=${JSON.stringify(files)}
async function checked(path,size,hash){
 const bytes=Uint8Array.from(atob(content[path]),c=>c.charCodeAt(0))
 if(bytes.length!==size)throw Error('Length')
 await verifyDigest(bytes,hash)
 return bytes
}
`
  const status = action === 'open'
    ? ['Package · 21 blocks checked', 'Archive · 21 blocs contrôlés']
    : ['Helia · 21 local pins checked', 'Helia · 21 blocs locaux contrôlés']
  const labels = [
    status, ['Historical · Block 2', 'Historique · Bloc 2'],
    ['Reader offline', 'Lecteur hors ligne'], ['Signer-free', 'Sans signature de transactions']
  ]
  const css = 'header{margin-bottom:28px}.facts{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 22px}.facts span{font-size:.83rem;line-height:1.4;background:#10243a;border-left:2px solid #6bd2bb;color:#c6eae8;padding:9px 12px}button:focus-visible{outline:3px solid #ffc77b;outline-offset:4px}@media(max-width:400px){.facts{grid-template-columns:1fr}}'
  return (template.slice(0, start) + local + template.slice(end))
    .replace("connect-src 'self'", "connect-src 'none'")
    .replace('</style>', css + '</style>')
    .replace('Ω · SOVEREIGN', 'SOVEREIGN Ω NODE ∞')
    .replace('<main>', '<section class="facts"><span></span><span></span><span></span><span></span></section><main>')
    .replace('function show(){', 'function show(){\n document.querySelectorAll(".facts span").forEach((e,i)=>e.textContent=' + JSON.stringify(labels) + '[i][fr?1:0])\n')
    .replace('NODE · PRIVATE TEST', 'OFFLINE · PRIVATE TEST')
    .replace('NODE · ESSAI PRIVÉ', 'HORS LIGNE · ESSAI PRIVÉ')
}
try {
  if (action !== 'open') {
    const info = lstatSync(store, { throwIfNoEntry: false })
    if (info) check(info.isDirectory() && info.uid === process.getuid() && !(info.mode & 0o077))
    if (action === 'keep') engine('keep', source)
    engine('recover', recovered)
  }
  const output = join(temporary, 'reader.html')
  writeFileSync(output, page(), { flag: 'wx', mode: 0o600 })
  renameSync(output, join(state, 'reader.html'))
  console.log(JSON.stringify({ action, verifiedBlocks: 21, sharing: false, settlement: 'unchecked' }))
} finally {
  rmSync(temporary, { recursive: true, force: true })
}
