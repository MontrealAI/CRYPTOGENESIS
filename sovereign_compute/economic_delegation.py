"""Narrow native authority to commission a Job, submit work or operate a named licensed asset."""

from base64 import b32encode
from copy import deepcopy
from hashlib import sha256

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from . import native_jobs, omega_assets, omega_commerce, omega_protocol, service_order

FIELD = "economic_delegation"
PROFILE = "sov-test-economic-mandate-v1"
GRANT, ACT, REVOKE = "economic_grant", "economic_act", "economic_revoke"
ACTIONS = {GRANT, ACT, REVOKE}
PREFIX = "ed."
KINDS = {"hire", "submit", "operate"}


def configure(genesis):
    if (genesis.get(FIELD) != PROFILE or "financial_authority" in genesis or "monetary_constitution" not in genesis
            or not omega_commerce.enabled(genesis.get("native_compute", {}))):
        raise LedgerError("economic delegation requires a valueless monetary constitution and native commerce")


def grant_id(chain_id, owner, reference):
    _identifier(owner)
    _identifier(reference)
    raw = sha256(canonical([PROFILE, chain_id, owner, reference])).digest()
    return PREFIX + b32encode(raw).decode("ascii").rstrip("=").lower()


def _protected(ledger, state):
    from cryptogenesis.monetary_constitution import monetary_identities
    genesis = ledger._genesis
    return (monetary_identities(genesis) | set(state["validators"]) | set(state["governors"])
            | set(state.get("validator_payees", {}).values()) | {genesis["native_fees"]["collector"],
                genesis.get("contribution_pool", {}).get("account")})


def _named(values):
    if (type(values) is not list or not 1 <= len(values) <= 16 or any(type(v) is not str for v in values)
            or sorted(set(values)) != values):
        raise LedgerError("mandate requires a sorted list of distinct eligible identities")
    for value in values:
        _identifier(value)


def _scope(scope):
    from . import native
    scope = _object(scope, label="economic mandate scope")
    kind = scope.get("kind")
    if kind == "hire":
        _object(scope, {"kind", "jobs", "spec", "input_commitment", "service", "providers", "reviewer", "arbiter", "until"})
        _named(scope["providers"])
        for field in ("service", "reviewer", "arbiter"):
            _identifier(scope[field])
        native.commitment(scope["input_commitment"])
        _integer(scope["until"], 1)
    elif kind == "submit":
        _object(scope, {"kind", "jobs", "spec"})
    elif kind == "operate":
        fields = {"kind", "contract", "code", "epoch", "asset", "revision", "capability"}
        if "work_root" in scope:
            native.commitment(scope["work_root"])
            fields.add("work_root")
        _object(scope, fields)
        for field in ("contract", "epoch", "revision", "capability"):
            _integer(scope[field], 1, label=field)
        for field in ("code", "asset"):
            native.commitment(scope[field])
        return kind
    else:
        raise LedgerError("mandate is outside permitted economic operations")
    _named(scope["jobs"])
    native.commitment(scope["spec"])
    return kind


def _check_parties(ledger, state, owner, agent):
    if ({owner, agent} & _protected(ledger, state) or owner not in state["accounts"] or agent not in state["accounts"]
            or owner == agent):
        raise LedgerError("owner and delegate must be distinct ordinary accounts")
    domains = ledger._genesis["omega_reserve"]["affiliations"]
    if owner in domains and domains[owner] == domains.get(agent):
        raise LedgerError("owner and delegate share a registered administrative domain")


def _asset(state, scope, owner, height):
    from . import native
    compute = state["compute"]
    record = native._target(compute["contracts"], scope["contract"], scope["code"], scope["epoch"],
                            address_limit=native.storage_contract_limit(compute))
    view = omega_assets._view(record, height, state["accounts"][owner]["compute_id"])
    if (omega_protocol.descriptor(record["module"]) != scope["asset"] or not view["principal"]["can_operate"]
            or view["ownership_revision"] != scope["revision"] or record["words"].get(omega_commerce.INVALIDATED_WORD)):
        raise LedgerError("current sealed asset or owner's operating licence differs from the mandate")
    return view


def _confirm(ledger, data):
    if data.get("parent") != ledger.tip or data.get("root") != ledger.state_commitment():
        raise LedgerError("economic instruction must bind the exact verified parent and state root")


