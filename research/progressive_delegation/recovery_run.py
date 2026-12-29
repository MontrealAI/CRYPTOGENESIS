"""Disposable exercises for separate same-holder and account controls."""
from copy import deepcopy

from . import recovery as R


def check(valid, reason):
    if not valid:
        raise ValueError(reason)


def exercise_opening(t):
    _run(t, t.chain.state["pd"]["mode"])


def exercise(t):
    _run(t, "G")


def _run(t, mode):
    def pd():
        return t.chain.state["pd"]

    def request(action, **fields):
        data = dict(case=case, disputed=False, panels=panels, **fields)
        data["evidence"] = R.findings(case, t.chain.height + 1, action, data)
        return data

    before = t.chain.state
    check(before["pd"]["mode"] == mode, "unexpected exercise phase")
    case, lost = R.loss(before["pd"], t.chain.height + 1)
    panels = sorted(R.CERT[:3] + R.CONFIRM[:3]) if mode != "G" else []
    group = panels if mode != "G" else list(t.votes)
    checks = ["identity", "witness"] + list(t.reviews)
    findings = checks + group + ["steward"]
    event = request("incapacity")
    if mode != "G":
        short = sorted(R.CERT[:2] + R.CONFIRM)
        t.no("B two approvals in one panel despite six overall", "incapacity",
             dict(event, panels=short), checks + short + ["steward"])
        t.no("B disputed incapacity", "incapacity", dict(event, disputed=True), findings)
    else:
        t.no("G loss without event witness", "incapacity", event,
             [role for role in findings if role != "witness"])
    t.do("incapacity", event, findings)

    # Drop all usable references from this fixture's signer map before
    # soliciting replacement authority. This is not physical erasure proof.
    for name in ["founder", *lost]:
        del t.keys[name]
    check(not pd()["recovery"]["active"] and pd()["recovery"]["frozen"] == lost,
          "incorrect suspension scope")
    if mode == "G":
        t.check_frozen()

    def replace(name):
        office = name == "founder"
        action = "restore-office" if office else "restore-account"
        old = before["pd"]["roles"]["founder"] if office else before["accounts"][name]["policy"]
        new = t.new("proof", version=old["version"] + 1)
        signers = checks + group + ["proof"]
        data = request(action, policy=new, **({} if office else {"payer": name}))
        if office:
            t.no(mode + " rekey without proof of possession", action, data, checks + group)
            if mode != "G":
                t.no("B announced rekey with stale evidence", action,
                     dict(data, evidence=event["evidence"]), signers)
            else:
                t.no("G panels cannot restore after transition", action,
                     dict(data, panels=sorted(R.CERT[:3] + R.CONFIRM[:3])),
                     checks + list(R.CERT[:3] + R.CONFIRM[:3]) + ["proof"])
                t.no("G steward cannot recover as successor", action,
                     dict(data, successor="steward"), signers + ["steward"])
        else:
            if name != "personal":
                signers += ["founder", "operator"]
            t.no("G missing backup for " + name, action, data, signers)
            signers.append("backup-" + name)
            if name == "treasury":
                t.no("G incompatible reserve backup", action, data,
                     signers[:-1] + ["backup-frontier"])
            if name == "personal":
                duplicate = dict(old, version=new["version"])
                reason = t.no("G prior credential cannot be re-enrolled", action,
                              request(action, payer=name, policy=duplicate), signers)
                check(reason == "used or retired key", "expected obsolete credential refusal")
        t.do(action, data, signers)
        t.keys[name] = t.keys.pop("proof")
        updated = pd()["roles"]["founder"] if office else t.chain.state["accounts"][name]["policy"]
        check(updated == new, "wrong replacement")

    if mode == "G":
        # This separate owner's plan survives a disabled strategic office.
        replace("personal")
        check(not pd()["recovery"]["active"], "account rekey inadvertently restored office")
    replace("founder")
    for payer in lost:
        if payer != "personal":
            replace(payer)
    after = t.chain.state
    result = after["pd"]["recovery"]
    check(result["active"] and not result["frozen"], "recovery incomplete")
    for payer, row in before["accounts"].items():
        updated = after["accounts"][payer]
        check(dict(updated, policy=row["policy"]) == row, "account effects beyond credential")
        check((row["policy"] != updated["policy"]) == (payer in lost), "unexpected key change")
    expected = deepcopy(before["pd"])
    for claim in expected["claims"].values():
        if claim["status"] == "approved":
            order = claim["order"]
            claim["status"] = "void"
            expected["mandates"][order["id"]]["used"] -= order["amount"] + order["fee"]
    for field in ("claims", "queue", "mandates", "direction", "offices", "seats", "mode", "epoch"):
        check(expected[field] == after["pd"][field], "recovery changed " + field)
