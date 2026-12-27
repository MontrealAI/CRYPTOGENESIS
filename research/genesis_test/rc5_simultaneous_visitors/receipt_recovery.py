"""Derive an inactive recovery renderer without changing the reviewed parent."""
from pathlib import Path
import json
import shutil

from build_display import build as build_display, names, need, read, sha

PARENT = "20fa71cf25d21c1f6c947029b5da18d9e45c9dc226fa580b3eb5dd388fbd017b"

# Lookup only. The existing receipt verifier still replays the selected ID.
# This branch runs after identifying the wallet, projecting its certified
# state and finding neither a current nor a previous local reservation.
LOOKUP = """        if (previous===null) {
          let reference=null
          for (const [height,seal] of history.payload.seals.entries()) {
            const row=history.rows[height]
            const txs=JSON.parse(seal).native_block.body.transactions
            for (const [pos,{body}] of txs.entries()) {
              if (body.kind!=='transfer' || body.actor!==id.account || body.nonce!==s.owner.nonce-1) continue
              requireThat(reference===null && body.chain_id===chain && row.ids.length===txs.length &&
                validId(row.ids[pos]) && validId(row.settlements[pos]))
              reference=row.ids[pos]
            }
          }
          if (reference!==null) {
            latest.value=reference
            note.textContent=t(
              'Found the latest outgoing payment ID in this wallet’s history. Verify the receipt before relying on it.',
              'L’identifiant du dernier paiement envoyé provient de l’historique du portefeuille. Vérifiez le reçu avant de vous y fier.')
          }
        } else if (validId(previous)) {"""


def build(source, destination):
    parent = destination/"display"
    parent.mkdir(mode=0o700)
    need(build_display(source, parent) == PARENT)
    record = json.loads(read(parent/"review.json", PARENT))
    need(record["signing"] is False and record["live"] is False)
    root = destination/"overlay"
    shutil.copytree(parent/"overlay", root)
    target = root/"community_public_render.py"
    original = read(target, record["files"][target.name]).decode()
    anchor = "    return ui\n"
    need(original.count(anchor) == 1)
    before = "        if (validId(previous)) {"
    updated = original.replace(anchor, f"    edit({before!r},{LOOKUP!r})\n"+anchor)
    compile(updated, str(target), "exec")
    target.write_text(updated)
    pins = {n:sha((root/n).read_bytes()) for n in sorted(names(root))}
    need(len(pins)==37 and set(pins)==set(record["files"]))
    need([n for n in pins if pins[n]!=record["files"][n]]==[target.name])
    for name,digest in pins.items():
        read(root/name,digest)
    raw = json.dumps(dict(scope="LIGHT-receipt-lookup/1", signing=False, live=False,
                          parent=PARENT, files=pins),sort_keys=True,separators=(",",":")).encode()
    with (destination/"review.json").open("xb") as out:
        out.write(raw)
    return sha(raw)
