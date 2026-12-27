// Pure UI state exercise. No keys, browser, network or real ledger.
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'

function exercise(source) {
  const assert=(v,m)=>{if(!v)throw Error(m)}
  const make=runInNewContext(String.raw`(localStorage,chain,account,nonce,fr)=>{
    const identity={account},history={},profile={pins:{}}
    let busy=false,uncertain=false,activeId=null,activeNonce=null,clears=0,wake
    const latest={value:'',readOnly:false},note={textContent:''},words={pending:'pending'}
    const validId=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)
    const t=(en,f)=>fr?f:en
    function requireThat(v){if(!v)throw Error('invalid')}
    const certifiedState=()=>({owner:nonce===null?null:{nonce}})
    const invalidate=()=>clears++
    const buttons=()=>reconcileSlot()
    const root={ownerDocument:{defaultView:{addEventListener:(type,cb)=>{if(type==='storage')wake=cb}}}}
`+source+`
    followOpening()
    return {
      wake, buttons, setBusy:v=>busy=v,
      read:()=>({key:slot.key,value:slot.value,nonce:slot.nonce,match:journalMatches(),fault:journalFault,uncertain,activeId,activeNonce,clears,latest})
    }
}`,Object.create(null),{timeout:1000})
  const count=64, records=new Map(), blocked=new Set()
  const store={getItem(k){if(blocked.has(k))throw Error("offline");return records.get(k)??null}}
  const id=i=>(i+1).toString(16).padStart(64,"0")
  const windows=Array.from({length:count},(_,i)=>make(store,"test-chain","wallet-"+id(i).slice(-40),i%8===7?null:i,!!(i%2)))
  const keys=windows.map(w=>w.read().key)
  assert(new Set(keys).size===count,"duplicate keys")
  let checks=0
  for(let i=0;i<count;i++){
    let w=windows[i],k=keys[i],before=windows.map(w=>w.read().clears)
    w.wake({key:k,newValue:id(i)})
    assert(w.read().clears===0&&w.read().activeId===null,"forged event")
    const mode=i%8
    if(mode===2) w.setBusy(true)
    if(mode===3)blocked.add(k)
    else records.set(k,mode===4?"invalid":mode===1||mode===6?id(i):"hold")
    for(const peer of windows)peer.wake()
    for(let j=0;j<count;j++)if(i!==j){assert(windows[j].read().clears===before[j],"cross-wallet");checks++}
    if(mode===2){
      assert(w.read().clears===0&&!w.read().match,"busy")
      w.setBusy(false)
      w.buttons()
    }
    let r=w.read()
    if(mode===7){
      assert(r.nonce===0&&!r.activeId&&r.clears===1&&r.match,"grant transition")
      records.set(r.key,id(i));w.wake()
    }else if(mode===3||mode===4){
      assert(r.fault&&r.uncertain&&!r.activeId&&!r.match,"missing store")
      blocked.delete(k);records.set(k,id(i));w.wake()
      assert(w.read().fault&&!w.read().activeId,"fault changed")
      continue
    }else if(mode!==1&&mode!==6){
      assert(r.uncertain&&!r.activeId&&r.value==="hold"&&r.match,"hold")
      if(mode===5){
        records.delete(k);w.wake()
        assert(w.read().fault&&w.read().uncertain,"removed hold")
        continue
      }
      records.set(k,id(i));w.wake()
    }
    r=w.read()
    assert(r.uncertain&&r.activeId===id(i)&&r.latest.readOnly&&r.activeNonce===r.nonce&&r.match,"ID")
    if(mode===6){
      records.set(k,id(i+1));w.wake()
      assert(w.read().fault&&w.read().activeId===id(i)&&w.read().uncertain,"replaced ID")
    }
  }
  return {selectedWallets:count,scenarios:8,unrelatedWalletChecks:checks,retainedHolds:windows.filter(w=>w.read().uncertain).length}
}
const result=exercise(readFileSync(new URL('./peer.js',import.meta.url),'utf8'))
if(result.selectedWallets!==64 || result.scenarios!==8 || result.unrelatedWalletChecks!==4032 ||
   result.retainedHolds!==64) throw Error('incomplete wallet exercise')
console.log('PASS simulated wallet state',JSON.stringify(result))
