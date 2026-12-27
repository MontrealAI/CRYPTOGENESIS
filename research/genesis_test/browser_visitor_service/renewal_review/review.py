"""H5 browser transformations. Execute directly only on pinned public files."""
from pathlib import Path
from hashlib import sha256

def pinned(name, digest):
    raw = Path(name).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(name)
    return raw.decode()

def edit(src,a,b):
    if src.count(a)!=1:
        raise ValueError(a)
    return src.replace(a,b)

def revise_reader(js):
    a=js.index("function floor(chunks){")
    b=js.index("const expanded=",a)
    js=js[:a]+"""const auditedH5=new Map([
 ['bafkreih3gkcto2vdjzukrech5uo3q6kguaruztvkuy2njlgykzsetizvf4',1798222717],
 ['bafkreih3jptosscostdstlkgc4jt46o3tu2nm5smep3hm6nbwelybsm2oe',1798225929],
 ['bafkreidvokiq2lzg66ma4kkshewszcsmlbgpgqzwr5su2uzapcnmynbhva',1798229133],
 ['bafkreig6wyyn4iktp6z2gh3cvyh5r6rcwb6ng6vzz7jrwmhdmuxecu7hiq',1798232318],
 ['bafkreifaachji2jn6np73qb6a2eacxkbfvfueya4hmmmxseaaf5er4kzmi',1798235536]
])
const verifiedFloors=new WeakMap()
const floorTimes=new WeakMap()
function liveFloor(chunks){
  const time=floorTimes.get(chunks)
  const now=Math.floor(Date.now()/1000)
  need(time && Number.isSafeInteger(now) && time.issued<=now && now<time.until)
}
function saveFloor(chunks,cid){
  liveFloor(chunks)
  floor(chunks)
  const record=verifiedFloors.get(chunks).at(-1)
  need(record.height===chunks.length && record.link===cid)
  return JSON.stringify(record)
}
function floor(chunks){
  if(floorTimes.has(chunks)) liveFloor(chunks)
  const item=localStorage.getItem(key())
  if(item===null) return
  const saved=JSON.parse(item)
  need(saved && typeof saved==='object' && !Array.isArray(saved))
  const {height,link}=saved
  need(Number.isSafeInteger(height)&&height>=1&&typeof link==='string'&&C.test(link)&&chunks.length>=height)
  const record=verifiedFloors.get(chunks)?.[height-1]
  need(record && record.height===height && record.link===chunks[height-1].link)
  const same=record.link===link
  const known=height===5 && auditedH5.has(link)
  // The original writer stored exactly {height,link}. A v2 floor must never
  // be downgraded to that format just because its reference is known.
  if(Object.keys(saved).length===2){
    if(same) return
    need(known && record.tip===PROFILE.floor.tip && record.issued>auditedH5.get(link))
    return
  }
  need(Object.keys(saved).length===5 && saved.version===2 &&
    typeof saved.tip==='string' && saved.tip===record.tip &&
    Number.isSafeInteger(saved.issued) && saved.issued>0)
  if(known) need(saved.tip===PROFILE.floor.tip && saved.issued===auditedH5.get(link))
  need(same ? record.issued===saved.issued : record.issued>saved.issued)
}
""" +js[b:]
    # Only compare a changed reference after native verification, before returning any state.
    start=js.index("async function anchor(chunks)")
    end=js.index("async function replay(",start)
    js=js[:start]+edit(js[start:end],"floor(chunks)","")+js[end:]
    js=edit(js,"need(rows.at(-1).receipt.block_hash===latest.tip)","""need(rows.at(-1).receipt.block_hash===latest.tip)
  need(rows.length>=5 && rows[4].receipt.block_hash===PROFILE.floor.tip)
  need(rows.length===chunks.length && payload.checkpoints.length===rows.length)
  verifiedFloors.delete(chunks)
  floorTimes.delete(chunks)
  const replayedFloorRows=rows.map((row,i)=>{
    const stmt=JSON.parse(payload.checkpoints[i]).statement
    need(stmt.height===i+1 && stmt.block_id===row.receipt.block_hash &&
      Number.isSafeInteger(stmt.issued_at) && stmt.issued_at>0)
    const link=chunks[i].link
    need(typeof link==='string' && C.test(link) && stmt.chain_id===PROFILE.floor.chain)
    if(i===4 && auditedH5.has(link)) need(stmt.issued_at===auditedH5.get(link))
    if(i===rows.length-1){
      need(Number.isSafeInteger(stmt.valid_until) && stmt.valid_until>stmt.issued_at)
      floorTimes.set(chunks,{issued:stmt.issued_at,until:stmt.valid_until})
    }
    return {version:2,height:i+1,link,tip:stmt.block_id,issued:stmt.issued_at}
  })
  verifiedFloors.set(chunks,replayedFloorRows)
  try {
    liveFloor(chunks)
    floor(chunks)
  } catch(error){
    verifiedFloors.delete(chunks)
    floorTimes.delete(chunks)
    throw error
  }""")
    js=edit(js,"JSON.stringify({height:chunks.length,link:end.cid})","saveFloor(chunks,end.cid)")
    return js


