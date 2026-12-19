// Runs offline, with no wallet state, storage, fetching or code from the receipt.
import { verifyProfile, verifyWitness } from './checkpoint.mjs'
import { verifySettlement, transactionPattern } from './settlement.mjs'
import { dualKeys, verifyQuorum } from './authority.mjs'
import { canonical, check, fields, matches, accountPattern, commitmentPattern,
  parseWire, transcript, shaHex, encode, digest, integer } from './wire.mjs'

/* SHARED MEMBERSHIP */
function record(line){
  const parsed=parseWire(line)
  check(canonical(parsed)===line)
  return parsed
}
async function utf8(file,limit){
  check(file && file.size>0 && file.size<=limit)
  const bytes=new Uint8Array(await file.arrayBuffer())
  check(bytes.length===file.size && bytes[0]===123)
  return new TextDecoder('utf-8',{fatal:true}).decode(bytes)
}
async function inspect(file,trust,prior){
  const raw=await utf8(file,16*1024*1024)
  const nl=raw.indexOf('\n')
  check(nl>0 && nl<2048 && raw.endsWith('\n'))
  const m=record(raw.slice(0,nl)), body=raw.slice(nl+1)
  fields(m,['format','verifier','chain','anchor','id','height','through','receipt','sha256'])
  const isJob=m.format==='sovereign.test.job.v1' && m.verifier==='job-v1'
  check((isJob || m.format==='sovereign.test.payment.v1' && m.verifier==='payment-v1') && m.chain===trust.network.chain &&
    m.anchor===trust.pin && matches(m.id,transactionPattern) && integer(m.height,1n)<=integer(m.through,1n) &&
    m.through<=16384n && shaHex(encode(body))===m.sha256)
  if(prior)check(m.receipt===prior.receipt && m.id===prior.id && m.through>=prior.head.height)
  const network=trust.network
  const it=body.matchAll(/([^\n]*)\n/g)
  const next=()=>record(it.next().value[1])
  const receipt=next(), head=next()
  fields(receipt,['packet','certificate'])
  check(shaHex(encode(canonical(receipt)))===m.receipt)
  const cp=receipt.packet.checkpoint
  const proof=verifySettlement(network,receipt.packet,m.id,cp.statement.issued_at,trust.start)
  check(receipt.packet.blocks.length===1 && proof.height===m.height)
  const tip=verifyWitness(network,head,head.statement.issued_at,proof.statement)
  check(tip.height===m.through && tip.issued_at<=BigInt(Math.floor(Date.now()/1000)))
  if(prior)check(tip.issued_at>=prior.head.issued_at)
  const tracker=membership(network)
  let parent=network.chain, payment, count=0
  for(let h=1n;h<=tip.height;h++){
    const block=next()
    tracker.advance(block,h,parent)
    parent=digest('block',block.body)
    if(h===1n)check(parent===trust.start.block_id && block.body.state_root===trust.start.state_root)
    if(h===prior?.head.height)check(parent===prior.head.block_id && block.body.state_root===prior.head.state_root)
    if(h===proof.height){
      check(parent===proof.block && canonical(block.body)===canonical(receipt.packet.blocks[0]) &&
        canonical(receipt.certificate)===canonical(block.certificate))
    }
    for(const item of block.body.transactions){
      if(shaHex(encode(canonical(item)))===m.id){
        check(h===proof.height)
        payment=item.body
        count++
      }
    }
    if(h===tip.height)check(parent===tip.block_id && block.body.state_root===tip.state_root)
    if(h%4n===0n)postMessage({phase:'checking',height:String(h)})
  }
  check(it.next().done && count===1)
  if(isJob){
    const job=tracker.operations.get(m.id)
    check(payment.kind==='compute' && job && job.height===m.height)
    return {id:m.id,receipt:m.receipt,chain:m.chain,height:m.height,head:tip,
      job,amount:job.amount,fee:job.fee,changes:tracker.changes}
  }
  check(payment.kind==='transfer')
  fields(payment.payload,['amount','fee','to'])
  const {amount,fee,to}=payment.payload
  integer(amount,1n)
  check(fee===9n && matches(to,accountPattern) && matches(payment.actor,accountPattern))
  return {id:m.id, receipt:m.receipt, chain:m.chain, height:m.height, head:tip, amount, fee,
    from:payment.actor, to, changes:tracker.changes}
}
self.onmessage=async ({data})=>{
  try{
    const raw=await utf8(data.anchor,2*1024*1024)
    check(shaHex(encode(raw))===data.trusted)
    const root=record(raw)
    fields(root,['profile','first'])
    const network=verifyProfile(root.profile,data.profile)
    check(network.symbol==='TEST' && network.decimals===0)
    const start=verifyWitness(network,root.first,root.first.statement.issued_at)
    check(start.height===1n)
    const trust={network,start,pin:shaHex(encode(canonical(root.first)))}
    const earlier=data.original ? await inspect(data.original,trust) : null
    const result=await inspect(data.proof,trust,earlier)
    postMessage({phase:'verified',result,compared:earlier?.head.height})
  }catch{postMessage({phase:'failed'})}
}
