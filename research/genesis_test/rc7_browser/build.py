"""Derive the LIGHT TEST renderer from the reviewed simultaneous-visitor build."""
from pathlib import Path
import json
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / name) for name in ("rc5_simultaneous_visitors", "light_replay_display")]
from receipt_recovery import build as previous, names, need, read, sha

PARENT = "577594b871e18d67d7ac1231576a5564079c04d255d1afe93a118d4a1ba0164e"
BEFORE = "f026d464c71a91fc719595f798e6b3ff8ca7f75cb4ec9369c84c6a71f12fe1c8"


def build(source, destination):
    parent = destination / "previous"
    parent.mkdir(mode=0o700)
    need(previous(source, parent) == PARENT)
    record = json.loads(read(parent / "review.json", PARENT))
    need(record["signing"] is False and record["live"] is False)
    root = destination / "overlay"
    shutil.copytree(parent / "overlay", root)
    target = root / "community_public_render.py"
    original = read(target, record["files"][target.name]).decode()
    vault = (HERE / "vault.mjs").read_text(encoding="utf-8")
    controls = (HERE / "controls.js").read_text(encoding="utf-8")
    # Only the locally pinned code changes. Keep all reader, profile, floor,
    # signatures, runtime, journal, timeout and host checks in the original.
    edits = [
        ("    const id=await inWorker(take(),chain,{kind:'identify'})",
         "    await openIdentity(take())\n  })\n  async function openIdentity(secret) {\n"
         "    const id=await inWorker(secret,chain,{kind:'identify'})"),
        ("  })\n  const grantHelp=", "  }\n  const grantHelp="),
        ("    result.textContent=''\n    const ids=", "    await verifySelected()\n  })\n"
         "  async function verifySelected() {\n    result.textContent=''\n    const ids="),
        ("  })\n  add(introduce,'p',words.closed)", "  }\n  add(introduce,'p',words.closed)\n"+controls),
        ("  function clearWallet() {", "  function clearWallet() {\n    wipeBackup()\n    viewing=false"),
        ("  function invalidate(expiry) {", "  function invalidate(expiry) {\n    wipeBackup()"),
        ("    if (!armed || busy) return", "    if (!armed || busy) return\n    if(!draft) review.textContent=''"),
        ("  }\n  code.oninput=buttons", """    if(!registered) prepare.disabled=true
    if (!navigator.locks?.request) grant.disabled=prepare.disabled=send.disabled=true
    backupButtons()
  }
  code.oninput=buttons"""),
        ("    requireThat(armed && identity && !uncertain)",
         "    requireThat(armed && !viewing && identity && !uncertain)"),
        ("    requireThat(armed && identity && !uncertain && (namedRecipient",
         "    requireThat(armed && !viewing && identity && !uncertain && (namedRecipient"),
        ("    requireThat(armed && draft && !uncertain", "    requireThat(armed && !viewing && draft && !uncertain"),
        ("    note.textContent=t('Re-enter your local code, then sign once.'",
         """    review.textContent+=t(' · Balance after payment ',' · Solde après paiement ')+
      (s.owner.balance-draft.amount-draft.fee)+' TEST'
    note.textContent=t('Re-enter your local code, then sign once.'"""),
        ("  buttons()\n}\n", "  buttons()\n  if(enabled) find.click()\n}\n"),
    ]
    anchor = "    return ui\n"
    need(original.count(anchor) == 1)
    extension = f"    check(sha(ui.encode())=={BEFORE!r})\n"
    extension += "".join(f"    edit({a!r},{b!r})\n" for a, b in edits)
    updated = original.replace(anchor, extension + f"    return ui+{vault!r}\n")
    compile(updated, str(target), "exec")
    target.write_bytes(updated.encode())
    pins = {name: sha((root/name).read_bytes()) for name in sorted(names(root))}
    need(len(pins) == 37 and set(pins) == set(record["files"]))
    need([name for name in pins if pins[name] != record["files"][name]] == [target.name])
    for name, digest in pins.items():
        read(root/name, digest)
    raw = json.dumps(dict(scope="LIGHT-TEST-wallet-backup/1", signing=False, live=False,
                          parent=PARENT, files=pins), sort_keys=True, separators=(",", ":")).encode()
    with (destination / "review.json").open("xb") as out:
        out.write(raw)
    return sha(raw)


if __name__ == "__main__":
    source, destination = map(Path, sys.argv[1:])
    destination.mkdir(mode=0o700)
    print(build(source.resolve(strict=True), destination.resolve(strict=True)))
