// Runs only in the private controller browser. No exported signing material.
let seats,root,settlement
async function prepare(step){
 if(step==='compute'||step==='commerce')
  return gov('stage',step,{scope:'temporary-test',state:states.at(-1),work})
 if(step==='grant')return wallets[0]('permit_guest',await wallets[2]('demo_grant'))
 if(step==='replace'){
  validators.push(role())
  seats[roster[4]]=await validators[4]('seat',roster[4])
  const item=await gov('motion',roster[4],roster[3],seats[roster[4]])
  return gov('approve',item,await validators[4]('prove',item))
 }
 if(step==='growth')return gov('grow')
 if(step.startsWith('job_')){
  if(step==='job_commission')await reconcile(root)
  const index={job_commission:0,job_submit:1,job_review:2,job_accept:0,job_settle:1}[step]
  return wallets[index]('operation',step)
 }
 const [from,to,amount]=step.split(' ')
 return wallets[Number(from)]('payment',to,Number(amount))
}
async function execute(tx){
 const r=await block(tx)
 if(tx.body.kind==='replace_validator'){
  validators[3].close()
  await validators[4]('bind',doc)
  active[3]=validators[4]
 }
 root=r.cid
 return r
}
async function ping(){
 const tips=await call(active,'ping_seat')
 need(tips.length===4&&tips.every(t=>t===states.at(-1).tip))
 return tips.length
}
