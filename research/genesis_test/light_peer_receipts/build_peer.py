"""Construct a review-only renderer from the pinned lock candidate."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"light_preflight_lock"))
from build_lock import build as build_parent, names, need, read, sha

PARENT = "283f77d7eb11c7695e6acc836959af07a88d7201cb0205ac5e418827a2d3be31"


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
