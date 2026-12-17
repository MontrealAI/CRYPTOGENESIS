import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { ensure,valid } from '../peer.mjs'
import { trust,inspect,operate,json,boundary,duplicate } from './station.mjs'

const [role,dir,source,pin,arg,key,port,...extra]=process.argv.slice(2)
process.umask(0o077)
try{
 const t=await trust(source,pin)
 ensure(!extra.length,'Extra arguments')
 let report
 if(role==='backup'||role==='restore'){
  ensure(key&&arg&&!port,'Need new destination and independent retention digest')
  report=await duplicate(dir,arg,t,key)
 }else if(role==='inspect'||role==='receipt'){
  const {index,floor,result}=await inspect(dir,t)
  ensure(index&&!key,'Expected committed archive')
  report={binding:t.digest,...index.head,objects:result.objects.length,version:floor.body.version,
    boundary:boundary(t,index,floor)}
  if(role==='receipt'){
   ensure(valid(arg)||/^[a-f0-9]{64}$/.test(arg),'Expected transaction ID or receipt CID')
   report.match=JSON.parse(execFileSync('python',[fileURLToPath(new URL('lookup.py',import.meta.url)),
    dir,index.head.root,arg],{timeout:30000,stdio:['ignore','pipe','ignore']}))
  }
 }else{
  const policy=arg?await json(arg):{}
  await operate(role,dir,t,policy,key,port)
 }
 if(report)console.log(JSON.stringify({role,signer:false,ledgerWrites:false,status:'historical',
  currentBalance:null,...report}))
}catch(e){
 console.error(JSON.stringify({status:'paused',reason:role==='receipt'?'Receipt or archive did not verify':e.message}))
 process.exitCode=1
}
