"""Local, purpose-limited native signers for the valueless CIVILIZATION qualification.

Each invocation mounts one credential, its immutable public instructions and its
own journal. The experiment has one administrator; it provides process custody,
not independent organizational authorization. The keyless receiver is separate.
"""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from cryptogenesis import codec, ledger, wallet
from qualification.unified_network import StandardCrypto
from sovereign_compute import omega_capital, omega_commerce, omega_protocol


SCOPE = "sovereign.civilization.role-scope.v1"
RECEIPT = "sovereign.civilization.native-role-receipt.v1"
DOMAIN = b"SOVEREIGN/civilization/native-role-receipt/v1\x00"
DECISION = "sovereign.civilization.evaluation-receipt.v1"
ACTORS = {"sponsor-0", "worker-0", "reviewer-0", "arbiter", "sponsor-2", "worker-1",
          "reviewer-1", "worker-2", "reviewer-2", "sponsor-3", "worker-3", "reviewer-3"}
SUITES = set(ledger.PQ_ONLY_ALGORITHMS)
STAGES = {"FC-D": "feasibility", "FC-I": "technical correctness", "FC-C": "customer delivery",
          "FC-S": "successor benefit", "FC-X": "deliberate unfillable delivery"}
PAYMENTS = {"sponsor-0": {("reviewer-0", 120), ("reviewer-2", 60), ("reviewer-2", 80)},
            "sponsor-3": {("reviewer-3", 40)}, "worker-0": {("sponsor-1", 1200), ("reviewer-1", 100)}}
SHA = re.compile(r"[0-9a-f]{64}\Z")
NATIVE = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}\Z")
CODE = Path(__file__).resolve().parents[1]


def require(value, message):
    if not value:
        raise ValueError(message)


def portable(value):
    """Evaluation receipts use the published UTF-8, compact JSON + LF convention."""
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")


def fingerprint(value):
    return sha256(portable(value)).hexdigest()


def _positive(value, zero=False):
    return type(value) is int and (value >= 0 if zero else value > 0)


def _sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _commitment(value):
    return _sha(value) or (isinstance(value, str) and NATIVE.fullmatch(value) is not None)


def _role_dir(custody, actor):
    require(actor in ACTORS, "choose an enrolled economic principal")
    folder = Path(custody) / actor
    require(not folder.is_symlink() and folder.is_dir(), "role custody requires a separate real directory")
    return folder.resolve(strict=True)


def _freeze(path, document):
    if path.exists():
        require(wallet.read_json(path) == document, "the previously frozen role instruction differs")
        return
    wallet.write_json(path, document)


def _job_terms(terms):
    necessary = {"sponsor", "worker", "reviewer", "arbiter", "amount", "expires", "spec", "local_verdict_class"}
    require(type(terms) is dict and necessary <= set(terms) <= necessary | {"capture_slot"},
            "choose a complete enrolled job and claim class")
    parties = [terms[key] for key in ("sponsor", "worker", "reviewer", "arbiter")]
    require(all(p in ACTORS for p in parties) and len(set(parties)) == 4, "the native job requires four distinct enrolled roles")
    require(terms["local_verdict_class"] in STAGES.values() and _positive(terms["amount"])
            and _positive(terms["expires"]) and _commitment(terms["spec"]), "invalid prospective job terms")


