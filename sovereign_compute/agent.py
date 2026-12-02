"""Owner-authorized, durable orchestration without custody or submission authority."""

from hashlib import sha256
import sqlite3

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet_storage import private_directory

from . import handoff, native, native_jobs, native_sdk, omega_commerce, omega_meter, service_order
from .workflow import Workbench


SCHEMA = "sovereign.agent-workflow.v1"
PLAN_SCHEMA = "sovereign.agent-workflow.v2"
SERVICE_SCHEMA = "sovereign.agent-workflow.v3"
ASSET_SCHEMA = "sovereign.agent-workflow.v4"
LIMIT = 32
WALLET_ACTIONS = native_jobs.ACTIONS | {native_jobs.BUNDLE_ACTION, "invoke", "agent_invoke"}
PROCUREMENT = {omega_commerce.BUY, omega_meter.FUND}


def message(statement):
    domains = {SCHEMA: b"v1", PLAN_SCHEMA: b"v2", SERVICE_SCHEMA: b"v3", ASSET_SCHEMA: b"v4"}
    return b"SOVEREIGN/agent-workflow/" + domains[statement["schema"]] + b"\x00" + canonical(statement)



def revoke_message(chain, identity):
    return b"SOVEREIGN/agent-workflow-revoke/v1\x00" + canonical([chain, identity])


def _authorize(ledger, owner, signatures, data):
    accounts = ledger.state["accounts"]
    policy = accounts[owner]["policy"]
    ledger._authorize(policy, signatures, data, ledger.state["retired_families"], exclude_retired=True)


def _exposure(action, inputs):
    if action in ("invoke", "agent_invoke"):
        return _integer(inputs.get("value"), label="planned contract deposit")
    if action == "job_commission":
        return _integer(inputs.get("amount"), 1, label="planned escrow")
    if action == omega_commerce.BUY:
        return _integer(inputs.get("amount"), 1, label="planned licence price")
    if action in (native_jobs.BUNDLE_ACTION, omega_meter.FUND):
        steps = omega_meter.funding_steps(inputs) if action == omega_meter.FUND else native_jobs.bundle_steps(inputs)
        return sum(_integer(step.get("amount"), 1, label="planned milestone escrow") for step in steps)
    return 0


def _asset_limits(values):
    if type(values) is not list or not 1 <= len(values) <= LIMIT:
        raise LedgerError("provide bounded per-asset spending ceilings")
    limits = {}
    for value in values:
        _object(value, {"payment_contract", "payment_lot", "maximum"}, "lot spending ceiling")
        pair = (_integer(value["payment_contract"], 1, label="payment collection"),
                _integer(value["payment_lot"], 1, 1024, "payment lot"))
        if pair in limits:
            raise LedgerError("duplicate payment asset in mandate")
        limits[pair] = _integer(value["maximum"], 1, label="lot spending ceiling")
    if list(limits) != sorted(limits):
        raise LedgerError("order spending ceilings by collection and lot")
    return limits


