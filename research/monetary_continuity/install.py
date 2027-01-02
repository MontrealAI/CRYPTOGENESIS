"""Specialize a temporary TEST installation only. All edits fail on source drift."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
mode = sys.argv[2]
if mode not in {"public", "private"} or root.name != "site" or not root.is_absolute():
    raise ValueError("expected a fresh installation")
app = root / "cryptogenesis"


def edit(file, old, new):
    path = app / (file + ".py")
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError((file, old, source.count(old)))
    path.write_text(source.replace(old, new))


r = "opening_restoration"
prior = "r311" if mode == "private" else "r31"
edit(r, f"sovereign.{prior}.isolated.test.1", f"sovereign.r311.money.{mode}.test.1")
edit(r, 'LOSS = "credential-loss"', '''LOSS = "credential-loss"
SLOTS = ("governors", "governors1", "governors2", "reviewers")


def appointment(c, spec):
    done = c["repaired"]
    require(len(done) < len(SLOTS) and done == list(SLOTS[:len(done)]), "ordered restoration only")
    slot = SLOTS[len(done)]
    role = "reviewers" if slot == "reviewers" else "governors"
    empty = c["absent_reviewers" if role == "reviewers" else "vacancies"]
    require(len(empty) >= 2, "quorum already restored")
    old = next(n for n in spec["order"][role] if n in empty)
    return slot, role, old, spec["reserves"][slot]
''')
edit(r, '_object(r["reserves"], set(BODIES))', '_object(r["reserves"], set(SLOTS))')
edit(r, '        _object(r["reserves"][role], {"name", "policy"})',
     '    for slot in SLOTS:\n        _object(r["reserves"][slot], {"name", "policy"})')
edit(r, 'for role in BODIES:\n        rec =', 'for role in SLOTS:\n        rec =')
edit(r, '_object(proof["reserve"], set(BODIES))\n        for role in BODIES:',
     '_object(proof["reserve"], set(SLOTS))\n        for role in SLOTS:')
edit(r, 'require(len(lost) == 2 and', 'require(len(lost) == (4 if role == "governors" else 2) and')
edit(r, '''    role = BODIES[len(c["repaired"])]
    old = next(n for n in r["order"][role] if n in losses[role])
    rec = r["reserves"][role]''', '    slot, role, old, rec = appointment(c, r)')
edit(r, 'c["repaired"].append(role)', 'c["repaired"].append(slot)')
edit(r, '    fc._evidence(p["notification"])', '''    notice_pair = _object(p["notification"], {"publication", "delivery"})
    for receipt in notice_pair.values():
        fc._evidence(receipt)
    require(notice_pair["publication"] != notice_pair["delivery"], "separate notice receipts")''')
edit(r, '    if role == "governors":', '''    require(case["review"]["final"] is not None, "await appeal disposition")
    if role == "governors":''')
edit("panel_recovery_test", '"spare_governors", "spare_reviewers"',
     '"spare_governors", "spare_governors1", "spare_governors2", "spare_reviewers"')
edit("founder_authority", 'len(c["repaired"]) < 2', 'len(c["repaired"]) < 4')

# The exact two-block custody permit also needs current independent reviewers.
# Active or recovery custody, incoming possession and G are still checked natively.
edit("founder_authority", '    elif decision in ROTATIONS:', '''    elif (decision == "authorize" and "opening_continuity" in genesis
          and "constitutional_test" in genesis and type(payload.get("action")) is dict
          and payload["action"].get("kind") in CUSTODY):
        from . import opening_restoration as opening, panel_recovery_test as panel
        c = authority[founder_continuity.FIELD]
        cfg = genesis["opening_continuity"]
        group = opening.reviewers(c, cfg["panel_recovery"]["review"]["authorities"])
        action = payload["action"]
        opening.require(action["kind"] in ("set_recovery", "recover")
                        and action["valid_until"] == payload.get("through_height") == height + 1
                        and not item["approvals"] and not c["dispute"]
                        and not set(item["proof"]).intersection(c.get("absent_reviewers", [])),
                        "one step custody scope and eligible review")
        opening.require(payload["evidence"] == digest("test-custody-review", [
            ledger.tip, action, authority["reserve_mandates"].get(action["actor"]), authority["generation"]]),
            "exact predecessor and current rights")
        panel._vote(ledger, state, group, item["proof"], item["body"], "custody-change")
        _decide(ledger, genesis, governance, authority, payload, height)
    elif decision in ROTATIONS:''')
# The additional reviewer, recovery and acceptance signatures use the same
# existing large envelope bound as panel appointments. No block limit changes.
edit("../qualification/live_admission", '("r31-finding",',
     '("authorize", "r31-finding",')
edit("../qualification/live_admission", '    if standard and kind == "admit_capability":',
     '''    if standard and kind in ("set_recovery", "recover"):
        limit = SOV_DYNAMIC_ROSTER_BODY_BYTES - 4096
    if standard and kind == "admit_capability":''')
(app / "monetary_guard.py").write_bytes(Path(__file__).with_name("monetary_guard.py").read_bytes())
edit("ledger", "            self._apply(candidate, item, height)", '''            money = "opening_continuity" in self._genesis and "constitutional_test" in self._genesis
            if money:
                from . import monetary_guard
                prior_keys = monetary_guard.key_ids(candidate)
            self._apply(candidate, item, height)
            if money:
                monetary_guard.reconcile(candidate, item["body"], height, prior_keys)''')
edit("ledger", '        proposed = set(policy["keys"].values())', '''        proposed = set(policy["keys"].values())
        if set(state.get("r31", {}).get("retired_credentials", [])).intersection(
                digest("retired-money-key", k) for k in proposed):
            raise LedgerError("retired TEST credential")''')
print("Installed disposable R3.11 monetary TEST", mode)
