"""Construct a review-only renderer from the pinned peer-receipts candidate."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"light_peer_receipts"))
from build_peer import build as build_parent, names, need, read, sha

PARENT = "d21dd9516fbb2d26327462aa057b58745d18e2d59680be01ffbe1190071c62fa"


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
        ("        watchHistory(h)\n",
         "        watchHistory(h)\n"
         "        if (identity) display(certifiedState(h,profile.pins,identity.account),h)\n"),
        ("    if (identity) display(certifiedState(h,profile.pins,identity.account))\n", ""),
        ("    requireThat(!s.owner && s.sponsorNonce>=2 && s.sponsorNonce<102)",
         """    if (s.owner) {
      note.textContent=t('Registration already verified. No request sent. Reopen this wallet to review a payment.',
                         'Inscription déjà vérifiée. Aucune demande envoyée. Rouvrez ce portefeuille pour examiner un paiement.')
      return
    }
    requireThat(s.sponsorNonce>=2 && s.sponsorNonce<102)"""),
        ("    requireThat(s.owner && samePolicy(s.owner.policy,identity.policy) && s.owner.balance>=Number(amount.value)+9)\n"
         "    requireThat(journalMatches() && slot.value===null && slot.nonce===s.owner.nonce)\n"
         "    display(s)\n",
         """    requireThat(s.owner && samePolicy(s.owner.policy,identity.policy))
    if (s.owner.balance<Number(amount.value)+9) {
      draft=null
      review.textContent=''
      note.textContent=t('Insufficient TEST for this amount and the 9 TEST fee.',
                         'Solde insuffisant pour ce montant et les frais de 9 TEST.')
      return
    }
    requireThat(journalMatches() && slot.value===null)
    if (slot.nonce!==s.owner.nonce) return changedAccount()
"""),
        ("  const send=button(pay,", """  function changedAccount() {
    draft=null
    review.textContent=''
    note.textContent=t('Account activity changed. Check your receipts and reopen this wallet before reviewing a payment.',
                       'Le compte a changé. Vérifiez vos reçus et rouvrez ce portefeuille avant d’examiner un paiement.')
  }
  const send=button(pay,"""),
        ("    const signed=await signOnce(await reauthenticate(),chain,{...intent,state},{",
         """    if (!state.owner || state.owner.nonce!==intent.nonce || state.owner.balance<intent.amount+intent.fee)
      return changedAccount()
    const signed=await signOnce(await reauthenticate(),chain,{...intent,state},{"""),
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
    raw = json.dumps(dict(scope="LIGHT-replay-display/1", signing=False, live=False,
                          parent=PARENT, files=pins),sort_keys=True,separators=(",",":")).encode()
    with (destination/"review.json").open("xb") as out:
        out.write(raw)
    return sha(raw)
