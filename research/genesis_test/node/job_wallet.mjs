// Historical TEST reader for the two-Job research fixture. It verifies the
// certified transaction projection. Native replay also checks rounds and roots.
import {dualKeys,verifyQuorum} from '../../../wallet-adapters/browser/authority.mjs'
import {canonical,check,commitmentPattern,digest,encode,fields,integer,matches,
        parseWire,shaHex,transcript} from '../../../wallet-adapters/browser/wire.mjs'

const component='application-storage'
const archive='1d65b5909a121646dc80a7b93d056e9feaaafd919d726f39904f6d7d3c651a11'
const assetPin='9401ac21478a114370c54970d569449451130eea660fa30e5828a455db3922c5'
const source='e555d866a85fbebf918fcf0761ec62bbf0dba388'
const same=(x,y)=>check(canonical(x)===canonical(y),'terms')
const signed=(domain,body)=>transcript('CRYPTOGENESIS/'+domain+'/v1',body)
const record=text=>{
  const value=parseWire(text)
  check(canonical(value)===text)
  return value
}

function expectedWork(asset){
  check(shaHex(encode(canonical(asset)+'\n'))===assetPin,'asset')
  const {rows,rights}=asset
  check(rights.archive===archive)
  const seats=[...new Set(rows.flatMap(r=>r.counted))]
  const gaps=Object.fromEntries(seats.map(seat=>{
    const duties=rows.filter(r=>r.counted.includes(seat)).map(r=>r.height)
    const missing=duties.flatMap((h,i)=>i && h>duties[i-1]+1n?[[duties[i-1],h]]:[])
    return [seat,missing]
  }))
  const terms=[
    digest('duty-table-v1',rights),
    digest('duty-gaps-v1',{rights,task:'find gaps between certified duties'})
  ]
  return [rows,gaps].map((value,i)=>{
    const job='verification-'+i, spec=terms[i], evidence=digest('deliverable-v1',value)
    const sponsor='sponsor-'+i, worker='worker-'+i, reviewer='reviewer-'+i
    const verdict=digest('local-check-v1',{deliverable:evidence,spec})
    const expires=i===0?251n:257n
    return [
      [sponsor,0n,'job_commission',{job,spec,worker,reviewer,arbiter:'arbiter',amount:15n,expires}],
      [worker,0n,'job_submit',{job,spec,evidence}],
      [reviewer,0n,'job_review',{job,spec,evidence,verdict,approve:true}],
      [sponsor,1n,'job_accept',{job,spec,evidence,verdict}],
      [worker,1n,'job_settle',{job}]
    ]
  }).flat()
}

function upgrade(g,prior,tx){
  const registry=g.evolution_registry, before=registry.active[component]
  check(before.implementation==='genesis-reservation-v1')
  const reservation={profile:'sov.application-storage-160-valueless-v1',pages:81n,reserved_bytes:7962624n}
  const specification=digest('valueless-application-reservation-v1',{
    resource_profile:reservation.profile,reserved:reservation,
    record_bytes:{contracts:133120n,jobs:2048n,grants:4096n},
    write_rule:'monotonic-after-governor-quorum-and-storage-review'
  })
  const successor={implementation:'governed-reservation-v1',source,
    dependencies:digest('local-dependencies-v1',{source,archive}),evidence:before.evidence,
    specification,reservation}
  same(tx.payload,{component,previous:digest('evolution-capability-v1',before),successor,
    constitution:registry.constitution,parent:digest('block',prior),state_root:prior.state_root,height:2n})
  check(tx.actor==='governance' && tx.kind==='admit_capability' &&
        tx.nonce===0n && tx.policy_version===0n)
}