def revise_entrance(ui):
    if not isinstance(ui, str) or sha256(ui.encode("utf8")).hexdigest() != (
            "528c85d7b8fa4f891f7040ed5010ae9f9d11a912b444f22b82c2459672867c61"):
        raise ValueError("Unexpected H5 public entrance")

    def edit(old, new):
        nonlocal ui
        if ui.count(old) != 1:
            raise ValueError("H5 entrance anchor missing or ambiguous")
        ui = ui.replace(old, new)

    # Busy remains true through the entire action, including after pagehide.
    # This keeps async callbacks associated with the original page generation.
    edit("let activeNonce=null", """let activeNonce=null
  let pageEpoch=0, actionEpoch=null, registered=false
  const current=()=>actionEpoch!==null && actionEpoch===pageEpoch""")
    edit("      busy=true", "      actionEpoch=pageEpoch\n      busy=true")
    edit("        await action()", "        await action()\n        if (!current()) return")
    edit("        if (el===unlock) clearWallet()",
         "        if (!current()) return\n        if (el===unlock) clearWallet()")
    edit("        busy=false", "        actionEpoch=null\n        busy=false")
    edit("  root.ownerDocument.defaultView.addEventListener('pagehide',()=>{",
         "  root.ownerDocument.defaultView.addEventListener('pagehide',()=>{\n    pageEpoch++")
    edit("    requireThat(enabled)", "    requireThat(enabled && current())")
    edit("    for (const origin of profile.origins) {",
         "    for (const origin of profile.origins) {\n      requireThat(current())")

    for point in [
        "const h=await recover(origin)",
        "const h=await read()",
        "const id=await inWorker(take(),chain,{kind:'identify'})",
        "const id=await inWorker(secret.slice(),chain,{kind:'identify'})",
        "const s=certifiedState(await read(),profile.pins,identity.account)",
        "await navigator.locks.request(key,async()=>{",
        "await bindings.grant(proof)",
        "const s=certifiedState(await read(),profile.pins,identity.account,to.value)",
        "const state=certifiedState(await read(),profile.pins,intent.from,intent.to)",
        "const proof=await payment(h,id)",
        "},{singleGateway})",
    ]:
        indent = ui[ui.rfind("\n", 0, ui.index(point))+1:ui.index(point)]
        if point.startswith("await navigator.locks.request("):
            indent += "  "
        edit(point, point + "\n" + indent + "requireThat(current())")
    edit("    await refresh()", "    requireThat(current())\n    await refresh()")
    # A local proof can fail without ever reaching the sponsor. Write the
    # permanent marker only after proof generation, still inside the same
    # Web Lock. Never remove a marker, even after an ambiguous write or reply.
    edit("""        localStorage.setItem(key,'hold')
        requireThat(localStorage.getItem(key)==='hold')""", """        requireThat(current() && localStorage.getItem(key)===null)
        certifiedState(history,profile.pins,identity.account)""")
    edit("        await bindings.grant(proof)", """        requireThat(current() && localStorage.getItem(key)===null)
        const fresh=certifiedState(history,profile.pins,identity.account)
        requireThat(!fresh.owner && fresh.sponsorNonce===s.sponsorNonce)
        localStorage.setItem(key,'hold')
        requireThat(localStorage.getItem(key)==='hold' && current())
        certifiedState(history,profile.pins,identity.account)
        await bindings.grant(proof)""")
    # signOnce retains the original nonce journaling, secret cleanup and worker.
    # Recheck the page generation both after waiting for the lock and on return.
    edit("    const signed=await signOnce(await reauthenticate(),chain,{...intent,state})",
         """    const signed=await signOnce(await reauthenticate(),chain,{...intent,state},{
      signer:(secret,network,request)=>{
        requireThat(current())
        certifiedState(history,profile.pins,intent.from,intent.to)
        return inWorker(secret,network,request)
      }
    })
    requireThat(current())""")
    edit("    await bindings.submit(signed.wire)", """    requireThat(current())
    certifiedState(history,profile.pins,intent.from,intent.to)
    await bindings.submit(signed.wire)""")

    # Keep registration separate from the payment verifier. The rows and
    # seals below come from the same native replay as the certified balance.
    edit("  const account=add(get,'p')", """  const account=add(get,'p')
  const grantReceipt=add(get,'p')
  grantReceipt.setAttribute('data-proof','registration')
  grantReceipt.style.overflowWrap='anywhere'
  function registration(h) {
    let found=''
    for(let i=5;i<h.rows.length;i++){
      const row=h.rows[i]
      const txs=JSON.parse(h.payload.seals[i]).native_block.body.transactions
      for(const [pos,{body}] of txs.entries()){
        if(body.kind!=='sponsor_account' || body.payload.account!==identity.account) continue
        const txid=row.ids[pos], digest=row.settlements[pos]
        requireThat(!found && body.chain_id===chain && body.actor==='sponsor' &&
          Number.isSafeInteger(body.nonce) && body.nonce>=2 && body.nonce<102 &&
          body.payload.amount===25 && body.payload.fee===14 &&
          samePolicy(body.payload.policy,identity.policy) &&
          row.validators.length===4 && row.certificate.length>=3 &&
          row.receipt.block_hash && validId(txid) && validId(digest))
        found=t('Verified grant · 25 TEST · block ','Versement vérifié · 25 TEST · bloc ')+(i+1)+
          t(' · Transaction ID ',' · Identifiant de transaction ')+txid+
          t(' · Settlement digest ',' · Empreinte du règlement ')+digest
      }
    }
    return found
  }""")
    edit("  function display(s) {", "  function display(s,h=history) {")
    edit("    account.textContent=identity.account",
         """    grantReceipt.textContent=s.owner ? registration(h) : ''
    registered=!!s.owner
    account.textContent=identity.account""")
    edit("[backup,account,review,result]","[backup,account,grantReceipt,review,result]")
    # Publish only after verifyReturn accepts the whole receipt set.
    edit("    const v=await verifyReturn(", """    let verifiedHistory=null
    const v=await verifyReturn(""")
    edit("      return proof", """      verifiedHistory=h
      return proof""")
    edit("    result.textContent=v.proofs.map", """    requireThat(verifiedHistory && verifiedHistory.origin===v.origin)
    if(identity) display(certifiedState(verifiedHistory,profile.pins,identity.account),verifiedHistory)
    history=verifiedHistory
    block.textContent=words.found+history.rows.length+' · '+new URL(v.origin).host
    result.textContent=v.proofs.map""")
    edit("add(get,'p',words.grant)", "const grantHelp=add(get,'p',words.grant)")
    edit("grant.disabled=prepare.disabled=!identity || uncertain", """prepare.disabled=!history || !identity || uncertain
    let held=true
    if(identity){
      try {held=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null}
      catch {held=true}
    }
    grant.disabled=!history || !identity || uncertain || registered || held || !validId(code.value.toLowerCase())
    grantHelp.textContent=!identity ? words.grant : registered ? t('Registered.','Inscription confirmée.') : held ?
      t('Refresh certified blocks. Do not request again.','Actualisez les blocs certifiés. Ne refaites pas la demande.') :
      t('Re-enter the same local code above to authorize your request.','Saisissez de nouveau le même code local ci-dessus pour autoriser la demande.')
    if (identity && !registered && held && note.textContent===words.grant)
      note.textContent=grantHelp.textContent""")
    edit("function clearWallet() {", "code.oninput=buttons\n  function clearWallet() {\n    registered=false")
    return ui


# Offline entry point. Keep both exact historical pins.
if __name__ == "__main__":
    js=pinned("verify.js","da28710edd5691895cb9f8c824a5339e1cc7726e89cf297735268ccd8a17163a")
    ui=pinned("entrance.mjs","528c85d7b8fa4f891f7040ed5010ae9f9d11a912b444f22b82c2459672867c61")
    js=revise_reader(js)
    ui=revise_entrance(ui)
    for name,src in [("review-verify.js",js),("review-entrance.mjs",ui)]:
        with open(name,"x") as out:
            out.write(src)
