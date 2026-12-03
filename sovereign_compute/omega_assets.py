"""Native Ω Assets, portable inspection and exact unsigned wallet intents."""

from hashlib import sha384, sha3_384
from os import fdopen, fstat
from pathlib import Path
import re
from stat import S_ISREG

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet_storage import regular_fd

from . import native, native_jobs, native_sdk, omega_commerce, omega_protocol, proof_bundle


SCHEMA = "sovereign.omega-asset.v1"
PROOF = "sovereign.omega-asset-proof.v1"
FUEL = 1200
METADATA_BYTES = 16 * 1024
EXTENSION = re.compile(r"[a-z][a-z0-9-]{0,31}\.[a-z][a-z0-9_.-]{0,63}\Z")
OPS = {"offer-transfer": 1, "acquire": 2, "offer-licence": 3, "accept-licence": 4,
       "revoke-licence": 5, "operate": 6, "retire": 7}
COMMERCIAL = {"quote-licence": omega_commerce.OFFER, "buy-licence": omega_commerce.BUY,
              "cancel-quote": omega_commerce.CANCEL}
RIGHTS = {"operate": 1, "modify": 2, "reproduce": 4, "distribute": 8}


def metadata_commitment(document):
    required = {"schema", "type", "version", "implementation", "rights"}
    optional = {"capabilities", "provenance", "qualification", "requirements", "dependencies", "arrangements", "predecessor", "extensions"}
    _object(document, label="Ω Asset description")
    if document.get("schema") != SCHEMA or not required <= set(document) <= required | optional:
        raise LedgerError("unsupported Ω Asset description")
    _identifier(document["type"], "asset type")
    _identifier(document["version"], "implementation version")
    for name in ("implementation", "rights"):
        native.commitment(document[name])
    for name in ("provenance", "arrangements"):
        if name in document:
            _ordered(document[name], native.commitment, name)
    for name in ("capabilities", "requirements"):
        if name in document:
            _ordered(document[name], lambda value: _identifier(value, "capability name"), name)
    if "predecessor" in document:
        native.commitment(document["predecessor"])
    if "dependencies" in document:
        _ordered(document["dependencies"], native.commitment, "dependencies")
    if "qualification" in document:
        claim = _object(document["qualification"], {"job", "spec", "evidence"}, "qualification source")
        native_jobs.job_identifier(claim["job"], "certified Job name")
        native.commitment(claim["spec"])
        native.commitment(claim["evidence"])
    if "extensions" in document:
        extensions = _object(document["extensions"], label="Ω Asset extensions")
        if any(EXTENSION.fullmatch(key) is None for key in extensions):
            raise LedgerError("extension names require a namespace")
    if len(canonical(document)) > METADATA_BYTES:
        raise LedgerError("Ω Asset description exceeds the bounded format")
    return digest("sovereign-omega-asset-description-v1", document)


def _ordered(items, check, name):
    if type(items) is not list or len(items) > 32:
        raise LedgerError(f"provide a bounded {name} list")
    parsed = [check(item) for item in items]
    if parsed != sorted(set(parsed)):
        raise LedgerError(f"{name} must be unique and ordered")


def artifact_commitment(path):
    left, right = sha384(), sha3_384()
    with fdopen(regular_fd(Path(path)), "rb") as file:
        start = fstat(file.fileno())
        if not S_ISREG(start.st_mode) or not 0 < start.st_size <= 16 * 1024 * 1024:
            raise LedgerError("artifact must be a bounded regular file")
        remaining = start.st_size
        while remaining:
            chunk = file.read(min(65536, remaining))
            if not chunk:
                raise LedgerError("artifact changed while reading")
            remaining -= len(chunk)
            left.update(chunk)
            right.update(chunk)
        if file.read(1) or fstat(file.fileno()).st_mtime_ns != start.st_mtime_ns:
            raise LedgerError("artifact changed while reading")
    return left.hexdigest() + ":" + right.hexdigest()


def asset_id(chain, contract):
    return digest("sovereign-omega-native-id-v1", [native.commitment(chain), _integer(contract, 1, label="contract ID")])


def _chain_profile(genesis, chain, config):
    config = config or {}
    if (config.get("profile") not in (native.STRICT_PROFILE, native.COMMERCE_PROFILE)
            or ("financial_authority" in genesis) != (config["profile"] == native.COMMERCE_PROFILE)
            or config.get("omega_assets") != omega_protocol.PROFILE or digest("genesis", genesis) != chain):
        raise LedgerError("the pinned chain did not enable immutable Ω Assets")