def install_scope(custody, actor, *, chain_id, jobs, asset_contract, customer_id, maximum_purchase_units,
                  maximum_successor_units, maximum_fee, contract_sha256, population_commitment, stage_populations=None, transfers=()):
    """Coordinator admission, once before work. Deposit the returned hash with a separate receiver."""
    folder = _role_dir(custody, actor)
    require(NATIVE.fullmatch(chain_id) and _sha(contract_sha256) and _commitment(population_commitment),
            "scope requires the native chain and external prospective contract/population")
    require(type(jobs) is dict and jobs and all(type(key) is str and len(key) <= 96 for key in jobs), "invalid job roster")
    for item in jobs.values():
        _job_terms(item)
    require(all(_positive(v) for v in (asset_contract, customer_id, maximum_fee))
            and all(_positive(v, True) for v in (maximum_purchase_units, maximum_successor_units)), "invalid numerical role limit")
    scope = {"schema": SCOPE, "actor": actor, "chain_id": chain_id, "jobs": jobs, "asset_contract": asset_contract,
             "customer_id": customer_id, "maximum_purchase_units": maximum_purchase_units,
             "maximum_successor_units": maximum_successor_units, "maximum_fee": maximum_fee,
             "contract_sha256": contract_sha256, "population_commitment": population_commitment}
    if stage_populations is not None:
        require(type(stage_populations) is dict and set(stage_populations) == set(STAGES)
                and all(_sha(pin) for pin in stage_populations.values()), "scope requires every frozen stage population")
        scope["stage_populations"] = stage_populations
    allowed = PAYMENTS.get(actor, set())
    require(all(type(item) is dict and set(item) == {"to", "amount"} and (item["to"], item["amount"]) in allowed for item in transfers)
            and len({(item["to"], item["amount"]) for item in transfers}) == len(transfers),
            "native transfers must select distinct prospectively authorized grants")
    scope["transfers"] = list(transfers)
    for name in ("approved", "journal"):
        (folder / name).mkdir(mode=0o700, exist_ok=True)
    _freeze(folder / "scope.json", scope)
    return fingerprint(scope)


def add_successor_scope(custody, actor, purchase, terms):
    """Enroll the one deterministic Job derived from a realized native sale receipt."""
    folder = _role_dir(custody, actor)
    scope = wallet.read_json(folder / "scope.json")
    _job_terms(terms)
    require(_sha(purchase) and terms["sponsor"] == "worker-0" and terms["worker"] == "worker-1"
            and terms["reviewer"] == "reviewer-1" and terms["local_verdict_class"] == STAGES["FC-S"]
            and terms["amount"] <= scope["maximum_successor_units"], "unapproved successor funding or role")
    document = {"purchase": purchase, "job": omega_capital.job_id(purchase), "terms": terms}
    _freeze(folder / "approved/successor.json", document)
    return fingerprint(document)


def bind_evaluation_contract(custody, actor, path):
    """Open the pre-funded role's existing contract pin without changing its signed scope."""
    folder = _role_dir(custody, actor)
    scope = wallet.read_json(folder / "scope.json")
    raw = Path(path).read_bytes()
    require(sha256(raw).hexdigest() == scope["contract_sha256"], "different evaluator contract from prospective funding")
    contract = json.loads(raw)
    require(contract.get("population_commitment") == scope["population_commitment"] and
            set(contract["stage_population_sha256"]) == set(STAGES) and
            all(_sha(pin) for pin in contract["stage_population_sha256"].values()), "different enrolled stage population")
    _freeze(folder / "approved/evaluation-contract.json", {"contract_sha256": scope["contract_sha256"],
            "stage_populations": contract["stage_population_sha256"], "reviewers": {k:v["role"] for k,v in contract["stages"].items()}})


def approve_review(custody, actor, binding, native_input):
    """Reviewer's separately delivered decision. Signing itself cannot install or modify this input."""
    folder = _role_dir(custody, actor)
    scope = wallet.read_json(folder / "scope.json")
    decision = {"binding": binding, "native_input": native_input}
    _review(scope, folder / "approved", native_input, decision, actor)
    _freeze(folder / "approved" / ("review-" + fingerprint(native_input) + ".json"), decision)
    return fingerprint(binding)


def approve_asset_intent(custody, actor, payload):
    """Deposit the exact owner/customer native terms in that role's read-only decision mount."""
    folder = _role_dir(custody, actor)
    scope = wallet.read_json(folder / "scope.json")
    _asset(scope, folder / "approved", actor, payload)
    _freeze(folder / "approved" / ("asset-" + fingerprint(payload) + ".json"), payload)
    return fingerprint(payload)


def add_successor_amendment(custody, actor, purchase, original_terms, revised_terms, document):
    from .civilization_assurance_amendment import install
    return install(custody,actor,purchase,original_terms,revised_terms,document)


