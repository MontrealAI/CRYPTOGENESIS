'use strict'
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {join} = require('node:path')
const vm = require('node:vm')
const jsQR = require('../../../../../../../../../cryptogenesis/wallet_web/scan-qr.js')
const source = readFileSync(join(process.argv[2], 'site/requests.js'), 'utf8')
const root = 'https://test.invalid/sub/', pin = '1'.repeat(64), room = '2'.repeat(64)
const to = 'guest-' + 'a'.repeat(20), from = 'guest-' + 'b'.repeat(20)
const api = vm.runInNewContext(source + '\npaymentRequests', {URL, TextEncoder})
const url = api.link(root,pin,room,'en',to,'7')
assert.equal(url, root+'wallet.html?en&net='+pin+'#'+room+'/pay1/'+to+'/7')
const parse = s => api.parse(s,root,pin,room)
assert.equal(parse(url).value,'7')
assert.equal(parse(api.link(root,pin,room,'fr',to,'91')).to,to)
for (const s of [
 url.replace('test.invalid','alternate.invalid'), url.replace('https:', 'http:'),
 url.replace('/sub/', '/'), url.replace('/sub/', '/x/../sub/'), url.replace(pin,room),
 url.replace(room,pin), url.replace('?en','?en&net='+room), url.replace(to,from.toUpperCase()),
 url.replace('guest-', '%67uest-'), url+'?x', url+'#', url+'\n', '', url.repeat(3),
 ...['00','07','0','-9','3.5','1e2','9007199254740992','7/redirect',''].map(s=>url.slice(0,-1)+s)
]) assert.equal(parse(s),null,s)
const wallet = {address:from, accounts:[to,from], fee:9, balance:100, known:true}
assert(api.payable(parse(url.slice(0,-1)+'91'),wallet))
assert(!api.payable(parse(url.slice(0,-1)+'92'),wallet))
assert(!api.payable(parse(url.replace(to,from)),wallet))
assert(!api.payable(parse(url),{...wallet,accounts:[]}))
assert(!api.payable(parse(url),{...wallet,known:false}))
for (const s of [url,api.link(root,pin,room,'fr',to,'91'),'x'.repeat(331)]) {
 const grid = api.matrix(s), side = Math.sqrt(grid.length)
 const scale = 4, size = (side+8)*scale
 const rgba = new Uint8ClampedArray(size*size*4).fill(255)
 for (let y=0;y<side*scale;y++) for(let x=0;x<side*scale;x++) {
  if (!grid[Math.floor(y/scale)*side+Math.floor(x/scale)]) continue
  const pos = ((y+4*scale)*size+x+4*scale)*4
  rgba.fill(0,pos,pos+3)
 }
 assert.equal(jsQR(rgba,size,size,{inversionAttempts:'dontInvert'}).data,s)
}
assert.equal(api.matrix('x'.repeat(332)),null)

// Run the actual UI handlers in a small DOM double with no signer or network.
const el = {}, $ = id => el[id] ??= {
 hidden:true, value:'', focus(){}, setAttribute(){}, addEventListener(name,fn){this[name]=fn}
}
let fragment, quotes=0
const context = {URL, TextEncoder, $, siteRoot:root, networkPin:pin, scope:room,
 location:{href:url, hash:'#'+url.split('#')[1]},
 history:{replaceState(a,b,hash){fragment=hash}},
 routes:{status:()=>({room})}, view:wallet, busy:false, pending:null, writable:()=>true,
 fr:false, tr:(en,fr)=>context.fr?fr:en, cost(){quotes++}}
const ui = vm.runInNewContext(source+'\npaymentRequests',context)
assert.equal(fragment,'#'+room)
ui.install()
ui.draw()
assert.equal($('requestURL').value,url)
assert.equal($('requestPanel').hidden,false)
assert.equal($('form').hidden,true)
assert.match($('requestSummary').textContent,/Total 16 TEST/)
assert.equal(quotes,0)
for (const key of ['busy','pending','writable']) {
 const previous = context[key]
 context[key] = key === 'writable' ? ()=>false : true
 $('reviewRequest').onclick()
 assert.equal(quotes,0)
 context[key] = previous
}
context.fr=true
ui.draw()
assert.match($('requestSummary').textContent,/Frais 9 TEST/)
$('reviewRequest').onclick()
assert.equal(quotes,1)
assert.equal($('to').value,to)
assert.equal($('amount').value,'7')
assert.equal($('requestURL').value,'')
assert.equal($('form').hidden,false)
$('requestURL').value=url.replace(pin,room)
$('requestURL').oninput()
assert.equal($('form').hidden,true)
assert.equal($('reviewRequest').disabled,true)
assert.equal($('amount').value,'')
assert.equal($('to').value,'')
console.log('PASS canonical links, trust, bounds, manual review, pause, pending, EN/FR and three QR round trips')

// Load the exact generated phone.js with an inert bootstrap and a synthetic view.
// Exercise its real draw/cost handlers. No fetch, worker or signing primitive exists here.
const doc = readFileSync(join(process.argv[2], 'site/wallet.html'), 'utf8')
const phone = readFileSync(join(process.argv[2], 'site/phone.js'), 'utf8')
assert(doc.indexOf('src="requests.js"') < doc.indexOf('src="phone.js"'))
const nodes = {}
const element = () => ({
 hidden:true, value:'', options:[], dataset:{}, style:{}, classList:{toggle(){}},
 append(...items){for(const x of items)if(x.id)nodes[x.id]=x}, add(o){this.options.push(o)}, replaceChildren(){}, querySelectorAll(){return []},
 setAttribute(){}, focus(){}, addEventListener(event,fn){this[event]=fn}
})
for (const [,id] of doc.matchAll(/\bid="([^"]+)"/g)) {
 assert(!nodes[id],id)
 nodes[id]=element()
}
nodes.action.value='job_commission'
const location = new URL(url)
const sandbox = vm.createContext({
 URL, URLSearchParams, TextEncoder, siteRoot:root, networkPin:pin, location,
 history:{replaceState(a,b,h){location.hash=h}},
 document:{documentElement:{},getElementById:id=>nodes[id],createElement:element,querySelectorAll:()=>[]},
 Option:class{constructor(label,value){this.value=value}},
 routes:{init:()=>new Promise(()=>{}),status:()=>({room})},directPeer:null,
 wallet:{...wallet,jobs:{},activity:[],height:7,nonce:1}
})
vm.runInContext(source,sandbox)
vm.runInContext(phone,sandbox)
vm.runInContext(`
 view=wallet; channel={rx:0,tx:0}; cfg={expiry:Date.now()+60000,pins:{chain:'fixture'}}
 leaseUntil=cfg.expiry;busy=false;draw()
`,sandbox)
assert.equal(location.hash,'#'+room)
assert.equal(nodes.requestURL.value,url)
assert.equal(nodes.amount.value,'')
assert.equal(nodes.send.disabled,true)
nodes.reviewRequest.onclick()
assert.equal(nodes.amount.value,'7')
assert.equal(nodes.cost.textContent,'Fee 9 TEST · Total 16 TEST')
assert.equal(nodes.send.disabled,false)
vm.runInContext('leaseUntil=0;draw()',sandbox)
assert.equal(nodes.send.disabled,true)
assert.equal(nodes.balance.textContent,'—')
console.log('PASS generated wallet integration in a DOM double, review only, balance hidden after expiry')