def _enroll(ledger, state, owner, data, fee, height):
    from . import native
    fields = {"grant", "reference", "parent", "root", "agent", "scope", "per_use", "limit", "expires", "max_uses", "stage_size", "stage_limit"}
    if isinstance(data.get("scope"), dict) and data["scope"].get("kind") == "operate":
        fields.add("description")
    _object(data, fields)
    _confirm(ledger, data)
    name = grant_id(ledger.chain_id, owner, data["reference"])
    agent = _identifier(data["agent"])
    _check_parties(ledger, state, owner, agent)
    scope = data["scope"]
    kind = _scope(scope)
    if kind == "hire":
        actors = {owner, agent, scope["reviewer"], scope["arbiter"]}
        excluded = _protected(ledger, state)
        # Global evidence reviewers may serve as a named Job reviewer. Custodians cannot be paid suppliers.
        domains = ledger._genesis["omega_reserve"]["affiliations"]
        identifiers = [owner, agent, scope["reviewer"], scope["arbiter"], *scope["providers"]]
        known = [domains[name] for name in identifiers if name in domains]
        if (len(known) != len(set(known)) or len(actors) != 4 or set(scope["providers"]) & (actors | excluded)
                or not (set(scope["providers"]) | actors) <= state["accounts"].keys()):
            raise LedgerError("procurement needs independently named suppliers, reviewer and arbiter")
    if kind == "operate":
        document = data["description"]
        if (omega_assets.metadata_commitment(document) != scope["asset"]
                or scope["capability"] > len(document.get("capabilities", []))):
            raise LedgerError("operating authority requires a capability declared in the sealed asset description")
        _asset(state, scope, owner, height)
    book = state["compute"]["grants"]
    if data["grant"] != name or name in book or ("storage" not in state["compute"] and len(book) >= native.MAX_GRANTS):
        raise LedgerError("invalid or previously registered economic mandate")
    limit = _integer(data["limit"], 1, label="combined spending ceiling")
    # Both the owner's origination fee and a reserved ordinary-price owner revocation are inside this ceiling.
    if limit < 2 * fee:
        raise LedgerError("budget does not cover mandate enrollment and revocation")
    _integer(data["per_use"], 1, limit, "per-use combined ceiling")
    from .agent import LIMIT
    _integer(data["stage_size"], 1, LIMIT, "execution stage length")
    _integer(data["stage_limit"], 1, limit, "stage spending ceiling")
    _integer(data["max_uses"], 1, label="mission stopping count")
    _integer(data["expires"], height+1, label="mandate expiry")
    policy = state["accounts"]
    book[name] = {"type": PROFILE, "reference": data["reference"], "owner": owner, "agent": agent,
                "owner_version": policy[owner]["policy"]["version"], "agent_version": policy[agent]["policy"]["version"],
                "scope": deepcopy(scope), "work_cursor": scope.get("work_root"), "per_use": data["per_use"], "limit": limit, "expires": data["expires"],
                "stage_size": data["stage_size"], "stage_limit": data["stage_limit"], "stage_spent": 0,
                "max_uses": data["max_uses"], "spent": fee, "revocation_fee": fee, "uses": 0, "revoked": False,
                "trail": digest("sov-economic-grant-origin-v1", [ledger.chain_id, name, data])}


def _live(ledger, state, identity, agent, height):
    record = state["compute"]["grants"].get(_identifier(identity), {})
    if (record.get("type") != PROFILE or agent != record.get("agent") or record["revoked"]
            or height > record["expires"] or record["uses"] >= record["max_uses"]):
        raise LedgerError("economic mandate is unavailable, expired, revoked or complete")
    _check_parties(ledger, state, record["owner"], agent)
    for role in ("owner", "agent"):
        if state["accounts"][record[role]]["policy"]["version"] != record[role + "_version"]:
            raise LedgerError("economic authority expired after credential change")
    return record


def _hire(ledger, state, rec, request, height):
    _object(request, {"quote"}, "qualified procurement")
    offer = service_order.validate_offer(ledger, request["quote"], rec["owner"])
    scope = rec["scope"]
    if (offer["job"] not in scope["jobs"] or offer["provider"] not in scope["providers"]
            or any(offer[k] != scope[k] for k in ("service", "spec", "input_commitment"))
            or not height+3 <= offer["expires"] <= scope["until"]):
        raise LedgerError("supplier offer is outside the signed owner mandate")
    terms = {"job": offer["job"], "worker": offer["provider"], "reviewer": scope["reviewer"], "arbiter": scope["arbiter"],
             "spec": offer["spec"], "amount": offer["amount"], "expires": offer["expires"]}
    return terms


