"""Resolve authorized productive capability combinations at a certified head."""

from pathlib import Path

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import native_jobs, omega_assets, omega_meter


MAX_INDEX = 128


def _catalogue(ledger, catalogue, account):
    if type(catalogue) is not list or len(catalogue) > MAX_INDEX:
        raise LedgerError("select a bounded Ω Asset catalogue")
    views = {}
    for entry in catalogue:
        _object(entry, {"contract", "description"}, "catalogue entry")
        view = omega_assets.inspect(ledger, entry["contract"], entry["description"], account=account)
        if view["id"] in views:
            raise LedgerError("asset catalogue repeats a certified record")
        views[view["id"]] = view

    return views


def _resolve(views, artifact_root):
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

    return available, provides, statuses


def discover(ledger, catalogue, goal, account, *, artifact_root=None):
    """Return verified reachable assets and the blockers of every observed candidate."""
    goal = _identifier(goal, "productive capability objective")
    views = _catalogue(ledger, catalogue, account)
    available, provides, statuses = _resolve(views, artifact_root)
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
    result = {"goal": goal, "height": ledger.height, "root": ledger.state_commitment(), "account": account,
            "candidate_assets": provides.get(goal, []), "operating_dependencies": reachable,
            "blocked": blocked, "unobserved_goal": not (reachable or blocked)}
    if omega_meter.enabled(ledger.genesis["native_compute"]):
        by_contract = {view["contract"]: view for view in views.values()
                       if goal in view["description"].get("capabilities", [])}
        result["asset_records"] = [{"identity": view["id"], "contract": str(contract),
                                    "qualification": view["qualification"],
                                    "owner": view["owner_id"] == view["principal"]["id"],
                                    "operating_right": view["principal"]["can_operate"],
                                    "rights": view["principal"]["licence"]["rights"] if view["principal"]["licence_active"] else []}
                                   for contract, view in sorted(by_contract.items())]
        result["service_jobs"] = service_jobs(ledger, account, by_contract, available)
    return result


def quote_commitment(quote):
    return digest("sovereign-enrolled-licence-quote-v1", quote)


def _entry(view, statuses, dependencies):
    description, principal = view["description"], view["principal"]
    active = principal["licence_active"]
    quote = principal.get("paid_quote")
    return {
        "identity": view["id"], "contract": str(view["contract"]), "type": description["type"],
        "version": description["version"], "implementation": description["implementation"],
        "rights_commitment": description.get("rights"), "qualification": view["qualification"],
        "qualification_job": description.get("qualification", {}).get("job"),
        "ownership_revision": str(view["ownership_revision"]), "owner": view["owner_id"] == principal["id"],
        "operating_right": principal["can_operate"], "retired": view["retired"],
        "licence": {**principal["licence"], "expires": str(principal["licence"]["expires"])} if active else None,
        "quote": {"amount": str(quote["amount"]), "deadline": str(quote["deadline"]),
                  "commitment": quote_commitment(quote)} if quote else None,
        "capabilities": description.get("capabilities", []), "requirements": description.get("requirements", []),
        "predecessor": description.get("predecessor"), "dependencies": description.get("dependencies", []),
        "resolved": dependencies, "blockers": statuses,
    }


def portfolio(ledger, catalogue, account, *, artifact_root=None, after=0, contracts=None):
    """Page an operator-enrolled catalogue against one independently pinned native head."""
    after = _integer(after, label="portfolio contract cursor")
    views = _catalogue(ledger, catalogue, account)
    available, _, status = _resolve(views, artifact_root)
    by_contract = {view["contract"]: view for view in views.values()}
    if contracts is not None and (type(contracts) is not list or len(contracts) > MAX_INDEX):
        raise LedgerError("invalid portfolio contract scope")
    enrolled = {_integer(item, 1, label="enrolled contract") for item in contracts} if contracts is not None else by_contract
    remaining = sorted(key for key in by_contract if key > after and key in enrolled)
    selected = {key: by_contract[key] for key in remaining[:4]}
    services = service_jobs(ledger, account, selected, available)
    roles, amounts = {}, {"earned": 0, "paid": 0, "refunded": 0, "escrowed": 0}
    for service in services:
        job = ledger.state["compute"]["jobs"][service["id"]]
        roles[service["id"]] = [role for role in ("sponsor", "worker", "reviewer", "arbiter") if job[role] == account]
        if job["worker"] == account:
            amounts["earned"] += int(service["paid"])
        if job["sponsor"] == account:
            amounts["paid"] += int(service["paid"])
            amounts["refunded"] += int(service["refunded"])
            amounts["escrowed"] += int(service["escrow"])
    return {
        "schema": "sovereign.omega-portfolio.v1", "chain": ledger.chain_id,
        "height": str(ledger.height), "root": ledger.state_commitment(), "tip": ledger.tip,
        "account": account, "page_after": str(after), "next_after": str(remaining[3]) if len(remaining) > 4 else None,
        "assets": [_entry(view, status[view["id"]], available.get(view["id"])) for view in selected.values()],
        "services": [{**service, "roles": roles[service["id"]]} for service in services],
        "page_test_units": {key: str(value) for key, value in amounts.items()},
    }


def enrolled_asset(ledger, catalogue, account, contract):
    contract = _integer(contract, 1, label="portfolio contract")
    for view in _catalogue(ledger, catalogue, account).values():
        if view["contract"] == contract:
            return view
    raise LedgerError("asset has no enrolled description")


def service_jobs(ledger, account, catalogue, available):
    jobs = ledger.state["compute"]["jobs"]
    rows = []
    for identity, job in sorted(jobs.items()):
        meter = job.get("meter")
        if not meter or meter["contract"] not in catalogue or account not in (job["sponsor"], job["worker"], job["reviewer"], job["arbiter"]):
            continue
        if len(rows) == MAX_INDEX:
            raise LedgerError("select a more specific service catalogue")
        view = catalogue[meter["contract"]]
        paid = native_jobs.payable(job) if job["status"] == "settled" else 0
        eligible = (account == job["worker"] and view["id"] in available and job["status"] == "open"
                    and meter["start"] <= ledger.height + 1 <= meter["end"] and meter["used"] < meter["units"]
                    and native_jobs._predecessor(jobs, job) in (None, "settled"))
        rows.append({"id": identity, "contract": str(meter["contract"]), "phase": job["status"], "used": str(meter["used"]),
                     "escrow": str(job["escrow"]), "paid": str(paid), "refunded": str(job["amount"] - paid - job["escrow"]),
                     "operation_ready": eligible})
    return rows


def _available(folder, commitment):
    if folder is None:
        return False
    try:
        path = Path(folder) / (commitment.replace(":", "-") + ".artifact")
        return omega_assets.artifact_commitment(path) == commitment
    except (OSError, ValueError):
        return False
