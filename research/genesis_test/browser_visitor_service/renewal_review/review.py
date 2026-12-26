"""Offline only. Read the two pinned Dec 25 public files, emit review copies."""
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

js=pinned("verify.js","da28710edd5691895cb9f8c824a5339e1cc7726e89cf297735268ccd8a17163a")
ui=pinned("entrance.mjs","528c85d7b8fa4f891f7040ed5010ae9f9d11a912b444f22b82c2459672867c61")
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
function floor(chunks){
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
  verifiedFloors.set(chunks,rows.map((row,i)=>{
    const stmt=JSON.parse(payload.checkpoints[i]).statement
    need(stmt.height===i+1 && stmt.block_id===row.receipt.block_hash &&
      Number.isSafeInteger(stmt.issued_at) && stmt.issued_at>0)
    return {version:2,height:i+1,link:chunks[i].link,tip:stmt.block_id,issued:stmt.issued_at}
  }))
  floor(chunks)""")
js=edit(js,"JSON.stringify({height:chunks.length,link:end.cid})","JSON.stringify(verifiedFloors.get(chunks).at(-1))")
ui=edit(ui,"function display(s) {","let registered=false\n  function display(s) {\n    registered=!!s.owner")
ui=edit(ui,"add(get,'p',words.grant)","const grantHelp=add(get,'p',words.grant)")
ui=edit(ui,"grant.disabled=prepare.disabled=!identity || uncertain","""prepare.disabled=!identity || uncertain
    let held=true
    if(identity){
      try {held=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null}
      catch {held=true}
    }
    grant.disabled=!identity || uncertain || registered || held || !validId(code.value.toLowerCase())
    grantHelp.textContent=!identity ? words.grant : registered ? t('Registered.','Inscription confirmée.') : held ?
      t('Refresh certified blocks. Do not request again.','Actualisez les blocs certifiés. Ne refaites pas la demande.') :
      t('Re-enter the same local code above to authorize your request.','Saisissez de nouveau le même code local ci-dessus pour autoriser la demande.')""")
ui=edit(ui,"function clearWallet() {","code.oninput=buttons\n  function clearWallet() {\n    registered=false")
for name,src in [("review-verify.js",js),("review-entrance.mjs",ui)]:
    with open(name,"x") as out:
        out.write(src)