def _act(ledger, state, agent, data, fee, height):
    from . import native
    _object(data, {"grant", "parent", "root", "kind", "next_use", "trail", "request"})
    _confirm(ledger, data)
    rec = _live(ledger, state, data["grant"], agent, height)
    scope, owner = rec["scope"], rec["owner"]
    if (_integer(data["next_use"], 1) != rec["uses"] + 1 or data["trail"] != rec["trail"] or data["kind"] != scope["kind"]):
        raise LedgerError("delegate must sign the expected mandate step, history and operation")
    request = _object(data["request"], label="delegated operation")
    terms = _hire(ledger, state, rec, request, height) if scope["kind"] == "hire" else None
    principal = terms["amount"] if terms else 0
    exposure = fee + principal
    stage_spent = rec["stage_spent"] if rec["uses"] % rec["stage_size"] else 0
    if stage_spent + exposure > rec["stage_limit"]:
        raise LedgerError("operation exceeds the current signed stage spending ceiling")
    if exposure > rec["per_use"] or rec["spent"] + rec["revocation_fee"] + exposure > rec["limit"]:
        raise LedgerError("commissioned amount and actor fee exceed the signed spending budget")
    result, used, events = 0, 0, []
    if terms:
        native_jobs._commission(state, owner, terms["job"], terms, height)
    elif scope["kind"] == "submit":
        _object(request, {"job", "evidence"}, "delegated delivery")
        if request["job"] not in scope["jobs"]:
            raise LedgerError("delegated delivery is outside named Jobs")
        record = state["compute"]["jobs"].get(request["job"], {})
        conflicting = {record.get("reviewer"), record.get("sponsor"), record.get("arbiter")}
        domains = ledger._genesis["omega_reserve"]["affiliations"]
        affiliated = agent in domains and any(domains.get(who) == domains[agent] for who in conflicting)
        if not record or record.get("spec") != scope["spec"] or agent in conflicting or affiliated:
            raise LedgerError("delivery requires an enrolled Job with independent decision roles")
        pool = ledger._genesis.get("contribution_pool", {}).get("account")
        from cryptogenesis import frontier_institution
        if frontier_institution.FIELD in ledger._genesis and frontier_institution.is_job(request["job"]):
            frontier_institution.permits_submission(ledger, state, request["job"])
        elif record.get("sponsor") == pool:
            raise LedgerError("legacy funded Job requires its parent-bound acceptance")
        native_jobs.apply(state, owner, "job_submit", {**request, "spec": scope["spec"]}, height, None)
    else:
        from .runtime import ExecutionFailure
        if "work_root" in scope:
            _object(request, {"sequence", "input", "output", "remaining"}, "licensed work result")
            for field in ("input", "output", "remaining"):
                native.commitment(request[field])
            if (digest("sov-mission-input-v1", [request["input"], request["remaining"]]) != rec["work_cursor"]
                    or (request["remaining"] == work_end()) != (rec["uses"] + 1 == rec["max_uses"])):
                raise LedgerError("operation does not continue the ordered owner-authorized work inputs")
            rec["work_cursor"] = request["remaining"]
        else:
            _object(request, {"sequence"}, "delegated operation sequence")
        view = _asset(state, scope, owner, height)
        sequence = _integer(request["sequence"], 1)
        if sequence != view["principal"]["operation_sequence"] + 1:
            raise LedgerError("asset operation sequence differs")
        try:
            result, used, events = native._run(ledger, state, owner, "invoke",
                       {"contract": scope["contract"], "code": scope["code"], "epoch": scope["epoch"], "value": 0,
                        "dependencies": {}, "call": {"operation": 6, "args": [sequence, scope["capability"], 0],
                                                    "fuel": omega_assets.FUEL}}, height)
        except ExecutionFailure as exc:
            raise LedgerError("licensed asset refused delegated operation") from exc
    rec["uses"] += 1
    rec["spent"] += exposure
    rec["stage_spent"] = stage_spent + exposure
    rec["trail"] = digest("sov-economic-grant-step-v1", [rec["trail"], data, agent, owner, fee, principal])
    return result, used, events, {"grant": data["grant"], "owner": owner, "agent": agent, "kind": scope["kind"],
               "sequence": rec["uses"], "principal": principal, "fee_payer": agent, "trail": rec["trail"]}


def apply(ledger, state, actor, payload, height):
    configure(ledger._genesis)
    action, data, fee = payload["action"], payload["input"], payload["fee"]
    if "fee_sponsor" in payload or "batch" in payload:
        raise LedgerError("economic authority uses an exact standalone actor-paid instruction")
    if action == GRANT:
        _enroll(ledger, state, actor, data, fee, height)
    elif action == ACT:
        return _act(ledger, state, actor, data, fee, height)
    else:
        _object(data, {"grant", "parent", "root", "revocation_fee"})
        _confirm(ledger, data)
        rec = state["compute"]["grants"].get(_identifier(data["grant"]), {})
        if rec.get("type") != PROFILE or rec["owner"] != actor or rec["revoked"] or fee != rec["revocation_fee"]:
            raise LedgerError("mandate revocation requires its current holder")
        rec.update(revoked=True, spent=rec["spent"] + fee)
    return 0, 0, [], None


