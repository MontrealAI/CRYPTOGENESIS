// Each source is either an operator-supplied regular local file or an explicit HTTPS URL.
// The segment table and all authority come from the authenticated distribution.
const fs = require('node:fs')
const path = require('node:path')
const { randomUUID } = require('node:crypto')
const { parseArgs } = require('node:util')
function readRange(file, at, size, total) {
  const fd = fs.openSync(file, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0) |
    (fs.constants.O_NONBLOCK || 0))
  try {
    const stat = fs.fstatSync(fd)
    accept(stat.isFile() && stat.size === total)
    const data = Buffer.alloc(size)
    let off = 0
    while (off < size) {
      const n = fs.readSync(fd, data, off, size - off, at + off)
      accept(n > 0)
      off += n
    }
    return data
  } finally { fs.closeSync(fd) }
}
async function segment(source, at, size) {
  if (!/^https:\/\//i.test(source)) return readRange(source, at, size, pin.bytes)
  const url = new URL(source)
  accept(!url.username && !url.password && !url.hash && !url.search)
  const last = at + size - 1
  const r = await fetch(url, {redirect:'error', credentials:'omit', signal:AbortSignal.timeout(15000),
    headers:{'Accept-Encoding':'identity', Range:'bytes=' + at + '-' + last}})
  try {
    accept(r.status === 206 && r.headers.get('Content-Range') ===
      'bytes ' + at + '-' + last + '/' + pin.bytes && !r.headers.get('Content-Encoding'))
    const data = Buffer.alloc(size)
    let n = 0
    for await (const chunk of r.body) {
      accept(n + chunk.length <= size)
      data.set(chunk, n)
      n += chunk.length
    }
    accept(n === size)
    return data
  } finally { if (r.body && !r.body.locked) await r.body.cancel().catch(() => {}) }
}
function install(dir, file, data) {
  const temp = path.join(dir, '.partial-' + randomUUID())
  fs.writeFileSync(temp, data, {flag:'wx', mode:0o600, flush:true})
  try {
    fs.renameSync(temp, file)
    if (process.platform !== 'win32') {
      const fd = fs.openSync(dir, 'r')
      try { fs.fsyncSync(fd) } finally { fs.closeSync(fd) }
    }
  } finally { fs.rmSync(temp, {force:true}) }
}
async function replicate(dir, sources) {
  fs.mkdirSync(dir, {recursive:true, mode:0o700})
  const stat = fs.lstatSync(dir)
  accept(stat.isDirectory() && !stat.isSymbolicLink())
  if (process.getuid) accept(stat.uid === process.getuid() && !(stat.mode & 0o077))
  const dest = path.join(dir, 'TEST-Y-H15.zip')
  if (fs.existsSync(dest)) {
    const v = await inspect(readRange(dest, 0, pin.bytes, pin.bytes))
    return {...v, transport:{reopened:true, accepted_bytes:0}}
  }
  const bytes = Buffer.alloc(pin.bytes)
  let reused = 0, received = 0, refused = 0
  for (const [i, [start, size, hash]] of pin.parts.entries()) {
    const file = path.join(dir, hash + '.part')
    let data
    try {
      const cached = readRange(file, 0, size, size)
      accept(await sum(cached) === hash)
      data = cached
      reused++
    } catch {
      for (let k = 0; k < sources.length; k++) {
        try {
          const part = await segment(sources[(i+k) % sources.length], start, size)
          accept(await sum(part) === hash)
          data = part
          break
        } catch { refused++ }
      }
      accept(data)
      install(dir, file, data)
      received += size
    }
    bytes.set(data, start)
  }
  const v = await inspect(bytes)
  install(dir, dest, bytes)
  return {...v, transport:{reopened:false, accepted_bytes:received, reused_parts:reused, refused}}
}
async function run() {
  const { values:o, positionals } = parseArgs({ allowPositionals:true,
    options:{receipt:{type:'string'},replicate:{type:'string'},help:{type:'boolean'}} })
  if (o.help) {
    console.log('node observer.cjs [--receipt SHA256] [--replicate PRIVATE_DIRECTORY] [FILE_OR_HTTPS ...]')
    return
  }
  accept(o.receipt === undefined || /^[0-9a-f]{64}$/.test(o.receipt))
  const sources = positionals.length ? positionals : [path.join(__dirname,'TEST-Y-H15.zip')]
  accept(o.replicate !== undefined || sources.length === 1)
  const data = o.replicate !== undefined ? await replicate(o.replicate, sources)
    : await inspect(readRange(sources[0],0,pin.bytes,pin.bytes))
  if (o.receipt !== undefined) {
    data.receipts = data.receipts.filter(x => x.id === o.receipt)
    data.status = data.receipts.length === 1 ? 'TRANSFER_IN_PREFIX' : 'UNRESOLVED'
    if (!data.receipts.length) process.exitCode = 4
  }
  console.log(JSON.stringify(data))
}
run().catch(() => {
  console.log(JSON.stringify({status:'REJECTED',permissions:[],freshness:'UNKNOWN'}))
  process.exitCode = 2
})
