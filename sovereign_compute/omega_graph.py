"""Resolve authorized productive capability combinations at a certified head."""

from pathlib import Path

from cryptogenesis.ledger import LedgerError, _identifier, _object

from . import omega_assets


MAX_INDEX = 128


def discover(ledger, catalogue, goal, account, *, artifact_root=None):
    """Return verified reachable assets and the blockers of every observed candidate."""
    goal = _identifier(goal, "productive capability objective")
    if type(catalogue) is not list or len(catalogue) > MAX_INDEX:
        raise LedgerError("select a bounded Ω Asset catalogue")
    views = {}
    for entry in catalogue:
        _object(entry, {"contract", "description"}, "catalogue entry")
        view = omega_assets.inspect(ledger, entry["contract"], entry["description"], account=account)
        if view["id"] in views:
            raise LedgerError("asset catalogue repeats a certified record")
        views[view["id"]] = view

    artifacts = {}
    statuses = {}
    for identity, view in views.items():
        commitment = view["description"]["implementation"]
        if commitment not in artifacts:
            artifacts[commitment] = _available(artifact_root, commitment)
        status = []
        if not view["principal"]["can_operate"]:
            status.append("operating-right")
        if view["qualification"] != "exact-settled-job":
            status.append("qualified-evidence")
        if not artifacts[commitment]:
            status.append("artifact-availability")
        statuses[identity] = status

    available, provides = {}, {}
    while True:
        additions = []
        for identity, view in sorted(views.items()):
            if identity in available or statuses[identity]:
                continue
            description = view["description"]
            exact = description.get("dependencies", [])
            needs = description.get("requirements", [])
            if not all(item in available for item in exact) or not all(item in provides for item in needs):
                continue
            selected = sorted(set(exact) | {provides[item][0] for item in needs})
            additions.append((identity, view, selected))
        if not additions:
            break
        for identity, view, selected in additions:
            available[identity] = selected
            for capability in view["description"].get("capabilities", []):
                provides.setdefault(capability, []).append(identity)

    blocked = []
    for identity, view in sorted(views.items()):
        about = view["description"]
        if goal not in about.get("capabilities", []) or identity in available:
            continue
        blocked.append({"asset": identity, "controls": statuses[identity],
                        "dependencies": [x for x in about.get("dependencies", []) if x not in available],
                        "missing_means": [x for x in about.get("requirements", []) if x not in provides]})
    reachable = []
    wanted = list(provides.get(goal, []))
    selected = set()
    while wanted:
        item = wanted.pop()
        if item not in selected:
            selected.add(item)
            wanted.extend(available[item])
    for identity in available:
        if identity in selected:
            reachable.append({"asset": identity, "contract": views[identity]["contract"], "requires": available[identity]})
    return {"goal": goal, "height": ledger.height, "root": ledger.state_commitment(), "account": account,
            "candidate_assets": provides.get(goal, []), "operating_dependencies": reachable,
            "blocked": blocked, "unobserved_goal": not (reachable or blocked)}


def _available(folder, commitment):
    if folder is None:
        return False
    try:
        path = Path(folder) / (commitment.replace(":", "-") + ".artifact")
        return omega_assets.artifact_commitment(path) == commitment
    except (OSError, ValueError):
        return False