def sign_technical_decision(custody, actor, binding, native_input, *, amendment_sha256):
    from .civilization_assurance_amendment import sign_technical
    return sign_technical(custody,actor,binding,native_input,amendment_sha256=amendment_sha256)


def _terms(scope, approved, job):
    from .civilization_assurance_amendment import applicable
    amended=applicable(approved,job)
    if amended:
        return amended['terms']
    if job in scope["jobs"]:
        return scope["jobs"][job]
    extra = approved / "successor.json"
    if extra.exists():
        entry = wallet.read_json(extra)
        if job == entry["job"] == omega_capital.job_id(entry["purchase"]):
            return entry["terms"]
    raise ValueError("job is outside the frozen role scope")


def _review(scope, approved, data, decision, actor, *, scientific=False):
    from . import civilization_assurance_amendment as changes
    require(type(decision) is dict and set(decision) == {"binding", "native_input"}
            and decision["native_input"] == data, "review differs from the exact authorized native input")
    note = decision["binding"]
    amended=changes.applicable(approved,data.get("job")); academic=amended["document"]["technical_reviewer"] if amended else actor
    if amended:
        expected=academic if scientific else amended["document"]["native_reviewer"]
        require(actor==expected,"amended scientific and economic authority must remain separately exercised")
        if not scientific:
            changes.verify(amended,note,data,wallet.read_json(approved/'scientific-result.json'))
    else:
        require(not scientific,"a scientific countersignature requires an explicit prospectively amended Job")
    require(type(note) is dict and note.get("schema") == DECISION and note.get("stage") in STAGES
            and note.get("reviewer_address") == academic, "evaluation is not addressed to this reviewer")
    terms = _terms(scope, approved, data.get("job"))
    require(STAGES[note["stage"]] == terms["local_verdict_class"], "review class is outside the enrolled job authority")
    if "stage_populations" in scope:
        populations = scope["stage_populations"]
    else:
        policy = wallet.read_json(approved / "evaluation-contract.json")
        require(policy["contract_sha256"] == scope["contract_sha256"] and policy["reviewers"][note["stage"]] == academic,
                "different enrolled evaluator or authority")
        populations = policy["stage_populations"]
    require(note.get("contract_sha256") == scope["contract_sha256"]
            and note.get("population_commitment") == scope["population_commitment"]
            and note.get("stage_population_sha256") == populations[note["stage"]], "different prospectively bound population or contract")
    require({"correctness", "complete_resource_usage", "comparison", "matched_references", "authority_scope"} <= set(note),
            "incomplete comparator, authority or measured outcome in the stage decision")
    required = ("funding_checkpoint_sha256", "delivery_sha256", "evaluation_sha256", "instrument_sha256")
    require(all(_sha(note.get(k)) for k in required) and "parent_sha256" in note,
            "review omits a funding, delivery, instrument or complete evaluation digest")
    require((_sha(note["parent_sha256"]) if note["stage"] == "FC-S" else (note["parent_sha256"] is None or _sha(note["parent_sha256"]))),
            "successor requires its inherited instrument digest")
    require(note.get("decision") in ("GO", "NO-GO", "INCONCLUSIVE") and type(note.get("eligible")) is bool
            and (not note["eligible"] or note["decision"] == "GO") and data.get("approve") is note["eligible"],
            "native authorization differs from the evaluator's eligible decision")


