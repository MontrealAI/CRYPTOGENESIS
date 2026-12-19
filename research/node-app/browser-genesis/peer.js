function peer(){
  const {identity,hash,replay,execute,need}=ledger()
  let me,role,pin,index,head,locked,chain=Promise.resolve()
  async function run([op,...args]){
    if(op==='create'){
      need(!me)
      role=args[0]
      me=await identity()
      return me.key
    }
    if(op==='bind'){
      need(!pin)
      const g=args[0],id=await hash(g)
      const s=await replay([g,[]],id)
      index=(role==='wallet'?s.wallets:s.voters).indexOf(me.key)
      need(index>=0)
      pin=id
      head=s
      return pin
    }
    const s=await replay(args[0],pin)
    if(op==='commit'){
      need(s.height===head.height+1 && args[0][1].at(-1)[0][0][1]===head.tip)
      head=s
      locked=null
      return [s.tip,s.balance]
    }
    need(s.tip===head.tip)
    if(op==='pay'){
      need(role==='wallet')
      const tx=[pin,s.tip,s.height+1,index,1-index,args[1],s.nonces[index]+1]
      const p=[tx,await me.sign('payment',tx)]
      await execute(s,p)
      return p
    }
    need(op==='vote'&&role==='voter')
    const next=await execute(s,args[1])
    need(!locked||locked===next.tip)
    locked=next.tip
    return [me.key,await me.sign('vote',locked)]
  }
  // Serialize validation and locking across asynchronous signature operations.
  onmessage=e=>{chain=chain.then(()=>run(e.data)).then(
    value=>postMessage({value}),()=>postMessage({refused:true}))}
}
