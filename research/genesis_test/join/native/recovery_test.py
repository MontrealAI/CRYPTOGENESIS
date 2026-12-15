"""Storage and concurrency refusals. Only use already-public TEST transactions."""
from client import browser
from pathlib import Path
from verify import read
from cryptogenesis.submission import transaction_id
import sys, json

data,_=read(sys.argv[1])
item=data['seals'][-1]['native_block']['body']['transactions'][0]
original=transaction_id(item)
with browser() as (initial,version):
    ctx=initial.context.browser.new_context()
    page=ctx.new_page()
    page.goto(initial.url)
    other=page.context.new_page()
    other.goto(page.url)
    page.evaluate("async a=>reservePayment(...a)",['local',data['chain'],original,item])
    tests=other.evaluate("""async ([chain,id,item])=>{
      const r={}
      const attempt=async()=>{try{await reservePayment('local',chain,id,item);return false}catch{return true}}
      r.duplicateTab=await attempt()
      r.otherScope=!(await storedIntent('other',chain,id))
      r.otherChain=!(await storedIntent('local',chain+'x',id))
      r.otherPayment=!(await storedIntent('local',chain,'0'.repeat(64)))
      r.recoverable=canon(await storedIntent('local',chain,id))===canon(item)
      await paymentSlot('damaged','reserve',{id,raw:canon(item)+' '})
      r.corruptBytes=!(await storedIntent('damaged',chain,id))
      await rememberReceipt('local','0'.repeat(64),'wrong')
      r.unrelatedReceipt=!!(await storedIntent('local',chain,id))
      await rememberReceipt('local',id,'receipt')
      r.noResend=!(await storedIntent('local',chain,id))&&await attempt()
      const results=await Promise.allSettled([1,2].map(()=>reservePayment('race',chain,id,item)))
      r.oneWinner=results.filter(x=>x.status==='fulfilled').length===1
      return r
    }""",[data['chain'],original,item])
    if not all(tests.values()):
        raise ValueError(tests)
    print(json.dumps(dict(engine=version,tests=tests)))