def check_record(chain_id, identity, rec, accounts):
    _object(rec, {"type","reference","owner","agent","owner_version","agent_version","scope","per_use","limit","expires",
                  "max_uses","spent","revocation_fee","uses","revoked","trail","stage_size","stage_limit","stage_spent","work_cursor"}, "authenticated economic mandate")
    if (identity != grant_id(chain_id, rec["owner"], rec["reference"]) or rec["owner"] == rec["agent"]
            or rec["type"] != PROFILE or rec["owner"] not in accounts or rec["agent"] not in accounts
            or type(rec["revoked"]) is not bool):
        raise LedgerError("invalid mandate identities")
    for role in ("owner","agent"):
        _integer(rec[role+"_version"], 1, accounts[rec[role]]["policy"]["version"])
    _scope(rec["scope"])
    if "work_root" in rec["scope"]:
        from . import native
        native.commitment(rec["work_cursor"])
    elif rec["work_cursor"] is not None:
        raise LedgerError("unexpected mission work input cursor")
    for k in ("limit","expires","max_uses","revocation_fee"):
        _integer(rec[k], 1)
    from .agent import LIMIT
    _integer(rec["stage_size"], 1, LIMIT)
    _integer(rec["stage_limit"], 1, rec["limit"])
    _integer(rec["stage_spent"], 0, rec["stage_limit"])
    _integer(rec["per_use"], 1, rec["limit"])
    _integer(rec["uses"], 0, rec["max_uses"])
    _integer(rec["spent"], rec["revocation_fee"], rec["limit"] - (0 if rec["revoked"] else rec["revocation_fee"]))
    from . import native
    native.commitment(rec["trail"])


def grant(chain, owner, agent, reference, scope, per_use, limit, expires, *, max_uses=MAX_INT, stage_size=32, stage_limit=None, description=None):
    document = {"description": description} if description is not None else {}
    return _preflight(chain, owner, GRANT, {"grant": grant_id(chain.chain_id, owner, reference), "reference": reference,
          "agent": agent, "scope": scope, "per_use": per_use, "limit": limit, "expires": expires, "max_uses": max_uses,
          "stage_size": stage_size, "stage_limit": limit if stage_limit is None else stage_limit, **document})


def act(chain, agent, identity, request):
    rec = chain.state["compute"]["grants"].get(identity, {})
    if rec.get("type") != PROFILE:
        raise LedgerError("unknown economic mandate")
    return _preflight(chain, agent, ACT, {"grant": identity, "kind": rec["scope"]["kind"], "next_use": rec["uses"]+1,
                                         "trail": rec["trail"], "request": request})


def revoke(chain, owner, identity):
    rec = chain.state["compute"]["grants"].get(identity, {})
    if rec.get("type") != PROFILE:
        raise LedgerError("unknown economic mandate")
    return _preflight(chain, owner, REVOKE, {"grant": identity, "revocation_fee": rec["revocation_fee"]})


def _preflight(chain, actor, action, data):
    from . import native_sdk
    configure(chain._genesis)
    proposal = native_sdk.proposal(chain, actor, action, {**data, "parent": chain.tip, "root": chain.state_commitment()})
    native_sdk.simulate(chain, chain.transaction("compute", actor, proposal["payload"]))
    return proposal


def choose_offer(chain, agent, identity, offers):
    if type(offers) is not list or not 1 <= len(offers) <= 16:
        raise LedgerError("evaluate one to sixteen supplied supplier offers")
    candidates, declined = [], []
    for quote in offers:
        try:
            proposal = act(chain, agent, identity, {"quote": quote})
        except ValueError as error:
            declined.append(str(error))
            continue
        bid = quote["offer"]
        candidates.append((bid["amount"], bid["provider"], sha256(canonical(bid)).hexdigest(), proposal))
    if not candidates:
        raise LedgerError("no eligible supplier offer within the signed mandate")
    candidates.sort(key=lambda row: row[:3])
    return {"proposal": candidates[0][3], "selected": candidates[0][1], "amount": candidates[0][0], "declined": declined}


def check_receipt(compute, receipt):
    step = _object(receipt.get(FIELD), {"grant", "owner", "agent", "kind", "sequence", "principal", "fee_payer", "trail"},
                   "economic execution receipt")
    record = compute["grants"].get(_identifier(step["grant"]), {})
    if (record.get("type") != PROFILE or step["owner"] != record["owner"] or step["agent"] != record["agent"]
            or step["fee_payer"] != record["agent"] or step["kind"] != record["scope"]["kind"]
            or receipt["status"] != "committed"):
        raise LedgerError("economic receipt differs from its holder-authorized mandate")
    _integer(step["sequence"], 1, record["uses"])
    _integer(step["principal"], 1 if step["kind"] == "hire" else 0, record["per_use"] if step["kind"] == "hire" else 0)
    from . import native
    native.commitment(step["trail"])
    if step["sequence"] == record["uses"] and step["trail"] != record["trail"]:
        raise LedgerError("economic receipt frontier differs from the authenticated mandate")


def work_end():
    return digest("sov-mission-input-end-v1", [])
