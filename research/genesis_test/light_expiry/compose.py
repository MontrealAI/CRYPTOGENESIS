"""Offline review build only. Preserve the pinned baseline and all reader checks."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"light_grant_match"))
from assemble import assemble, need, names, read, sha

PARENT = "5692cf2258d175649b248610e083e076b4ce279de32cbb5171a3a36860711607"


def build(parent,work):
    dest = work/"overlay"
    need(assemble(parent,dest)==PARENT)
    target = dest/"community_public_render.py"
    original = target.read_text()
    edits = [
        ("  async function read() {",(HERE/"expiry.js").read_text()+"  async function read() {"),
        ("        history=h\n","        watchHistory(h)\n"),
        ("    history=verifiedHistory\n","    watchHistory(verifiedHistory)\n"),
        ("    history=null\n    block.textContent=''\n    throw Error('Unknown')",
         "    invalidate(expired)\n    throw Error('Unknown')"),
        ("      if (busy || el.disabled) return","      checkAge()\n      buttons()\n      if (busy || el.disabled) return"),
        ("  function buttons() {","  function buttons() {\n    checkAge()"),
        ("    send.disabled=!draft || uncertain", """    send.disabled=!history || !draft || uncertain
    to.disabled=amount.disabled=!history || uncertain
    if(!history) grantHelp.textContent=expired ? staleMessage() : words.waiting
    if(expired) note.textContent=staleMessage()+(uncertain ? ' '+words.pending : '')"""),
        ("    pageEpoch++","    pageEpoch++\n    disarm()\n    expired=false")
    ]
    anchor = "    return ui\n"
    need(original.count(anchor)==1)
    additions = "".join("    edit("+repr(a)+","+repr(b)+")\n" for a,b in edits)
    updated = original.replace(anchor,additions+anchor)
    compile(updated,str(target),"exec")
    target.write_text(updated)
    inventory = {name:sha((dest/name).read_bytes()) for name in sorted(names(dest))}
    need(len(inventory)==37)
    manifest = dict(scope="LIGHT-expiry-review/1",signing=False,live=False,parent=PARENT,files=inventory)
    raw = json.dumps(manifest,sort_keys=True,separators=(",",":")).encode()
    with (work/"inactive.json").open("xb") as out:
        out.write(raw)
    for name,digest in inventory.items():
        read(dest/name,digest)
    return sha(raw)