def _asset(scope, approved, actor, payload):
    action, data = payload["action"], payload["input"]
    if action == omega_capital.ACTION:
        require(actor == "worker-0", "only the enrolled asset seller can authorize reinvestment")
        successor = wallet.read_json(approved / "successor.json")
        terms = _terms(scope,approved,successor["job"])
        require(data["purchase"] == successor["purchase"] and data["successor"] == {k: terms[k] for k in
                ("worker", "reviewer", "arbiter", "amount", "expires", "spec")}, "different successor economic instrument")
        return
    require(data.get("contract") == scope["asset_contract"], "asset is outside the frozen role scope")
    if action == "deploy":
        require(actor == "worker-0" and set(data) == {"contract", "module"}
                and omega_protocol.descriptor(data["module"]) is not None,
                "only the enrolled owner may register the recognized native asset template")
    elif action in (omega_commerce.OFFER, omega_commerce.BUY):
        owner = "sponsor-2" if action == omega_commerce.BUY else "worker-0"
        require(actor == owner and data.get("buyer") == scope["customer_id"] and _positive(data.get("amount"))
                and data["amount"] <= scope["maximum_purchase_units"] and not set(omega_commerce.PAYMENT) & set(data),
                "licence payer, customer, price or currency differs from the role scope")
    elif action == "invoke":
        call = data.get("call", {})
        require(actor == "sponsor-2" and data.get("value") == 0 and call.get("operation") == 6 and
                type(call.get("args")) is list and len(call["args"]) == 3 and call["args"][1:] == [1, 0],
                "customer signer is enrolled solely for the scoped operating right")
    else:
        raise ValueError("action is outside the enrolled asset authority")


def authorize(scope, approved, actor, body, approval=None):
    require(scope["schema"] == SCOPE and scope["actor"] == actor == body.get("actor") and
            scope["chain_id"] == body.get("chain_id") and body.get("kind") in ("compute", "transfer"), "different native signer, chain or transaction kind")
    require(set(body) == {"protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"}
            and body["protocol"] == ledger.PROTOCOL and _positive(body["nonce"], True) and _positive(body["valid_until"]) and type(body["policy_version"]) is int and body["policy_version"] == 1,
            "invalid native transaction or unqualified authority generation")
    payload = body["payload"]
    if body["kind"] == "transfer":
        require(approval is None and type(payload) is dict and set(payload) == {"to", "amount", "fee"}
                and type(payload["fee"]) is int and payload["fee"] == 2 and _positive(payload["amount"])
                and {"to": payload["to"], "amount": payload["amount"]} in scope["transfers"],
                "transfer is outside the recipient, amount or fee authorization")
        return None
    require(type(payload) is dict and set(payload) == {"action", "input", "fee"} and
            _positive(payload["fee"], True) and payload["fee"] <= scope["maximum_fee"], "unapproved fee or funding account")
    action, data = payload["action"], payload["input"]
    require(type(action) is str and type(data) is dict, "invalid native action")
    if action.startswith("job_"):
        terms = _terms(scope, approved, data.get("job"))
        roles = {"job_commission": {terms["sponsor"]}, "job_submit": {terms["worker"]},
                 "job_review": {terms["reviewer"], terms["arbiter"]}, "job_accept": {terms["sponsor"]},
                 "job_dispute": {terms["sponsor"], terms["worker"]}, "job_settle": {terms["sponsor"], terms["worker"]},
                 "job_refund": {terms["sponsor"], terms["worker"]}, "job_cancel": {terms["worker"]}}
        require(actor in roles.get(action, set()), "native phase is outside this principal's enrolled duties")
        if action == "job_commission":
            exact = {k: v for k, v in terms.items() if k not in ("sponsor", "local_verdict_class")}
            require(data == {"job": data["job"], **exact}, "commission differs from the frozen escrow, principals or expiry")
        elif action in ("job_submit", "job_review", "job_accept"):
            require(data.get("spec") == terms["spec"], "different native acceptance specification")
        if action == "job_review":
            _review(scope, approved, data, approval, actor)
            exact = wallet.read_json(approved / ("review-" + fingerprint(data) + ".json"))
            require(exact == approval, "different independently deposited decision")
            return fingerprint(approval["binding"])
    else:
        _asset(scope, approved, actor, payload)
        exact = wallet.read_json(approved / ("asset-" + fingerprint(payload) + ".json"))
        require(exact == payload, "different separately approved owner or customer terms")
    require(approval is None, "unsolicited reviewer decision for this native action")
    return None