def validate(ledger, statement):
    _object(statement, label="agent authorization")
    multi = statement.get("schema") == ASSET_SCHEMA
    fields = {"schema", "chain", "owner", "principal", "policy_version", "objective", "expires", "funds", "fees", "steps"}
    _object(statement, fields | ({"asset_limits"} if multi else set()), "agent authorization")
    limits = _asset_limits(statement["asset_limits"]) if multi else {}
    spending = dict.fromkeys(limits, 0)
    config = ledger.compute_config()
    if (statement["schema"] not in (SCHEMA, PLAN_SCHEMA, SERVICE_SCHEMA, ASSET_SCHEMA) or statement["chain"] != ledger.chain_id
            or config is None or ("financial_authority" in ledger.genesis and config["profile"] != native.COMMERCE_PROFILE)):
        raise LedgerError("agent workflow requires an enrolled application chain")
    if multi and config.get("omega_commerce") != omega_commerce.LOT_PROFILE:
        raise LedgerError("multi-asset mandates require a qualified settlement profile")
    owner, principal = (_identifier(statement[key], f"agent {key}") for key in ("owner", "principal"))
    accounts = ledger.state["accounts"]
    if owner == principal or owner not in accounts or principal not in accounts:
        raise LedgerError("agent principal and owner must be distinct active accounts")
    if _integer(statement["policy_version"], 1, label="owner policy version") != accounts[owner]["policy"]["version"]:
        raise LedgerError("owner policy changed since enrollment")
    native.commitment(statement["objective"])
    _integer(statement["expires"], ledger.height + 1, label="agent mandate expiry")
    funds = _integer(statement["funds"], label="maximum workflow escrow and deposits")
    fees = _integer(statement["fees"], label="maximum workflow fees")
    steps = statement["steps"]
    if type(steps) is not list or not 1 <= len(steps) <= LIMIT:
        raise LedgerError("agent workflow requires a bounded ordered plan")
    previous, requested, reserved = set(), 0, 0
    planned_funding, orders = {}, set()
    deliveries, submissions = {}, set()
    for step in steps:
        _object(step, {"id", "after", "kind", "parameters"}, "workflow step")
        name = _identifier(step["id"], "step ID")
        dependencies = step["after"]
        if (name in previous or type(dependencies) is not list or any(type(dep) is not str for dep in dependencies)
                or not set(dependencies) <= previous or sorted(set(dependencies)) != dependencies):
            raise LedgerError("step prerequisites must identify unique earlier steps in canonical order")
        previous.add(name)
        kind, parameters = step["kind"], step["parameters"]
        if kind == "wallet":
            _object(parameters, {"actor", "action", "input"}, "economic step")
            actor, action = parameters["actor"], _identifier(parameters["action"], "planned action")
            procurement = statement["schema"] != SCHEMA and action in PROCUREMENT and actor == owner
            if actor not in (owner, principal) or not (procurement or action in WALLET_ACTIONS):
                raise LedgerError("agent cannot delegate authority, change governance or act for another account")
            if actor == principal and action == "invoke":
                raise LedgerError("agent contract calls require a pinned native grant")
            inputs = _object(parameters["input"], label="planned native input")
            reserved += native.required_fee(config, {"action": action, "input": inputs})
            if multi and action in ("invoke", "agent_invoke"):
                raise LedgerError("arbitrary contract calls have no certified per-asset spending bound")
            if action == omega_commerce.BUY and omega_commerce.payment_fields(inputs):
                pair = (inputs["payment_contract"], inputs["payment_lot"])
                if pair not in limits:
                    raise LedgerError("this mandate has no spending ceiling for the selected payment asset")
                spending[pair] += _integer(inputs["amount"], 1, label="planned application payment")
                if spending[pair] > limits[pair]:
                    raise LedgerError("the plan exceeds its payment asset ceiling")
            else:
                requested += _exposure(action, inputs)
            if action == "job_commission" and actor == owner and type(inputs.get("job")) is str:
                planned_funding[inputs["job"]] = (inputs.get("worker"), inputs.get("spec"), inputs.get("amount"))
        elif kind == "service" and statement["schema"] in (SERVICE_SCHEMA, ASSET_SCHEMA):
            offer = service_order.inspect_step(ledger, owner, parameters)
            if offer["job"] in orders:
                raise LedgerError("one authorized service per native Job")
            orders.add(offer["job"])
            deliveries[name] = offer
            funded = planned_funding.get(offer["job"])
            if funded is None:
                requested += offer["amount"]
            elif funded != (offer["provider"], offer["spec"], offer["amount"]):
                raise LedgerError("planned escrow differs from the signed supplier offer")
        elif kind == "submit-delivery" and statement["schema"] in (SERVICE_SCHEMA, ASSET_SCHEMA):
            _object(parameters, {"service"}, "verified delivery submission")
            source = _identifier(parameters["service"], "delivery source step")
            offer = deliveries.get(source)
            if source not in dependencies or offer is None or source in submissions or offer["provider"] != principal:
                raise LedgerError("delivery submission requires its named supplier and original authorization")
            submissions.add(source)
            reserved += native.required_fee(config, {"action": "job_submit", "input": {}})
        elif kind == "verify":
            _object(parameters, {"section", "key", "value_commitment"}, "authenticated read step")
            _identifier(parameters["section"], "proof section")
            _identifier(parameters["key"], "proof key")
            native.commitment(parameters["value_commitment"])
        elif kind == "discover":
            _object(parameters, {"use"}, "capability discovery")
            _identifier(parameters["use"], "capability use")
        else:
            raise LedgerError("step has no installed typed adapter")
    if requested > funds or reserved > fees:
        raise LedgerError("the immutable plan exceeds its funds or fee budget")
    summary = {"maximum_fees": fees, "maximum_funds": funds, "planned_fees": reserved, "planned_funds": requested}
    if multi:
        summary["asset_limits"] = [{**limit, "planned": spending[(limit["payment_contract"], limit["payment_lot"])]}
                                   for limit in statement["asset_limits"]]
    return summary