def _target(ledger, contract):
    _chain_profile(ledger.genesis, ledger.chain_id, ledger.compute_config())
    compute = ledger.state["compute"]
    key = str(_integer(contract, 1, native.storage_contract_limit(compute), "asset contract"))
    record = compute["contracts"].get(key)
    if not record or not omega_protocol.descriptor(record["module"]) or record["epoch"] != 1:
        raise LedgerError("no certified Ω Asset at the selected contract")
    return record


def _actor(ledger, account):
    entry = ledger.state["accounts"].get(_identifier(account, "native principal"))
    if entry is None:
        raise LedgerError("the selected principal has no verified native account")
    return entry["compute_id"]


def terms(rights, until, *, exclusive, revocable):
    if type(rights) is not list or not rights or any(type(name) is not str or name not in RIGHTS for name in rights):
        raise LedgerError("select named digital rights")
    if len(set(rights)) != len(rights) or type(exclusive) is not bool or type(revocable) is not bool:
        raise LedgerError("rights and licence flags must be explicit")
    if exclusive and rights != ["operate"]:
        raise LedgerError("exclusive mode applies to operating permission")
    expiry = _integer(until, 1, MAX_INT // 64, "exclusive expiry block")
    return expiry * 64 + sum(RIGHTS[name] for name in rights) + 16 * exclusive + 32 * revocable


def decode_terms(packed):
    expiry, flags = divmod(packed, 64)
    return {"expires": expiry, "rights": [right for right, bit in RIGHTS.items() if flags & bit],
            "exclusive": bool(flags & 16), "revocable": bool(flags & 32)}


def _word(record, number):
    return record["words"].get(str(number), 0)


def _view(record, height, principal=None):
    owner = _word(record, 1) or record["owner"]
    exclusive = _word(record, 6)
    if exclusive and decode_terms(_word(record, 34 + 4 * exclusive))["expires"] <= height:
        exclusive = 0
    result = {"issuer_id": record["owner"], "owner_id": owner, "ownership_revision": _word(record, 2) + 1,
              "offered_to_id": _word(record, 3) or None, "retired": bool(_word(record, 4)),
              "exclusive_operator_id": exclusive or None}
    if principal is not None:
        codec = decode_terms(_word(record, 34 + 4 * principal))
        active = codec["expires"] > height and not result["retired"]
        enabled = not result["retired"] and (principal == exclusive if exclusive else principal == owner
                                              or active and "operate" in codec["rights"])
        offered = _word(record, 32 + 4 * principal)
        result["principal"] = {"id": principal, "licence": codec, "licence_active": active,
            "can_operate": enabled, "operation_sequence": _word(record, 35 + 4 * principal),
            "offer": decode_terms(offered) if offered else None, "offer_terms": offered,
            "offer_revision": _word(record, 33 + 4 * principal)}
    return result


def prepare(ledger, actor, action, contract, values, *, fee_sponsor=None):
    _chain_profile(ledger.genesis, ledger.chain_id, ledger.compute_config())
    principal = _actor(ledger, actor)
    compute = ledger.state["compute"]
    _integer(contract, 1, native.storage_contract_limit(compute), "asset contract")
    def propose(action_name, inputs):
        return native_sdk.proposal(ledger, actor, action_name, inputs, fee_sponsor=fee_sponsor)

    if action == "register":
        document = _object(values, {"description"}, "asset registration")["description"]
        module = omega_protocol.make_module(metadata_commitment(document))
        proposal = propose("deploy", {"contract": contract, "module": module})
    elif action == "invalidate-qualification":
        asset = _target(ledger, contract)
        _object(values, {"description", "reason"}, "qualification invalidation evidence")
        proposal = propose(omega_commerce.INVALIDATE,
                                       {"contract": contract, "code": asset["code"], "epoch": asset["epoch"], **values})
    elif action in COMMERCIAL:
        asset = _target(ledger, contract)
        target = {"contract": contract, "code": asset["code"], "epoch": asset["epoch"]}
        if action == "quote-licence":
            payment = omega_commerce.payment_fields(values)
            _object(values, {"recipient", "rights", "until", "exclusive", "revocable", "price", "deadline"} | payment,
                    "commercial licence offer")
            target.update({key: values[key] for key in payment})
            target.update(buyer=_actor(ledger, values["recipient"]), amount=values["price"], deadline=values["deadline"],
                          terms=terms(values["rights"], values["until"], exclusive=values["exclusive"], revocable=values["revocable"]))
        elif action == "buy-licence":
            _object(values, {"quote"}, "commercial licence purchase")
            exact = _object(values["quote"], set(omega_commerce.FIELDS) | omega_commerce.payment_fields(values["quote"]), "exact reviewed quote")
            target.update(buyer=principal, **exact)
        else:
            _object(values, {"recipient"}, "commercial licence cancellation")
            buyer = _actor(ledger, values["recipient"])
            target.update(buyer=buyer, sequence=omega_commerce.quote(asset, buyer)["sequence"])
        proposal = propose(COMMERCIAL[action], target)
    else:
        if action not in OPS:
            raise LedgerError("unknown Ω Asset action")
        asset = _target(ledger, contract)
        view = _view(asset, ledger.height, principal)
        revision = view["ownership_revision"]
        if action == "offer-transfer":
            target = _object(values, {"recipient"}, "ownership offer")["recipient"]
            a, b = (0 if target is None else _actor(ledger, target)), revision
        elif action == "acquire":
            _object(values, set(), "ownership acceptance")
            a, b = revision, view["owner_id"]
        elif action == "offer-licence":
            _object(values, {"recipient", "rights", "until", "exclusive", "revocable"}, "licence offer")
            a = _actor(ledger, values["recipient"])
            b = terms(values["rights"], values["until"], exclusive=values["exclusive"], revocable=values["revocable"])
        elif action == "accept-licence":
            _object(values, {"exact_terms"}, "licence acceptance")
            a, b = _integer(values["exact_terms"], 1, label="reviewed terms"), revision
        elif action == "revoke-licence":
            _object(values, {"recipient"}, "licence revocation")
            a = _actor(ledger, values["recipient"])
            b = _word(asset, 34 + 4 * a)
        elif action == "operate":
            _object(values, {"capability"}, "operating intent")
            a, b = view["principal"]["operation_sequence"] + 1, _integer(values["capability"], 1, label="operating capability")
        else:
            _object(values, set(), "asset retirement")
            a, b = revision, 0
        proposal = propose("invoke", {"contract": contract, "code": asset["code"],
            "epoch": 1, "value": 0, "dependencies": {}, "call": {"operation": OPS[action], "args": [a, b, 0], "fuel": FUEL}})
    body = ledger.transaction("compute", actor, proposal["payload"], valid_for=1)
    preview = native_sdk.simulate(ledger, body)
    if preview["execution"]["status"] != "committed":
        raise LedgerError("the verified head refuses this Ω Asset action")
    return {"authority": "unsigned-only", "proposal": proposal, "simulation": preview}


def prove(ledger, contract, document):
    record = _target(ledger, contract)
    if metadata_commitment(document) != omega_protocol.descriptor(record["module"]):
        raise LedgerError("description does not match the sealed registration")
    selected = [["contracts", str(contract)]]
    claim = document.get("qualification")
    from . import ordinary_job_archive
    if claim and ordinary_job_archive.lookup(ledger._state["compute"], claim["job"]) is not None:
        selected.append(["jobs", claim["job"]])
    return {"schema": PROOF, "contract": contract, "description": document,
            "selection": selected, "bundle": proof_bundle.create(ledger, selected)}


def verify(proof, *, genesis, pins, principal=None):
    _object(proof, {"schema", "contract", "description", "selection", "bundle"}, "Ω Asset proof")
    _object(pins, {"chain_id", "height", "tip", "root"}, "independent certified pins")
    native.commitment(pins["tip"])
    height = _integer(pins["height"], 1, label="verified asset height")
    contract = _integer(proof["contract"], 1, label="asset contract")
    if proof["schema"] != PROOF:
        raise LedgerError("unknown Ω Asset proof version")
    document = proof["description"]
    commitment = metadata_commitment(document)
    target = ["contracts", str(contract)]
    claim = document.get("qualification")
    selection = proof["selection"]
    base_selection = [target]
    if selection != base_selection and (not claim or selection != base_selection + [["jobs", claim["job"]]]):
        raise LedgerError("proof does not select the exact asset and optional evidence")
    entries = proof_bundle.verify(proof["bundle"], pins["root"], selection)
    from cryptogenesis.profile_progression import active_config

    config = active_config(genesis, proof["bundle"]["manifest"]["metadata"])
    _chain_profile(genesis, pins["chain_id"], config)
    job = entries[1]["value"] if len(entries) == 2 else None
    return certified_view(pins["chain_id"], height, config, contract, document, commitment,
                          entries[0]["value"], job, principal)


def certified_view(chain_id, height, config, contract, document, commitment, record, job, principal):
    """Decode the same sealed record from a verified proof or independently replayed native state."""
    claim = document.get("qualification")
    if (record["epoch"] != 1 or omega_protocol.descriptor(record["module"]) != commitment
            or record["code"] != digest("sovereign-compute-module-v1", record["module"])):
        raise LedgerError("asset description, template, or epoch differs from the certified record")
    qualification = "unestablished"
    if job is not None and claim is not None:
        if job["status"] == "settled" and (job["spec"], job["evidence"]) == (claim["spec"], claim["evidence"]):
            qualification = "exact-settled-job"
    principal = _integer(principal, 1, label="native principal ID") if principal is not None else None
    view = _view(record, height, principal)
    if omega_commerce.enabled(config):
        invalidated = record["words"].get(omega_commerce.INVALIDATED_WORD)
        if invalidated:
            qualification = "invalidated"
            view["qualification_invalidated_at"] = invalidated
        if principal is not None:
            recorded = omega_commerce.quote(record, principal)
            active = (not invalidated and not view["retired"] and recorded["seller"] == view["owner_id"]
                      and recorded["revision"] == view["ownership_revision"] and recorded["deadline"] > height)
            view["principal"]["paid_quote"] = recorded if active else None
    return {"id": asset_id(chain_id, contract), "contract": contract, "commitment": commitment,
            "description": document, "qualification": qualification, "height": height, **view}


def inspect(ledger, contract, document, *, account=None):
    pins = {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip, "root": ledger.state_commitment()}
    return verify(prove(ledger, contract, document), genesis=ledger.genesis, pins=pins,
                  principal=_actor(ledger, account) if account is not None else None)


def review(ledger, payload):
    """Translate the exact signed fields for the consent screen."""
    if (ledger.compute_config() or {}).get("omega_assets") != omega_protocol.PROFILE:
        return {}
    action, details = payload["action"], payload["input"]
    if action == omega_commerce.INVALIDATE:
        return {"omega_action": "invalidate-qualification", "omega_identity": asset_id(ledger.chain_id, details["contract"]),
                "omega_commitment": metadata_commitment(details["description"]), "omega_reason": details["reason"]}
    if action in omega_commerce.ACTIONS:
        contract = _target(ledger, details["contract"])
        accounts = {data["compute_id"]: who for who, data in ledger.state["accounts"].items()}
        name = next(name for name, native_action in COMMERCIAL.items() if native_action == action)
        quoted = details if action != omega_commerce.CANCEL else omega_commerce.quote(contract, details["buyer"])
        licence = decode_terms(quoted["terms"])
        payment = {key: str(quoted[key]) for key in omega_commerce.payment_fields(quoted)}
        return {**payment, "omega_payment_asset": "lot" if payment else "native",
                "omega_action": name, "omega_identity": asset_id(ledger.chain_id, details["contract"]),
                "omega_commitment": omega_protocol.descriptor(contract["module"]), "recipient": accounts[details["buyer"]],
                "omega_from": accounts[quoted.get("seller", _view(contract, ledger.height)["owner_id"])],
                "omega_price": str(quoted["amount"]), "omega_deadline": str(quoted["deadline"]),
                "omega_sequence": str(quoted["sequence"]) if "sequence" in quoted else None,
                "omega_rights": licence["rights"], "omega_expiry": str(licence["expires"]),
                "omega_exclusive": licence["exclusive"], "omega_revocable": licence["revocable"]}
    if action == "deploy":
        commitment = omega_protocol.descriptor(details["module"])
        return {"omega_action": "register", "omega_commitment": commitment} if commitment else {}
    if action not in ("invoke", "agent_invoke"):
        return {}
    contract = ledger.state["compute"]["contracts"].get(str(details["contract"]))
    if not contract or not omega_protocol.descriptor(contract["module"]):
        return {}
    operation = details["call"]["operation"]
    name = next(label for label, number in OPS.items() if number == operation)
    a, b, _ = details["call"]["args"]
    result = {"omega_action": name, "omega_identity": asset_id(ledger.chain_id, details["contract"])}
    accounts = {data["compute_id"]: who for who, data in ledger.state["accounts"].items()}
    if name in ("offer-transfer", "offer-licence", "revoke-licence") and a:
        result["recipient"] = accounts[a]
    if name == "acquire":
        result["omega_from"] = accounts[b]
    if name in ("offer-licence", "accept-licence", "revoke-licence"):
        info = decode_terms(a if name == "accept-licence" else b)
        result.update(omega_rights=info["rights"], omega_expiry=str(info["expires"]),
                      omega_exclusive=info["exclusive"], omega_revocable=info["revocable"])
    if name == "operate":
        result.update(omega_capability=str(b), omega_sequence=str(a))
    return result