def isolation():
    namespaces = {name: Path('/proc/self/ns', name).readlink().as_posix() for name in ('pid', 'mnt', 'user', 'net')}
    status = Path('/proc/self/status').read_text().splitlines()
    cap = next(line.split()[1] for line in status if line.startswith('CapEff:'))
    networks = [line.split(':')[0].strip() for line in Path('/proc/net/dev').read_text().splitlines()[2:]]
    require(int(cap, 16) == 0 and networks == ['lo'], "role requires a disjoint no-NIC namespace and zero capabilities")
    return {"namespaces": namespaces, "network_interfaces": networks, "effective_capabilities": cap,
            "boot_id": Path('/proc/sys/kernel/random/boot_id').read_text().strip(), "mounts": ["one role credential", "read-only instructions", "own journal"]}


def _load_role_credential():
    raw = wallet.read_json(Path('/role/keyring.json'))
    require(set(raw) == SUITES and all(set(record) == {'algorithm', 'private_pem', 'public_key'} and
            record['algorithm'] == name for name, record in raw.items()), "invalid two-family role credential")
    backend = StandardCrypto()
    keys = wallet.validate_wallet({'schema': 1, 'keys': {name: {'public_key': row['public_key'], 'private_pem': row['private_pem']}
                                for name, row in raw.items()}}, backend)
    return backend, keys


def _sign_inside():
    import fcntl
    request = codec.loads(sys.stdin.buffer.read(codec.MAX_BYTES + 1))
    scope = wallet.read_json(Path('/role/scope.json'))
    actor, body = request['actor'], request['body']
    approval_pin = authorize(scope, Path('/role/approved'), actor, body, request['approval'])
    process = isolation()
    journal = Path('/role/journal')
    with (journal / 'lock').open('ab') as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        path = journal / f"{body['nonce']:08d}.json"
        if path.exists():
            previous = wallet.read_json(path)
            require(previous['statement']['body_sha256'] == fingerprint(body) and previous['statement']['evaluation_receipt_sha256'] == approval_pin,
                    "role previously signed a different instruction at this nonce")
            return previous['native_signatures']
        transfer = body["payload"] if body["kind"] == "transfer" else None
        if transfer:
            for old in journal.glob("*.json"):
                require(wallet.read_json(old)["statement"]["transfer"] != transfer, "this recipient grant was already authorized")
        backend,keys=_load_role_credential()
        signatures = wallet.sign_message(backend, keys, ledger.tx_message(body))
        statement = {'schema': RECEIPT, 'actor': actor, 'chain_id': body['chain_id'], 'nonce': body['nonce'],
                     'action': body['payload'].get('action', body['kind']), 'transfer': transfer, 'body_sha256': fingerprint(body), 'scope_sha256': fingerprint(scope),
                     'evaluation_receipt_sha256': approval_pin, 'process': process, 'administrators': 1}
        record = {'statement': statement, 'receipt_signatures': wallet.sign_message(backend, keys, DOMAIN + codec.canonical(statement)),
                  'native_signatures': signatures}
        wallet.write_json(path, record)
        return signatures


def isolated_command(module, entry, bindings):
    """Use the system Python/provider from a read-only OS plus the three public project packages."""
    cmd = ['unshare', '--user', '--map-root-user', '--net', 'bwrap', '--die-with-parent', '--unshare-pid', '--new-session',
           '--cap-drop', 'ALL', '--clearenv', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LANG', 'C',
           '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/sbin', '/sbin',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev',
           '--tmpfs', '/tmp', '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache']
    for package in ('cryptogenesis', 'sovereign_compute', 'qualification'):
        cmd.extend(['--ro-bind', str(CODE / package), '/app/' + package])
    for mode, source, target in bindings:
        cmd.extend([mode, str(source), target])
    return [*cmd, '--chdir', '/tmp', '/usr/bin/python3', '-IB', '-c',
            f"import sys;sys.path.insert(0, '/app');from qualification.{module} import {entry};{entry}()"]


def sign(custody, actor, body, *, approval=None):
    """Return native PQ signatures. Private key deserialization happens only in the isolated child."""
    return _run_role(custody,actor,{'actor':actor,'body':body,'approval':approval},'civilization_assurance','worker')