// The caller supplies a separately authenticated SHA-256 of the pins. No URL,
// key material or executable content is accepted from any evidence file.
export function verifyJobs(proof,pinsText,trusted){
  check(typeof pinsText==='string' && pinsText.length<=8192 &&
    shaHex(encode(pinsText))===trusted,'pin')
  const pins=record(pinsText)
  fields(pins,['format','chain','height','tip','root','balances'])
  check(pins.format==='omega.test.jobs.v1' && pins.height===11n)
  check(typeof proof==='string' && proof.length<=16*1024*1024)
  const lines=proof.split('\n',15)
  check(lines.length===14 && lines.pop()==='')
  const [g,asset,...blocks]=lines.map(record)
  check(digest('genesis',g)===pins.chain,'origin')
  fields(g,['accounts','evolution_registry','governors','launch_profile','name','native_asset',
    'native_compute','native_fees','protocol','retirement_rule','round_protocol',
    'validator_membership','validators'])
  same(g.native_asset,{symbol:'TEST',decimals:0n})
  same(g.native_compute,{base_fee:3n,batch:{actions:4n,bytes:262144n,collect_ms:0n,fuel:250000n},
    compile_byte_fee:1n,fuel_price:1n,omega_assets:'omega-assets-v1',
    profile:'sovereign-native-compute-valueless-v4',storage:{pages:80n,reserved_bytes:7962624n}})
  same(g.native_fees,{collector:'collector',registration:3n,transfer:2n})
  check(g.protocol===1n && g.round_protocol==='standard-dual-pq-rounds-v2' &&
    g.launch_profile==='pq-only-valueless-v1' && g.validator_membership==='fixed-cardinality-replacement-v1')
  const keys=new Set()
  function group(policies){
    return Object.fromEntries(Object.entries(policies).map(([name,p])=>{
      fields(p,['threshold','version','keys'])
      check(p.threshold===2n && p.version===1n)
      dualKeys(p.keys,keys)
      return [name,p.keys]
    }))
  }
  const validators=group(g.validators), governors=group(g.governors)
  const experts=group(g.evolution_registry.reviewers)
  check(Object.keys(validators).length===4 && Object.keys(governors).length===4)
  const entries=Object.entries(g.accounts)
  const actors=group(Object.fromEntries(entries.map(([name,a])=>[name,a.policy])))
  const balances=Object.fromEntries(entries.map(([name,a])=>[name,integer(a.balance)]))
  const schedule=expectedWork(asset)
  let parent=pins.chain, escrow=0n, paid=0n, fees=0n
  for(const [i,block] of blocks.entries()){
    const height=BigInt(i+1)
    fields(block,['body','certificate'])
    const {body,certificate}=block
    fields(body,['chain_id','epoch','height','parent_hash','protocol','state_root','transactions'])
    check(body.chain_id===pins.chain && body.protocol===1n && body.height===height &&
      body.parent_hash===parent && body.epoch===(i<2?0n:1n) && matches(body.state_root,commitmentPattern))
    verifyQuorum(validators,certificate,3n,signed('finality',body))
    check(Array.isArray(body.transactions) && body.transactions.length===1)
    const item=body.transactions[0], tx=item.body
    fields(item,['body','approvals','proof','signatures'])
    fields(tx,['actor','chain_id','kind','nonce','payload','policy_version','protocol','valid_until'])
    check(tx.chain_id===pins.chain && tx.protocol===1n && tx.valid_until===height)
    const message=signed('transaction',tx)
    if(height===2n){
      check(escrow===15n)
      upgrade(g,blocks[0].body,tx)
      fields(item.signatures,[])
      verifyQuorum(governors,item.approvals,3n,message)
      verifyQuorum({storage:experts[component]},{storage:item.proof},1n,signed('possession',tx))
    }else{
      const [actor,nonce,action,input]=schedule.shift()
      check(tx.kind==='compute' && tx.actor===actor && tx.nonce===nonce && tx.policy_version===1n)
      same(tx.payload,{action,input,fee:3n})
      fields(item.approvals,[])
      fields(item.proof,[])
      verifyQuorum({[actor]:actors[actor]},{[actor]:item.signatures},1n,message)
      balances[actor]=integer(balances[actor]-3n)
      balances.collector=integer(balances.collector+3n)
      fees+=3n
      if(action==='job_commission'){
        check(escrow===0n)
        balances[actor]=integer(balances[actor]-input.amount)
        escrow=input.amount
      }else if(action==='job_settle'){
        check(escrow===15n)
        balances[actor]=integer(balances[actor]+escrow)
        paid+=escrow
        escrow=0n
      }
    }
    parent=digest('block',body)
  }
  same(balances,pins.balances)
  check(parent===pins.tip && blocks.at(-1).body.state_root===pins.root && schedule.length===0)
  check(paid===30n && escrow===0n && fees===30n)
  return {chain:pins.chain,tip:parent,height:blocks.length,paid:String(paid),fees:String(fees),
          escrow:String(escrow),settlements:2,scope:'historical TEST fixture, one administrator'}
}
