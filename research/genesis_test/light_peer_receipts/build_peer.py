"""Construct a review-only renderer from the pinned lock candidate."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"light_preflight_lock"))
from build_lock import build as build_parent, names, need, read, sha

PARENT = "7b5140f703ed81efd647ce22f43b1b1073dcd8d2da9f2c8bf0ef44d8a6e100d3"


def build(source, destination):
    parent = destination/"parent"
    parent.mkdir(mode=0o700)
    need(build_parent(source, parent) == PARENT)
    record = json.loads(read(parent/"review.json", PARENT))
    root = destination/"overlay"
    shutil.copytree(parent/"overlay", root)
    target = root/"community_public_render.py"
    original = read(target, record["files"][target.name]).decode()
    edits = [
        ("  async function read() {", (HERE/"peer.js").read_text()+"  async function read() {"),
        ("        if (el===unlock) bindReservation()",
         "        if (el===unlock) { bindReservation(); followOpening() }"),
        ("    if (!validId(recorded) || latest.value!==recorded) {",
         "    activeNonce=nonce\n    if (!validId(recorded) || latest.value!==recorded) {"),
        ("    registered=false\n    draft=null",
         "    registered=false\n    slot=null\n    journalFault=false\n    draft=null"),
        ("  function buttons() {\n    checkAge()",
         "  function buttons() {\n    checkAge()\n    reconcileSlot()"),
        ("      requireThat(lock.name===key && lock.mode==='exclusive')",
         "      requireThat(lock.name===key && lock.mode==='exclusive')\n"
         "      requireThat(journalMatches() && slot.key===key && slot.value===null)"),
        ("        await bindings.grant(proof)",
         "        follow(0)\n        await bindings.grant(proof)"),
        ("    draft={kind:'pay',from:identity.account",
         "    requireThat(journalMatches() && slot.value===null && slot.nonce===s.owner.nonce)\n"
         "    display(s)\n    draft={kind:'pay',from:identity.account"),
        ("    activeNonce=intent.nonce",
         "    follow(intent.nonce,signed.id)\n    activeNonce=intent.nonce"),
        ("    await bindings.submit(signed.wire)",
         "    requireThat(journalMatches())\n    await bindings.submit(signed.wire)"),
        ("    if (activeId) {\n      uncertain=false",
         "    if (activeId) {\n      requireThat(journalMatches() && slot.value===activeId && slot.nonce===activeNonce)\n"
         "      follow(activeNonce+1)\n      uncertain=false"),
        ("  async function read() {", (HERE/"request.js").read_text()+"  async function read() {"),
        ("  function registration(h) {",
         "  const requestStatus=add(get,'p')\n  requestStatus.setAttribute('data-proof','request')\n"
         "  requestStatus.style.overflowWrap='anywhere'\n  function registration(h) {"),
        ("        watchHistory(h)", "        await indexRequests(h)\n        requireThat(current())\n        watchHistory(h)"),
        ("    if(identity) display(certifiedState(verifiedHistory,profile.pins,identity.account),verifiedHistory)",
         "    await indexRequests(verifiedHistory)\n    requireThat(current())\n"
         "    if(identity) display(certifiedState(verifiedHistory,profile.pins,identity.account),verifiedHistory)"),
        ("    reconcileSlot()\n    for (const item of controls)",
         "    reconcileSlot()\n    showRequest()\n    for (const item of controls)"),
        ("try {held=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null}",
         "try {held=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null || localStorage.getItem(requestKey())!==null}"),
        ("        const fresh=certifiedState(history,profile.pins,identity.account)",
         "        const reference=await requestDigest(proof)\n"
         "        requireThat(current() && localStorage.getItem(key)===null && localStorage.getItem(requestKey())===null)\n"
         "        const fresh=certifiedState(history,profile.pins,identity.account)"),
        ("        follow(0)\n        await bindings.grant(proof)",
         "        localStorage.setItem(requestKey(),reference)\n"
         "        requireThat(localStorage.getItem(requestKey())===reference && localStorage.getItem(key)==='hold' && current())\n"
         "        certifiedState(history,profile.pins,identity.account)\n"
         "        follow(0)\n        await bindings.grant(proof)"),
    ]
    anchor = "    return ui\n"
    need(original.count(anchor) == 1)
    extra = "".join(f"    edit({a!r},{b!r})\n" for a,b in edits)
    updated = original.replace(anchor, extra+anchor)
    compile(updated, str(target), "exec")
    target.write_text(updated)
    pins = {n:sha((root/n).read_bytes()) for n in sorted(names(root))}
    need(len(pins)==37 and set(pins)==set(record["files"]))
    need([n for n in pins if pins[n]!=record["files"][n]]==[target.name])
    for name,digest in pins.items():
        read(root/name,digest)
    raw = json.dumps(dict(scope="LIGHT-peer-receipts/1", signing=False, live=False,
                          parent=PARENT, files=pins),sort_keys=True,separators=(",",":")).encode()
    with (destination/"review.json").open("xb") as out:
        out.write(raw)
    return sha(raw)