def _run_role(custody, actor, request, module, handler):
    folder = _role_dir(custody, actor)
    mounts = []
    for name in ('scope.json', 'keyring.json', 'approved', 'journal'):
        path = folder / name
        require(path.exists() and not path.is_symlink(), "choose the role's own credential, scope and journal")
        mounts.append(('--bind' if name == 'journal' else '--ro-bind', path, '/role/' + name))
    require((folder/'keyring.json').stat().st_mode & 0o077 == 0, "private key access must be role-local")
    result = subprocess.run(isolated_command(module, handler, mounts),
                            input=codec.canonical(request),
                            capture_output=True, timeout=60, check=False)
    require(result.returncode == 0, "isolated native signer did not start")
    response = codec.loads(result.stdout)
    if 'error' in response:
        raise ValueError(response['error'])
    return response['signatures']


def worker():
    try:
        result = {'signatures': _sign_inside()}
    except (OSError, ValueError, KeyError, TypeError) as error:
        result = {'error': str(error)}
    sys.stdout.buffer.write(codec.canonical(result))


def export_public(custody, output):
    """Emit a fresh immutable snapshot of public role scopes and signed instructions."""
    output = Path(output)
    require(not output.exists(), "select a new public snapshot directory")
    scopes, receipts, decisions, successors, intents, policies = {}, {}, {}, {}, {}, {}
    amendments, scientific = {}, {}
    for actor in sorted(ACTORS):
        directory = Path(custody) / actor
        if not (directory / "scope.json").is_file():
            continue
        scope = wallet.read_json(directory / "scope.json")
        require(scope["actor"] == actor, "wrong enrolled role in the custody manifest")
        scopes[actor] = scope
        approved = directory / "approved"
        if (approved / "evaluation-contract.json").is_file():
            policies[actor] = wallet.read_json(approved / "evaluation-contract.json")
        for path in approved.glob("review-*.json"):
            item = wallet.read_json(path)
            require(path.name == "review-" + fingerprint(item["native_input"]) + ".json", "review locator differs")
            decisions.setdefault(actor, {})[fingerprint(item["native_input"])] = item
        for path in approved.glob("asset-*.json"):
            item = wallet.read_json(path)
            require(path.name == "asset-" + fingerprint(item) + ".json", "asset approval locator differs")
            intents.setdefault(actor, {})[fingerprint(item)] = item
        if (approved / "successor-amendment.json").is_file():
            amendments[actor]=wallet.read_json(approved/"successor-amendment.json")
        if (approved/"scientific-result.json").is_file():
            scientific[actor]=wallet.read_json(approved/"scientific-result.json")
        if (directory/"journal/scientific/FC-S.json").is_file():
            scientific[actor]=wallet.read_json(directory/"journal/scientific/FC-S.json")
        if (approved / "successor.json").exists():
            successors[actor] = wallet.read_json(approved / "successor.json")
        for path in sorted((directory / "journal").glob("*.json")):
            item = wallet.read_json(path)
            # Exact field allowlists also exclude all keyring and credential material.
            require(set(item) == {"statement", "receipt_signatures", "native_signatures"} and
                    item["statement"]["actor"] == actor and item["statement"]["scope_sha256"] == fingerprint(scope),
                    "unexpected role journal entry")
            receipts.setdefault(actor, {})[str(item["statement"]["nonce"])] = item
    require(scopes, "no initialized economic roles")
    output.mkdir(mode=0o700)
    for name, entries in (("scopes", scopes), ("decisions", decisions), ("successors", successors), ("intents", intents), ("evaluation-policies", policies), ("successor-amendments",amendments),("scientific-decisions",scientific)):
        wallet.write_json(output / (name + ".json"), entries)
    # One record file per action keeps native bounded-document limits even for many block signatures.
    for actor, rows in receipts.items():
        for nonce, item in rows.items():
            wallet.write_json(output / "receipts" / actor / f"{int(nonce):08d}.json", item)
    return {actor: fingerprint(scope) for actor, scope in scopes.items()}