def prepare(ledger, request):
    """Turn a model- or human-authored task graph into an exact unsigned mandate."""
    _object(request, label="agent planning request")
    fields = {"objective", "owner", "principal", "expires", "funds", "fees", "steps"}
    _object(request, fields | ({"asset_limits"} if "asset_limits" in request else set()), "agent planning request")
    native.commitment(request["objective"])
    steps = request["steps"]
    if type(steps) is not list or not 1 <= len(steps) <= LIMIT:
        raise LedgerError("agent plan requires a bounded task graph")
    candidates = {}
    for step in steps:
        _object(step, {"id", "after", "kind", "parameters"}, "planning node")
        step_id = _identifier(step["id"], "step ID")
        dependencies = step["after"]
        if step_id in candidates or type(dependencies) is not list or any(type(item) is not str for item in dependencies):
            raise LedgerError("planning nodes and dependencies must be unique")
        if len(dependencies) != len(set(dependencies)):
            raise LedgerError("planning nodes and dependencies must be unique")
        candidates[step_id] = {**step, "after": sorted(dependencies)}
    if any(not set(step["after"]) <= candidates.keys() for step in candidates.values()):
        raise LedgerError("planning dependency is absent")
    ordered, completed = [], set()
    while candidates:
        ready = [name for name, task in candidates.items() if set(task["after"]) <= completed]
        if not ready:
            raise LedgerError("planning graph has a cycle")
        name = min(ready)
        ordered.append(candidates.pop(name))
        completed.add(name)
    owner = _identifier(request["owner"], "planning owner")
    account = ledger.state["accounts"].get(owner)
    if account is None:
        raise LedgerError("agent planning owner is absent")
    schema = SERVICE_SCHEMA if any(step["kind"] == "service" for step in ordered) else PLAN_SCHEMA
    if "asset_limits" in request:
        schema = ASSET_SCHEMA
    statement = {**request, "steps": ordered, "schema": schema, "chain": ledger.chain_id,
                 "policy_version": account["policy"]["version"]}
    return {"authority": "unsigned-only", "statement": statement, "budget": validate(ledger, statement)}


