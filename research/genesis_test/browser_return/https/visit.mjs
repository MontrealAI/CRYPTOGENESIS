// Closed loopback harness. All test identities, TLS material and histories are ephemeral.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {createHash} from 'node:crypto'
import {readFileSync, readdirSync} from 'node:fs'
import {createServer} from 'node:https'
import {createInterface} from 'node:readline'
import {once} from 'node:events'
import {chromium} from 'playwright-core'
import binary from '@sparticuz/chromium'

const [here,stock] = process.argv.slice(2)
const read = path => readFileSync('../browser-site/'+path)
const sha = bytes => createHash('sha256').update(bytes).digest()
const sri = bytes => 'sha384-'+createHash('sha384').update(bytes).digest('base64')
const json = obj => JSON.stringify(obj, Object.keys(obj).sort())
const names = ['seals','receipts','checkpoints']
const assets = new Map()
for (const name of readdirSync('../browser-site',{recursive:true,withFileTypes:true})) {
  if (name.isFile()) {
    const key = (name.parentPath+'/'+name.name).slice('../browser-site/'.length)
    assets.set('/'+key,read(key))
  }
}
const objects = new Map()
const submitted = new Set()
function put(value) {
  const bytes = Buffer.from(value)
  let code='b',bits=0,n=0
  for (const b of [1,85,18,32,...sha(bytes)]) {
    n=(n<<8)|b
    bits+=8
    while (bits>=5) code+='abcdefghijklmnopqrstuvwxyz234567'[(n>>>(bits-=5))&31]
  }
  if (bits) code+='abcdefghijklmnopqrstuvwxyz234567'[(n<<(5-bits))&31]
  objects.set('/ipfs/'+code+'?format=raw',bytes)
  return code
}
let profile, feed, origin, roster=[], grants=0, posts=0, damaged=false, lastSeal
function publish({payload,pins,tip,ids}) {
  const p=put(payload.profile)
  const manifest={schema:'join-native-history-1',profile:p}
  const sealParts=[]
  let previous=null
  for(let i=0;i<payload.seals.length;i++) {
    const chunk={schema:'node-native-chunk-1',height:i+1,profile:p,previous}
    for(const k of names) {
      const bytes=Buffer.from(payload[k][i])
      chunk[k]=put(bytes)
      if(i===0) manifest[k]=[chunk[k]]
      if(k==='seals') {
        lastSeal='/ipfs/'+chunk[k]+'?format=raw'
        if(bytes.length>1048576) {
          const parts=[]
          for(let j=0;j<bytes.length;j+=1048576) parts.push(put(bytes.subarray(j,j+1048576)))
          sealParts.push([chunk[k],put(json({schema:'test-seal-parts-1',original:chunk[k],parts,size:bytes.length}))])
          lastSeal='/ipfs/'+parts.at(-1)+'?format=raw'
        }
      }
    }
    previous=put(json(chunk))
  }
  const cid=put(json(manifest))
  if(profile) assert.equal(profile.pins.cid,cid)
  else profile={mode:'certified-history',wallet:'disposable-return-1',room:sha(cid).toString('hex'),
    pins:{...pins,cid},origins:[origin,'https://localhost:'+new URL(origin).port]}
  feed={schema:'node-native-feed-2',entries:[{chain:pins.chain,height:payload.seals.length,tip,ids,cid:previous}]}
  if(sealParts.length) feed.sealParts=sealParts
}
function render() {
  // Bind only this local fixture. The ordinary staged build remains null and closed.
  const base=read('verify.js')
  const script=base.toString().replace('const PROFILE = null','const PROFILE = '+JSON.stringify(profile))
    .replace('PROFILE,recover,payment,null',`PROFILE,recover,payment,{
      chain:PROFILE.pins.chain,head:PROFILE.pins.head,roster:${JSON.stringify(roster)},
      grant:async proof=>{need((await fetch('/grant',{method:'POST',body:JSON.stringify(proof)})).ok)},
      submit:async wire=>{const r=await fetch('/pay',{method:'POST',body:wire});need(await r.text()==='accepted')}
    }`)
  assets.set('/verify.js',Buffer.from(script))
  for (const name of ['index.html','fr.html'])
    assets.set('/'+name,Buffer.from(read(name).toString().replace(sri(base),sri(script))))
}
let browser,child,lines,step='startup'
async function advance(command) {
  if(command) child.stdin.write(JSON.stringify(command)+'\n')
  const {value,done}=await lines.next()
  assert(!done)
  publish(JSON.parse(value))
}
const server=createServer({key:readFileSync('leaf.key'),cert:readFileSync('leaf.pem')},async(req,res)=>{
  const route=req.url
  res.setHeader('Cache-Control','no-store')
  try {
    if(req.headers.host!==new URL(origin).host) return res.writeHead(404).end()
    if(req.method==='GET') {
      let body=assets.get(route)??objects.get(route)
      if(route==='/feed/'+profile.room) body=Buffer.from(JSON.stringify(feed))
      if(!body) return res.writeHead(404).end()
      if(damaged && route===lastSeal) body=Buffer.from('damaged')
      res.setHeader('Content-Type',route.endsWith('.html')?'text/html; charset=utf-8':
        route.endsWith('.js')?'text/javascript':'application/octet-stream')
      if(route.endsWith('.mjs')) res.setHeader('Content-Type','text/javascript')
      return res.end(body)
    }
    assert(req.method==='POST' && req.headers.origin===origin && ['/grant','/pay'].includes(route))
    assert(Number(req.headers['content-length'])<=1048576)
    const chunks=[]
    for await(const chunk of req) chunks.push(chunk)
    const wire=Buffer.concat(chunks).toString()
    if(route==='/grant') {
      assert(++grants<=2)
      const {body,proof}=JSON.parse(wire)
      await advance({kind:'grant',body,proof})
      return res.writeHead(204).end()
    }
    ++posts
    const id=sha(wire).toString('hex')
    assert(!submitted.has(id))
    submitted.add(id)
    assert(posts<=2)
    await advance({kind:'payment',wire})
    assert.equal(feed.entries[0].ids[0],id)
    // An empty socket close can cause a browser transport retry. Start the
    // response and then interrupt the body before any ACK reaches the wallet.
    res.writeHead(200,{'Content-Length':8,'Connection':'close'})
    res.write('a',()=>res.destroy())
  } catch { res.writeHead(400).end() }
})
const labels=[
  ['Find approved NODEs','Create a wallet code','Open or recover','Request TEST once',
   'Review payment','Sign and send once','Verify receipts locally','Verified on this device at block '],
  ['Trouver les NŒUDS approuvés','Créer un code de portefeuille','Ouvrir ou récupérer','Demander des TEST une fois',
   'Examiner le paiement','Signer et envoyer une fois','Vérifier les reçus localement','Paiement vérifié sur cet appareil au bloc ']
]
async function visit(i,secret) {
  const page=await browser.newPage()
  page.setDefaultTimeout(120000)
  await page.goto(origin+(i?'/fr.html':'/index.html'))
  assert(await page.evaluate(()=>isSecureContext && !!navigator.locks))
  const root=page.locator('#walletCandidate')
  const button=n=>root.getByRole('button',{name:labels[i][n],exact:true})
  const fields=root.locator('input')
  async function click(n) {
    step=(i?'FR ':'EN ')+['discover','create','unlock','grant','review','send','verify'][n]
    console.log(step)
    assert(await button(n).isEnabled())
    await button(n).click()
    await page.waitForFunction(()=>!document.querySelector('#walletCandidate button').disabled)
  }
  await button(0).waitFor()
  await click(0)
  assert(await button(1).isEnabled())
  if(!secret) {
    await click(1)
    secret=await root.locator('code').textContent()
    assert(/^[0-9a-f]{64}$/.test(secret))
  }
  async function enter(){await fields.nth(0).fill(secret)}
  await enter()
  await click(2)
  assert.equal(await fields.nth(0).inputValue(),'')
  return {page,root,button,click,fields,secret,enter}
}
try {
  server.listen(0,'127.0.0.1')
  await once(server,'listening')
  origin='https://127.0.0.1:'+server.address().port
  child=spawn(stock+'/python/bin/python3.12',['-B',here+'/native_browser.py',stock+'/candidate/web'],{
    stdio:['pipe','pipe','ignore'],env:{
      CRYPTOGENESIS_BUNDLED_LIBCRYPTO:stock+'/candidate/lib/libcrypto.so.3',
      CRYPTOGENESIS_LIBSODIUM:stock+'/candidate/lib/libsodium.so.23',
      PATH:'/usr/bin:/bin',HOME:process.env.HOME,TMPDIR:process.env.TMPDIR,
      PYTHONPATH:stock+'/candidate/baseline:'+process.cwd()+'/../adapters',LD_LIBRARY_PATH:stock+'/candidate/lib'}})
  lines=createInterface({input:child.stdout})[Symbol.asyncIterator]()
  await advance()
  render()
  step='isolated Chromium TLS'
  browser=await chromium.launchPersistentContext(process.cwd()+'/profile',{
    executablePath:await binary.executablePath(),args:['--disable-gpu','--no-proxy-server']})
  console.log('Disposable HTTPS Chromium',browser.browser().version(),'Playwright 1.66.1')
  const users=[]
  for (const i of [0,1]) {
    const {page,secret,root}=await visit(i)
    // Enroll both disposable public policies out-of-band before the first sponsor operation.
    const identity=await page.evaluate(async({chain,secret})=>{
      const {inWorker}=await import('./wallet.mjs')
      return inWorker(Uint8Array.from(secret.match(/../g),s=>parseInt(s,16)),chain,{kind:'identify'})
    },{chain:profile.pins.chain,secret})
    assert((await root.textContent()).includes(identity.account))
    users.push({secret,identity})
    await page.close()
  }
  roster=users.map(u=>u.identity.account)
  await advance({kind:'enroll',public:users.map(u=>u.identity)})
  render()
  for(const i of [0,1]) {
    const v=await visit(i,users[i].secret)
    await v.enter()
    await v.click(3)
    assert.equal(grants,i+1)
    assert((await v.root.textContent()).includes(roster[i]+' · 100 TEST'))
    await v.page.close()
  }
  for(const i of [0,1]) {
    const amount=i?5:7
    const v=await visit(i,users[i].secret)
    await v.fields.nth(1).fill(roster[1-i])
    await v.fields.nth(2).fill(String(amount))
    await v.click(4)
    assert((await v.root.textContent()).includes(amount+' TEST + 9 TEST = '+(amount+9)+' TEST'))
    await v.enter()
    let lost=false
    v.page.on('requestfailed',r=>{if(r.url()===origin+'/pay') lost=true})
    await v.click(5)
    assert.equal(posts,i+1)
    assert(lost)
    const id=await v.fields.nth(4).inputValue()
    assert.equal(id,feed.entries[0].ids[0])
    assert(await v.button(5).isDisabled())
    if(i===1) {
      // A genuine receipt for somebody else's payment must never clear this hold.
      const key='sovereign-test-outgoing-v1:'+profile.pins.chain+':'+roster[i]+':0'
      const other=[...submitted][0]
      await v.page.evaluate(([k,val])=>localStorage.setItem(k,val),[key,other])
      const mismatch=await visit(i,users[i].secret)
      assert.equal(await mismatch.fields.nth(4).inputValue(),other)
      await mismatch.click(6)
      assert(!(await mismatch.root.textContent()).includes(labels[i][7]))
      assert(await mismatch.button(4).isDisabled())
      await mismatch.page.evaluate(([k,val])=>localStorage.setItem(k,val),[key,id])
      await mismatch.page.close()
      console.log('PASS unrelated certified receipt did not release the hold')
    }
    await v.page.close()
    for(const attempt of [0,1]) {
      const back=await visit(i,users[i].secret)
      assert.equal(await back.fields.nth(4).inputValue(),id)
      assert(await back.button(4).isDisabled())
      const expected=labels[i][7]+(4+i)+' · '+amount+' TEST · '+id
      if(!attempt) {
        damaged=true
        await back.click(6)
        assert(!(await back.root.textContent()).includes(expected))
        assert(await back.button(4).isDisabled())
        damaged=false
      }
      await back.click(6)
      assert((await back.root.textContent()).includes(expected))
      assert(await back.button(4).isEnabled())
      assert.equal(posts,i+1)
      await back.page.close()
    }
    console.log(i?'FR PASS':'EN PASS','100 TEST grant, browser signature, dropped response, damaged seal refused, receipt twice, one POST')
  }
  const exit=once(child,'exit')
  child.stdin.end()
  assert.equal((await exit)[0],0)
  assert(grants===2 && posts===2 && feed.entries[0].height===5)
  console.log('PASS disposable HTTPS only | 5 blocks | 3/4 + 2/3 | 89 and 93 | 10000 TEST')
} catch(error) {
  // Playwright diagnostics can include form contents. Never emit raw exceptions or traces.
  console.error('FAIL at',step,error.name)
  process.exitCode=1
} finally {
  if(browser) await browser.close()
  if(child) child.kill()
  server.closeAllConnections()
  server.close()
}
