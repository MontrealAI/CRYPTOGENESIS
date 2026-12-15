// Archived certificates only. No live clock, private keys or writable ledger.
import { verifyProfile, verifyWitness } from './checkpoint.mjs'
import { verifySettlement } from './settlement.mjs'
import { dualKeys, verifyQuorum } from './authority.mjs'
import { canonical, check, fields, matches, accountPattern, commitmentPattern,
  parseWire, transcript, shaHex, encode, digest } from './wire.mjs'
/* MEMBERSHIP */

const pins = /* PINS */
const table = /* TABLE */
const zipHash = '78ed3156dccd6386db92c3797131355d38e241d548aa7cbc1fb49fa9bbc5f151'
const length = 3597841
const filename = 'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip'
async function exact(stream, size) {
  const reader = stream.getReader()
  const buffer = new Uint8Array(size)
  let cursor = 0
  for (;;) {
    const {value, done} = await reader.read()
    if (done) break
    check(cursor + value.length <= size)
    buffer.set(value, cursor)
    cursor += value.length
  }
  check(cursor === size)
  return buffer
}

async function verify(file) {
  let stream
  if (file) {
    check(file.size===length)
    stream=file.stream()
  } else {
    const response=await fetch(filename,{credentials:'omit',redirect:'error',cache:'no-store'})
    check(response.status===200)
    stream=response.body
  }
  const raw=await exact(stream,length)
  check(shaHex(raw)===zipHash)
  postMessage({phase:'archive'})
  async function text(name) {
    const [start,size,plain]=table[name]
    const data=new Blob([raw.subarray(start,start+size)]).stream()
    const bytes=await exact(data.pipeThrough(new DecompressionStream('deflate-raw')),plain)
    return new TextDecoder('utf-8',{fatal:true}).decode(bytes)
  }
  const read=async name=>parseWire(await text(name+'.json'))
  const net=verifyProfile(await read('profile'),pins.profile)
  check(net.chain===pins.chain && net.symbol==='TEST' && net.decimals===0)
  const history=await text('history.jsonl')
  check(shaHex(encode(history))===pins.history)
  const lines=history.trimEnd().split('\n')
  check(lines.length===9)
  const origin=parseWire(lines[0]), end=parseWire(lines[8])
  check(origin.format==='cryptogenesis.archive.v1' && canonical(origin.genesis)===canonical(net.genesis))
  const roster=membership(net)
  let parent=net.chain, previous
  const labels={4:'before',5:'change',6:'after'}
  const seen=new Set()
  const records=[]
  for(let i=1;i<=7;i++) {
    const h=BigInt(i)
    const block=parseWire(lines[i]), cp=await read(i)
    const statement=verifyWitness(net,cp,cp.statement.issued_at,previous)
    if(i===1)check(shaHex(encode(canonical(cp)))===pins.first)
    check(statement.height===h && block.body.transactions.length===1)
    const prior=roster.advance(block,h,parent)
    if(i===6) check(Object.hasOwn(block.certificate,'seat-e'))
    if(i>5) check(!Object.hasOwn(block.certificate,'seat-d'))
    parent=digest('block',block.body)
    check(parent===statement.block_id && block.body.state_root===statement.state_root)
    const tx=block.body.transactions[0]
    const id=shaHex(encode(canonical(tx)))
    check(!seen.has(id))
    seen.add(id)
    records.push(tx.body)
    if(labels[i]){
      const name=labels[i], receipt=await read(name)
      check(id===pins[name] && canonical(receipt.packet.checkpoint)===canonical(cp))
      const proof=verifySettlement(net,receipt.packet,id,statement.issued_at)
      check(proof.height===h && proof.block===parent && receipt.packet.blocks.length===1)
      check(canonical(receipt.packet.blocks[0])===canonical(block.body))
      verifyQuorum(prior,receipt.certificate,3n,transcript('CRYPTOGENESIS/finality/v1',block.body))
      check(canonical(receipt.certificate)===canonical(block.certificate))
    }
    previous=statement
    postMessage({phase:'block',height:i})
  }
  const head=await read('head')
  check(shaHex(encode(canonical(head)))===pins.head && canonical(head.statement)===canonical(previous))
  verifyWitness(net,head,head.statement.issued_at,previous)
  check(end.format==='cryptogenesis.archive.end.v1' && end.tip===parent && end.chain_id===net.chain && end.height===7n)
  const [,grantA,grantB,payment,swap,back]=records
  check(grantA.kind==='sponsor_account' && grantB.kind==='sponsor_account')
  const a=grantA.payload.account,b=grantB.payload.account
  check(a!==b && payment.kind==='transfer' && payment.actor===a && payment.payload.to===b &&
    payment.payload.amount===7n && payment.payload.fee===9n)
  check(roster.changes.length===1 && swap.kind==='replace_validator' &&
    swap.payload.outgoing==='seat-d' && swap.payload.incoming==='seat-e')
  check(back.kind==='transfer' && back.actor===b && back.payload.to===a &&
    back.payload.amount===3n && back.payload.fee===9n)
  return {phase:'verified',tx:pins.before,checkpoint:pins.head}
}
self.onmessage=async ({data})=>{
  try { postMessage(await verify(data.file)) }
  catch { postMessage({phase:'failed'}) }
}