class Journal:
    def __init__(self, directory, chain):
        self.chain = native.commitment(chain)
        root = private_directory(directory, "agent plans require private local storage")
        path = root / "agent.sqlite3"
        if path.is_symlink():
            raise LedgerError("agent journal must use a regular local database")
        self.db = sqlite3.connect(path)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS binding (slot INTEGER PRIMARY KEY, chain TEXT, height INTEGER, tip TEXT);
                CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, mandate BLOB NOT NULL, revoked INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS endorsements (mission TEXT PRIMARY KEY, auth BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS drafts (id TEXT PRIMARY KEY, owner TEXT NOT NULL, statement BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS planned (id TEXT PRIMARY KEY, owner TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS progress (mission TEXT, step TEXT, status TEXT, data BLOB NOT NULL,
                                                     PRIMARY KEY (mission, step));
            """)
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO binding VALUES (1, ?, -1, '')", (chain,))
                if self.db.execute("SELECT chain FROM binding WHERE slot=1").fetchone()[0] != chain:
                    raise LedgerError("journal belongs to another chain")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def _begin(self, ledger):
        self.db.execute("BEGIN IMMEDIATE")
        height, tip = self.db.execute("SELECT height,tip FROM binding WHERE slot=1").fetchone()
        if ledger.chain_id != self.chain or ledger.height < height or (ledger.height == height and ledger.tip != tip):
            raise LedgerError("agent journal refuses a stale or conflicting verified head")
        self.db.execute("UPDATE binding SET height=?,tip=? WHERE slot=1", (ledger.height, ledger.tip))

    def _mandate(self, identity):
        row = self.db.execute("SELECT mandate,revoked FROM missions WHERE id=?", (native.commitment(identity),)).fetchone()
        if row is None:
            raise LedgerError("unknown agent authorization")
        return loads(row[0]), row[1]

    def enroll(self, ledger, statement, signatures, *, service_approvals=None):
        validate(ledger, statement)
        _authorize(ledger, statement["owner"], signatures, message(statement))
        service_steps = [step for step in statement["steps"] if step["kind"] == "service"]
        approvals = {} if service_approvals is None else service_approvals
        _object(approvals, {step["id"] for step in service_steps}, "separate supplier consent")
        for step in service_steps:
            service_order.authorize_consent(ledger, service_order.consent(statement, step), approvals[step["id"]])
        identity = digest("sovereign-agent-workflow-v1", statement)
        with self.db:
            self._begin(ledger)
            self.db.execute("INSERT OR IGNORE INTO missions(id,mandate) VALUES(?,?)", (identity, canonical(statement)))
            self.db.execute("INSERT OR IGNORE INTO planned SELECT id,owner FROM drafts WHERE id=? AND owner=?",
                            (identity, statement["owner"]))
            self.db.execute("DELETE FROM drafts WHERE id=? AND owner=?", (identity, statement["owner"]))
            if service_steps:
                self.db.execute("INSERT OR IGNORE INTO endorsements VALUES(?,?)", (identity, canonical(approvals)))
        return identity

    def stage_draft(self, ledger, statement):
        validate(ledger, statement)
        identity = digest("sovereign-agent-workflow-v1", statement)
        owner = statement["owner"]
        with self.db:
            self._begin(ledger)
            rows = self.db.execute("SELECT id,statement FROM drafts WHERE owner=?", (owner,)).fetchall()
            for key, payload in rows:
                if loads(payload)["expires"] <= ledger.height:
                    self.db.execute("DELETE FROM drafts WHERE id=?", (key,))
            count = self.db.execute("SELECT COUNT(*) FROM drafts WHERE owner=? AND id<>?", (owner, identity)).fetchone()[0]
            if count >= LIMIT:
                raise LedgerError("the wallet draft queue is full")
            if self.db.execute("SELECT 1 FROM missions WHERE id=?", (identity,)).fetchone() is None:
                self.db.execute("INSERT OR IGNORE INTO drafts VALUES (?,?,?)", (identity, owner, canonical(statement)))
        return identity

    def drafts(self, ledger, owner):
        _identifier(owner, "wallet draft owner")
        policy = ledger.state["accounts"].get(owner)
        if policy is None:
            raise LedgerError("the wallet draft owner is absent")
        with self.db:
            self._begin(ledger)
            rows = self.db.execute("SELECT id,statement FROM drafts WHERE owner=? ORDER BY id", (owner,)).fetchall()
        return [{"id": key, "statement": value} for key, value in ((key, loads(payload)) for key, payload in rows)
                if value["expires"] > ledger.height and value["policy_version"] == policy["policy"]["version"]]

    def planned(self, ledger, owner):
        _identifier(owner, "planned mission owner")
        with self.db:
            self._begin(ledger)
            return [key for key, in self.db.execute(
                "SELECT planned.id FROM planned JOIN missions USING(id) WHERE owner=? ORDER BY planned.rowid DESC LIMIT ?",
                (owner, LIMIT))]

    def is_planned(self, owner, identity):
        return self.db.execute("SELECT 1 FROM planned WHERE id=? AND owner=?",
                               (native.commitment(identity), owner)).fetchone() is not None

    def revoke(self, ledger, identity, signatures):
        with self.db:
            self._begin(ledger)
            statement, _ = self._mandate(identity)
            _authorize(ledger, statement["owner"], signatures, revoke_message(self.chain, identity))
            self.db.execute("UPDATE missions SET revoked=1 WHERE id=?", (identity,))

    def match_handoff(self, ledger, identity, step, offered):
        """Match a paired resource response against a staged and still-authorized local intent."""
        with self.db:
            self._begin(ledger)
            statement, revoked = self._mandate(identity)
            if revoked:
                raise LedgerError("agent mandate was revoked")
            validate(ledger, statement)
            row = self.db.execute("SELECT data FROM progress WHERE mission=? AND step=? AND status='pending'",
                                  (identity, step)).fetchone()
            if row is None:
                raise LedgerError("paired response has no staged authorization")
            expected = loads(row[0])["handoff"]
            if expected["simulation"]["head"] != ledger.tip or canonical(handoff._envelope(offered)) != canonical(expected):
                raise LedgerError("paired response differs from the authorized exact wallet intent")
            return expected

    def recover_absence(self, history, identity, step):
        """Free a staged attempt only after replaying the sole block eligible to include it."""
        ledger = history.ledger
        with self.db:
            self._begin(ledger)
            self._mandate(identity)
            row = self.db.execute("SELECT data FROM progress WHERE mission=? AND step=? AND status='pending'",
                                  (identity, step)).fetchone()
            if row is None:
                raise LedgerError("there is no unresolved wallet attempt")
            staged = loads(row[0])
            height = staged["body"]["valid_until"]
            if ledger.height < height:
                raise LedgerError("eligible block is not yet certified")
            certified = history.blocks[height - 1]["body"]
            if (certified["height"] != height or certified["chain_id"] != self.chain
                    or certified["parent_hash"] != staged["handoff"]["simulation"]["head"]):
                raise LedgerError("certified block differs from the staged attempt's signing history")
            if any(item["body"] == staged["body"] for item in certified["transactions"]):
                raise LedgerError("included attempt requires its certified receipt")
            self.db.execute("DELETE FROM progress WHERE mission=? AND step=?", (identity, step))
            return {"status": "expired-and-absent", "height": height}

    def next(self, ledger, identity, *, workbench=None):
        with self.db:
            self._begin(ledger)
            statement, revoked = self._mandate(identity)
            if revoked:
                raise LedgerError("agent mandate was revoked")
            validate(ledger, statement)
            state = {key: (status, loads(data)) for key, status, data in self.db.execute(
                "SELECT step,status,data FROM progress WHERE mission=?", (identity,))}
            for step in statement["steps"]:
                key, kind, parameters = step["id"], step["kind"], step["parameters"]
                if key in state:
                    status, saved = state[key]
                    if status == "complete":
                        continue
                    if status == "external-ready":
                        service_order.validate_order(ledger, saved, parameters["quote"]["offer"]["provider"])
                        return {"step": key, "status": status, "order": saved}
                    if status == "pending" and saved["body"]["valid_until"] == ledger.height + 1:
                        return {"step": key, "status": status, "handoff": saved["handoff"]}
                    return {"step": key, "status": "awaiting-certified-outcome" if status == "pending" else status}
                if any(state.get(dep, (None,))[0] != "complete" for dep in step["after"]):
                    return {"step": key, "status": "waiting-for-prerequisite"}
                if kind in ("wallet", "submit-delivery"):
                    if kind == "wallet":
                        actor, action, inputs = parameters["actor"], parameters["action"], parameters["input"]
                    else:
                        delivery = state[parameters["service"]][1]
                        actor, action = statement["principal"], "job_submit"
                        job = ledger.state["compute"]["jobs"][delivery["job"]]
                        inputs = {"job": delivery["job"], "spec": job["spec"], "evidence": delivery["evidence"]}
                    value = Workbench._prepare(ledger, actor, action, inputs)
                    body = ledger.transaction("compute", actor, value["proposal"]["payload"], valid_for=1)
                    saved, status = {"body": body, "handoff": value}, "pending"
                    result = {"handoff": value}
                elif kind == "service":
                    auth = self.db.execute("SELECT auth FROM endorsements WHERE mission=?", (identity,)).fetchone()
                    if auth is None:
                        raise LedgerError("the supplier step requires the original owner authorization")
                    saved = service_order.order(ledger, statement, loads(auth[0])[key], step)
                    status, result = "external-ready", {"order": saved}
                elif kind == "verify":
                    section, record = parameters["section"], parameters["key"]
                    proof = native_sdk.record_proof(ledger, section, record)
                    root = ledger.state_commitment()
                    value = native_sdk.verify_record_proof(proof, root, section, record)
                    if digest("sovereign-agent-verified-value-v1", value) != parameters["value_commitment"]:
                        raise LedgerError("authenticated result differs from the signed workflow criterion")
                    saved, status = {"root": root, "value_commitment": parameters["value_commitment"]}, "complete"
                    result = {"observation": saved}
                else:
                    if workbench is None or workbench.chain_id != self.chain:
                        raise LedgerError("capability discovery requires the bound local workbench")
                    matches = [item["id"] for item in workbench.discover(parameters["use"])][:LIMIT]
                    saved, status = {"matches": matches}, "complete"
                    result = {"observation": saved}
                self.db.execute("INSERT INTO progress VALUES(?,?,?,?)", (identity, key, status, canonical(saved)))
                return {"step": key, "status": status, **result}
        return {"status": "complete"}

    def status(self, ledger, identity):
        """Read a single enrolled mission and its progress without dispatching effects."""
        with self.db:
            self._begin(ledger)
            statement, revoked = self._mandate(identity)
            state = dict(self.db.execute("SELECT step,status FROM progress WHERE mission=?", (identity,)))
            return {"mission": identity, "owner": statement["owner"], "objective": statement["objective"],
                    "expires": str(statement["expires"]), "revoked": bool(revoked),
                    "steps": [{"id": step["id"], "kind": step["kind"], "status": state.get(step["id"], "waiting")}
                              for step in statement["steps"]]}

    def delivery(self, ledger, identity, step):
        with self.db:
            self._begin(ledger)
            statement, _ = self._mandate(identity)
            if not any(row["id"] == step and row["kind"] == "service" for row in statement["steps"]):
                raise LedgerError("unknown service step")
            found = self.db.execute("SELECT data FROM progress WHERE mission=? AND step=? AND status='complete'",
                                    (identity, step)).fetchone()
            if found is None:
                raise LedgerError("the supplier has not returned a verified artifact")
            return loads(found[0])

    def deliver(self, ledger, identity, step, receipt):
        """Confirm a supplier effect exactly once, without marking its Job accepted."""
        with self.db:
            self._begin(ledger)
            statement, revoked = self._mandate(identity)
            if revoked:
                raise LedgerError("agent mandate was revoked")
            selected = next((row for row in statement["steps"] if row["id"] == step and row["kind"] == "service"), None)
            record = self.db.execute("SELECT status,data FROM progress WHERE mission=? AND step=?",
                                     (identity, step)).fetchone()
            if selected is None or record is None:
                raise LedgerError("there is no journaled supplier step")
            status, saved = record[0], loads(record[1])
            if status == "complete":
                if canonical(saved["receipt"]) != canonical(receipt):
                    raise LedgerError("the certified supplier delivery already differs")
                return saved
            if status != "external-ready":
                raise LedgerError("the supplier step has no pending order")
            offer, _ = service_order.validate_order(ledger, saved, selected["parameters"]["quote"]["offer"]["provider"])
            evidence = service_order.verify_delivery(ledger, saved["id"], offer, receipt)
            result = {"receipt": receipt, "evidence": evidence, "job": offer["job"]}
            self.db.execute("UPDATE progress SET status='complete',data=? WHERE mission=? AND step=?",
                            (canonical(result), identity, step))
            return result

    def advance(self, ledger, identity, *, workbench=None, supplier=None, history=None):
        """Advance signed reads and enrolled supplier work. Stop before another signature."""
        observations = []
        for _ in range(2 * LIMIT + 1):
            outcome = self.next(ledger, identity, workbench=workbench)
            if outcome["status"] == "external-ready" and supplier is not None:
                request, step = outcome["order"], outcome["step"]
                provider = request["quote"]["offer"]["provider"]
                result = self.deliver(ledger, identity, step, supplier(provider, request))
                observations.append({"step": step, "evidence": result["evidence"], "job": result["job"]})
            elif outcome["status"] == "awaiting-certified-outcome" and history is not None:
                step = outcome["step"]
                observations.append({"step": step, **self._resolve_pending(history, identity, step)})
            elif "observation" in outcome:
                observations.append({"step": outcome["step"], **outcome["observation"]})
            else:
                return {**outcome, "observations": observations}
        raise LedgerError("agent journal exceeded the signed plan length")

    def _resolve_pending(self, history, identity, step):
        ledger = history.ledger
        row = self.db.execute("SELECT data FROM progress WHERE mission=? AND step=? AND status='pending'",
                              (identity, step)).fetchone()
        if row is None or len(history.blocks) != ledger.height:
            raise LedgerError("agent recovery requires a complete certified archive and pending intent")
        body = loads(row[0])["body"]
        block = history.blocks[body["valid_until"] - 1]["body"]
        packet = next((packet for packet in block["transactions"] if packet["body"] == body), None)
        if packet is None:
            return self.recover_absence(history, identity, step)
        return self.confirm(ledger, identity, step, packet, history=history)

    def confirm(self, ledger, identity, step, packet, *, history=None):
        """Resolve an exact pending intent only from consensus-certified application state."""
        with self.db:
            self._begin(ledger)
            self._mandate(identity)
            row = self.db.execute("SELECT status,data FROM progress WHERE mission=? AND step=?", (identity, step)).fetchone()
            if row is None:
                raise LedgerError("step has no staged wallet intent")
            saved = loads(row[1])
            if saved.get("body") != _object(packet, {"body", "signatures", "proof", "approvals"}, "native envelope")["body"]:
                raise LedgerError("certified transaction differs from the staged one-use intent")
            txid = sha256(canonical(packet)).hexdigest()
            if row[0] != "pending":
                if saved.get("txid") != txid:
                    raise LedgerError("step was resolved by a different certified transaction")
                return {"status": row[0], "txid": txid}
            certified = ledger
            if txid not in ledger.state["compute"]["receipts"] and history is not None:
                from qualification.native_history import NativeHistory

                if history.ledger is not ledger or len(history.blocks) != ledger.height:
                    raise LedgerError("receipt recovery requires the complete current certified archive")
                height = saved["body"]["valid_until"]
                if not 1 <= height <= ledger.height:
                    raise LedgerError("the intent has not reached its eligible certified block")
                anchor = history.blocks[height - 1]["body"]
                if anchor["parent_hash"] != saved["handoff"]["simulation"]["head"] or packet not in anchor["transactions"]:
                    raise LedgerError("the signed attempt is absent from its sole eligible block")
                prefix = NativeHistory(ledger.genesis, self.chain, history.read_seal, retain_blocks=False)
                certified, _ = prefix.advance(height, history.tip_at(height))
            root = certified.state_commitment()
            proof = native_sdk.record_proof(certified, "receipts", txid)
            result = native_sdk.verify_record_proof(proof, root, "receipts", txid)
            status = "complete" if result["status"] == "committed" else "reverted"
            self.db.execute("UPDATE progress SET status=?,data=? WHERE mission=? AND step=?",
                            (status, canonical({**saved, "txid": txid, "root": root}), identity, step))
            return {"status": status, "txid": txid}
