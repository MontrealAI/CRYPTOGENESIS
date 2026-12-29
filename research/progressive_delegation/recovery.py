"""Narrow D4/D5 same-holder exercise for the isolated delegation ledger.

The initial instrument and signatures enroll the routes below. A corroborated
temporary incapacity AND loss of credentials are separate stipulated findings
in this fixture. One does not imply the other. Only the uncontested route is
implemented. A steward has no payment permission. The role-specific signatures
bind the case to the current certified predecessor. The fixture commitments do
not prove external identity, time, capacity, independence or legal authority.
"""
from copy import deepcopy

from cryptogenesis import codec, ledger as L

PAYERS = ("frontier", "security", "ecosystem", "treasury", "personal")
CERT = tuple(f"cert{i}" for i in range(1, 5))
CONFIRM = tuple(f"confirm{i}" for i in range(1, 5))
ROLES = FOUNDERS = (("witness", "steward", "identity")
                    + tuple("backup-" + name for name in PAYERS) + CERT + CONFIRM)
ACTIONS = {"incapacity", "restore-office", "restore-account"}

# This private designation admits one event per phase. Sixteen certified
# heights are an exercise window for the return, never a waiting period.
WINDOW = 16


def initial():
    return dict(active=True, frozen=[], case=None, until=0, used=[])


def need(condition, reason):
    if not condition:
        raise L.LedgerError(reason)


def loss(pd, height):
    # Pre-G the credential loss concerns the office alone. The second
    # event after G additionally covers all five active payer credentials.
    affected = list(PAYERS) if pd["mode"] == "G" else []
    return codec.digest("pd-loss", [pd["mode"], height, pd["roles"]["founder"], affected]), affected


def findings(case, height, action, data):
    """Synthetic finding, separately attested by identity, witness and review."""
    return codec.digest("pd-findings", [case, height, action, data.get("payer"), data.get("policy")])


def confirmations(mode, panels):
    need(mode in {"B", "hold", "G"}, "no admitted recovery phase")
    if mode == "G":
        need(panels == [], "only current Governors may confirm after transition")
        return set()
    need(type(panels) is list and all(type(p) is str for p in panels)
         and panels == sorted(set(panels)), "distinct ordered panel signers")
    members = set(panels)
    need(members <= set(CERT + CONFIRM) and all(
        3 * len(members.intersection(body)) > 2 * len(body) for body in (CERT, CONFIRM)
    ), "both pre-enrolled panels required separately")
    return members


def apply(state, action, data, height, authorize, fresh):
    """Consume one decision on a candidate state. No balance or claim is touched."""
    pd = state["pd"]
    record, mode = pd["recovery"], pd["mode"]
    need(action in ACTIONS, "unknown recovery act")
    fields = {"case", "evidence", "disputed", "panels"}
    if action != "incapacity":
        fields.add("policy")
    if action == "restore-account":
        fields.add("payer")
    L._object(data, fields, "recovery record")
    need(data["disputed"] is False, "disputed relief needs separate disposition")
    required = {"identity", "witness"} | confirmations(mode, data["panels"])
    if action == "incapacity":
        need(record["active"] and not record["frozen"] and ("G" if mode == "G" else "B") not in record["used"],
             "pending case or designation already consumed")
        case, affected = loss(pd, height)
        required.add("steward")
    else:
        case = record["case"]
        need(case is not None, "no established loss")
    need(data["case"] == case and data["evidence"] == findings(case, height, action, data),
         "stale case or finding")

    if action == "incapacity":
        # No Founder or account key can authorize its own loss finding.
        authorize(required, review=True, governors=(mode == "G"))
        record.update(active=False, frozen=affected, case=case, until=height + WINDOW)
        record["used"].append("G" if mode == "G" else "B")
        return

    if action == "restore-office":
        need(not record["active"] and height <= record["until"], "D4 return unavailable")
        target, slot = pd["roles"], "founder"
    else:
        payer = data["payer"]
        need(mode == "G" and payer in record["frozen"], "no pending account loss")
        # The personal owner's independent plan asks for corroboration from
        # G and R. The strategic office confers no right over that account.
        required.add("backup-" + payer)
        if payer != "personal":
            need(record["active"], "institutional direction unavailable")
            required.update(("founder", "operator"))
        target, slot = state["accounts"][payer], "policy"

    old, new = target[slot], data["policy"]
    fresh(new, old["version"] + 1)
    need(new["threshold"] >= old["threshold"], "reduced recovery threshold")
    # Use current G even when the office case opened before constitution.
    authorize(required | {"proof"}, review=True, governors=(mode == "G"), extra={"proof": new})
    target[slot] = deepcopy(new)
    if action == "restore-office":
        record["active"] = True
    else:
        record["frozen"].remove(payer)
