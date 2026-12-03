"""Frontier Capture v1 terms, native Job wallet intents and certified settlement evidence."""

from argparse import ArgumentParser
from pathlib import Path
import re
from secrets import token_hex

from cryptogenesis.codec import MAX_BYTES, canonical, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet import read_json

from . import ordinary_job_archive
from . import native, native_jobs, native_sdk
from .workflow import Workbench


ROUTE = "native-jobs-v1"
BOUND_ROUTE = "native-jobs-sponsor-bound-v1"
REWARDS = ("FC-D", "FC-I", "FC-C", "FC-S")
AGREEMENT = "sovereign.frontier-capture-agreement.v1"
EVIDENCE = "sovereign.frontier-capture-evidence.v1"
VERDICT = "sovereign.frontier-capture-verdict.v1"
POLICY = "sovereign.frontier-capture-policy.v1"
RIGHTS = "sovereign.frontier-capture-rights.v1"
CERTIFICATE = "sovereign.frontier-capture-certificate.v1"
REFUND_CERTIFICATE = "sovereign.frontier-capture-refund-certificate.v1"
VERIFICATION = "sovereign.frontier-capture-verified.v1"
REFUND_VERIFICATION = "sovereign.frontier-capture-refund-verified.v1"
FRONTIER_HANDOFF = "frontier.capture-private-handoff.v1"
SOURCE = re.compile(r"[a-f0-9]{40}")
PRINCIPALS = ("sponsor", "worker", "reviewer", "arbiter")
TERMS = ("worker", "reviewer", "arbiter", "amount", "expires")
SLOT = ("chain_id", "opportunity", "reward_class", "milestone", "sponsor")
AGREEMENT_FIELDS = set(PRINCIPALS) | set(TERMS) | set(SLOT) | {
    "schema", "route", "source", "revision", "policy", "rights", "dependencies",
}
EVIDENCE_PINS = {"agreement", "artifact", "inputs", "outputs", "measurements", "costs",
                 "adverse", "attribution", "availability"}
POLICY_PINS = {"criterion", "baseline", "method", "trust", "disputes"}
RIGHTS_PINS = {"attribution", "licence", "operations", "ownership", "revenue"}
PHASES = ("commission", "submit", "review", "dispute", "accept", "settle", "cancel", "refund")
MAX_DEPENDENCIES = 16


def _hash(kind, document):
    return digest(f"sovereign-frontier-capture-{kind}-v1", document)


def _pins(document, fields):
    for field in fields:
        native.commitment(document[field])


def _schema(document, schema, fields):
    _object(document, fields | {"schema"}, schema)
    if document["schema"] != schema:
        raise LedgerError("unsupported Frontier Capture document version")


def _source(value):
    if type(value) is not str or SOURCE.fullmatch(value) is None:
        raise LedgerError("select the exact Frontier Capture source revision")
    return value


def opportunity_id(namespace, name, origin):
    """Keep opportunity identity stable as independently referenced revisions accumulate."""
    return _hash("opportunity", {"namespace": _identifier(namespace, "opportunity namespace"),
                                 "name": _identifier(name, "opportunity name"),
                                 "origin": native.commitment(origin)})


def revision_id(opportunity, previous, material):
    return _hash("revision", {"opportunity": native.commitment(opportunity),
                              "previous": None if previous is None else native.commitment(previous),
                              "material": native.commitment(material)})


def policy_id(document):
    _schema(document, POLICY, POLICY_PINS | {"classes", "limits"})
    classes = document["classes"]
    if (type(classes) is not list or not 1 <= len(classes) <= 6
            or any(type(item) is not str or item not in "ABCDEF" or len(item) != 1 for item in classes)
            or classes != sorted(set(classes))):
        raise LedgerError("select ordered distinct evidence classes A through F")
    _pins(document, POLICY_PINS)
    limits = _object(document["limits"], {"evidence_bytes", "verification_cpu_ms"}, "review limits")
    _integer(limits["evidence_bytes"], 1, MAX_BYTES, "evidence bytes")
    _integer(limits["verification_cpu_ms"], 1, label="verification CPU milliseconds")
    return _hash("policy", document)


def rights_id(document):
    _schema(document, RIGHTS, RIGHTS_PINS | {"mode", "asset"})
    if document["mode"] not in ("public", "controlled"):
        raise LedgerError("choose public or controlled evidence disclosure terms")
    _pins(document, RIGHTS_PINS)
    if document["asset"] is not None:
        native.commitment(document["asset"])
    return _hash("rights", document)


def agreement_id(document):
    _schema(document, AGREEMENT, AGREEMENT_FIELDS - {"schema"})
    if document["route"] not in (ROUTE, BOUND_ROUTE) or document["reward_class"] not in REWARDS:
        raise LedgerError("unsupported Frontier Capture funding route or reward class")
    _source(document["source"])
    _pins(document, ("chain_id", "opportunity", "revision", "policy", "rights"))
    _identifier(document["milestone"], "milestone")
    if len({_identifier(document[key], key) for key in PRINCIPALS}) != len(PRINCIPALS):
        raise LedgerError("sponsor, worker, reviewer and arbiter must be distinct native accounts")
    _integer(document["amount"], 1, label="funded principal")
    _integer(document["expires"], 1, label="native review deadline")
    dependencies = document["dependencies"]
    if type(dependencies) is not list or len(dependencies) > MAX_DEPENDENCIES:
        raise LedgerError("select a bounded list of dependency commitments")
    for predecessor in dependencies:
        native.commitment(predecessor)
    if dependencies != sorted(set(dependencies)):
        raise LedgerError("dependencies must be sorted and distinct")
    return _hash("agreement", document)


def entitlement_id(document):
    agreement_id(document)
    return _hash("entitlement", {key: document[key] for key in SLOT})


def job_id(document):
    """Select the native Job key for the funding route signed into the agreement."""
    slot = entitlement_id(document)[:64]
    return native_jobs.bound_id(document["sponsor"], slot) if document["route"] == BOUND_ROUTE else slot


def new_salt():
    """Generate a private 256-bit disclosure salt using the operating system RNG."""
    return token_hex(32)


def evidence_id(agreement, document, salt):
    _schema(document, EVIDENCE, EVIDENCE_PINS | {"retention"})
    _pins(document, EVIDENCE_PINS)
    if document["agreement"] != agreement_id(agreement):
        raise LedgerError("evidence differs from the prospectively commissioned terms")
    if type(salt) is not str or native.TXID.fullmatch(salt) is None or salt == "0" * 64:
        raise LedgerError("choose a nonzero 256-bit lowercase hex disclosure salt")
    if document["retention"] is not None or agreement["reward_class"] == "FC-S":
        native.commitment(document["retention"])
    return _hash("evidence", {"evidence": document, "salt": salt})


def verdict_id(agreement, evidence, document):
    _schema(document, VERDICT, {"agreement", "evidence", "policy", "review", "reviewer", "approve"})
    _pins(document, ("agreement", "evidence", "policy", "review"))
    if ((document["agreement"], document["evidence"], document["policy"])
            != (agreement_id(agreement), native.commitment(evidence), agreement["policy"])
            or document["reviewer"] not in (agreement["reviewer"], agreement["arbiter"])
            or type(document["approve"]) is not bool):
        raise LedgerError("verdict differs from commissioned terms, evidence, or reviewer")
    return _hash("verdict", document)


def _terms(agreement):
    return {**{key: agreement[key] for key in TERMS}, "spec": agreement_id(agreement)}


def _commission(agreement):
    terms = {"job": job_id(agreement), **_terms(agreement)}
    if agreement["route"] == BOUND_ROUTE:
        terms["capture_slot"] = entitlement_id(agreement)[:64]
    return terms


def _job(ledger, agreement):
    job = ordinary_job_archive.lookup(ledger._state.get("compute", {}), job_id(agreement))
    if (job is None or any(key in job for key in ("meter", "capital", "milestone"))
            or job["sponsor"] != agreement["sponsor"]
            or (agreement["route"] == BOUND_ROUTE and job.get("capture_slot") != entitlement_id(agreement)[:64])
            or any(job[key] != value for key, value in _terms(agreement).items())):
        raise LedgerError("certified native Job differs from the frozen Frontier Capture terms")
    return job


def prepare(ledger, agreement, phase, *, evidence=None, salt=None, verdict=None, challenge=None, actor=None):
    """Simulate the exact unsigned native wallet action at a verified head."""
    agreement_id(agreement)
    if agreement["chain_id"] != ledger.chain_id or phase not in PHASES:
        raise LedgerError("wallet phase or certified chain differs from the agreement")
    if ((evidence is not None or salt is not None) and phase not in ("submit", "review", "accept")
            or verdict is not None and phase not in ("review", "accept")
            or challenge is not None and phase != "dispute"):
        raise LedgerError("the selected phase cannot consume the supplied disclosure")
    roles = {"commission": "sponsor", "submit": "worker", "accept": "sponsor", "cancel": "worker"}
    role = roles.get(phase, "sponsor")
    job = None if phase == "commission" else _job(ledger, agreement)
    if phase == "review":
        role = "arbiter" if job["status"] == "disputed" else "reviewer"
    principal = agreement[role] if actor is None else _identifier(actor, "native signing principal")
    allowed = {agreement[role]}
    if phase in ("dispute", "settle", "refund"):
        allowed.add(agreement["worker"])
    if principal not in allowed:
        raise LedgerError("actor cannot prepare that phase of the agreement")

    inputs = {"job": job_id(agreement)}
    if phase == "commission":
        inputs = _commission(agreement)
    elif phase in ("submit", "review", "accept"):
        committed = evidence_id(agreement, evidence, salt)
        inputs.update(spec=job["spec"], evidence=committed)
        if phase in ("review", "accept"):
            inputs["verdict"] = verdict_id(agreement, committed, verdict)
        if phase == "review":
            if verdict["reviewer"] != principal:
                raise LedgerError("verdict must name the native review signer")
            inputs["approve"] = verdict["approve"]
        elif phase == "accept" and not verdict["approve"]:
            raise LedgerError("a negative verdict has no authorized entitlement")
    elif phase == "dispute":
        inputs["challenge"] = native.commitment(challenge)
    return Workbench._prepare(ledger, principal, "job_" + phase, inputs)["proposal"]


def prepare_handoff(ledger, packet):
    """Translate a private FRONTIER draft into a native unsigned submission."""
    _schema(packet, FRONTIER_HANDOFF, {"stage", "sovereign_status", "commercial_status", "agreement", "evidence",
                                      "salt", "agreement_id", "entitlement_id", "native_job_id", "evidence_commitment",
                                      "local", "flywheel"})
    if (packet["stage"], packet["sovereign_status"], packet["commercial_status"]) != (
            "PRIVATE_DRAFT", "UNVERIFIED", "UNVERIFIED"):
        raise LedgerError("choose an unsigned private FRONTIER draft")
    _object(packet["local"], label="local FRONTIER annotations")
    if packet["flywheel"] is not None:
        flywheel = _object(packet["flywheel"], {"record", "sha256"}, "local Flywheel annotations")
        _object(flywheel["record"], label="local Flywheel record")
        if type(flywheel["sha256"]) is not str or native.TXID.fullmatch(flywheel["sha256"]) is None:
            raise LedgerError("local Flywheel annotations require a SHA-256 string")
    agreement, evidence, salt = (packet[key] for key in ("agreement", "evidence", "salt"))
    identity = entitlement_id(agreement)
    if (packet["agreement_id"], packet["entitlement_id"], packet["native_job_id"], packet["evidence_commitment"]) != (
            agreement_id(agreement), identity, identity[:64], evidence_id(agreement, evidence, salt)):
        raise LedgerError("FRONTIER handoff commitments disagree with the actual terms and private opening")
    return prepare(ledger, agreement, "submit", evidence=evidence, salt=salt)


def _head(ledger):
    return {"chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip,
            "state_root": ledger.state_commitment()}


def _review_inputs(data, verdict, approve):
    return {**data, "verdict": verdict, "approve": approve}


def _transaction(history, location, phase, actors, inputs):
    from cryptogenesis.submission import transaction_id

    _object(location, {"height", "transaction"}, f"{phase} reference")
    height = _integer(location["height"], 1, history.ledger.height, f"{phase} height")
    tx = location["transaction"]
    if type(tx) is not str or native.TXID.fullmatch(tx) is None:
        raise LedgerError(f"{phase} must name a native transaction ID")
    block = history.blocks[height - 1]["body"]
    if block["height"] != height or block["chain_id"] != history.ledger.chain_id:
        raise LedgerError("referenced block differs from the verified chain")
    for position, item in enumerate(block["transactions"]):
        body = item["body"]
        if body["kind"] != "compute" or body["actor"] not in actors or transaction_id(item) != tx:
            continue
        payload = body["payload"]
        if payload["action"] == "job_" + phase and (inputs(payload["input"]) if callable(inputs) else payload["input"] == inputs):
            payer = payload.get("fee_sponsor", {}).get("account", body["actor"])
            return (height, position), payer, payload["fee"]
        break
    raise LedgerError(f"the signed native {phase} transaction does not match the certificate")


def _verify_no_prior_review(history, identity, submitted, disputed):
    # The signed Job review deadline bounds this interval. Ordinary certificates do not scan it.
    for height in range(submitted[0], disputed[0] + 1):
        entries = history.blocks[height - 1]["body"]["transactions"]
        for position, entry in enumerate(entries):
            if not submitted < (height, position) < disputed:
                continue
            body = entry["body"]
            if body["kind"] == "compute" and body["payload"]["action"] == "job_review" and (
                    body["payload"]["input"]["job"] == identity):
                raise LedgerError("certificate omits the prior signed review and its fee")


def certificate(history, agreement, evidence, salt, verdict, transactions, *, challenge=None):
    """Build a portable settled certificate from previously verified native history."""
    packet = {"schema": CERTIFICATE, "agreement": agreement, "evidence": evidence, "salt": salt,
              "verdict": verdict, "transactions": transactions, "challenge": challenge,
              "proof": native_sdk.record_proof(history.ledger, "jobs", job_id(agreement))}
    verify(history, _head(history.ledger), agreement["source"], packet)
    return packet


def refund_certificate(history, trusted_head, trusted_source, agreement, transactions):
    """Build a refund certificate without disclosing the underlying evidence."""
    packet = {"schema": REFUND_CERTIFICATE, "agreement": agreement, "transactions": transactions,
              "proof": native_sdk.record_proof(history.ledger, "jobs", job_id(agreement))}
    verify(history, trusted_head, trusted_source, packet)
    return packet


def verify(history, trusted_head, trusted_source, packet, *, policy=None, rights=None):
    """Authenticate native settlement or a sponsor refund against independently selected pins."""
    from qualification.native_history import NativeHistory

    _object(trusted_head, {"chain_id", "height", "block_id", "state_root"}, "trusted native checkpoint")
    _pins(trusted_head, ("chain_id", "block_id", "state_root"))
    _integer(trusted_head["height"], 1, label="trusted native height")
    fields = {"agreement", "transactions", "proof"}
    is_refund = _object(packet, label="Frontier Capture certificate").get("schema") == REFUND_CERTIFICATE
    if is_refund:
        _schema(packet, REFUND_CERTIFICATE, fields)
    else:
        _schema(packet, CERTIFICATE, fields | {"evidence", "salt", "verdict", "challenge"})
    if (not isinstance(history, NativeHistory) or _head(history.ledger) != trusted_head
            or len(history.blocks) != history.ledger.height):
        raise LedgerError("verify the native history to the independently selected checkpoint first")
    agreement = packet["agreement"]
    agreement_id(agreement)
    if (agreement["chain_id"], agreement["source"]) != (
            history.ledger.chain_id, _source(trusted_source)):
        raise LedgerError("certificate differs from the independently selected chain or source")
    if ((policy is not None and policy_id(policy) != agreement["policy"])
            or (rights is not None and rights_id(rights) != agreement["rights"])):
        raise LedgerError("disclosed policy or rights differ from the funded terms")
    identity = job_id(agreement)
    job = native_sdk.verify_record_proof(packet["proof"], trusted_head["state_root"], "jobs", identity)
    if job != _job(history.ledger, agreement):
        raise LedgerError("native Job proof differs from the certified agreement record")
    if is_refund:
        return _verify_refund(history, trusted_head, packet, identity, job)

    evidence = evidence_id(agreement, packet["evidence"], packet["salt"])
    verdict = verdict_id(agreement, evidence, packet["verdict"])
    challenge = packet["challenge"]
    sponsor, worker = agreement["sponsor"], agreement["worker"]
    expected_reviewer = agreement["reviewer" if challenge is None else "arbiter"]
    if not packet["verdict"]["approve"] or packet["verdict"]["reviewer"] != expected_reviewer:
        raise LedgerError("settlement requires the final authorized affirmative verdict")
    if (job["status"], job["escrow"], job["reason"], job["evidence"], job["verdict"], job["challenge"]) != (
            "settled", 0, "accepted", evidence, verdict, challenge):
        raise LedgerError("native Job record does not verify the settled entitlement")

    data = {"job": identity, "spec": job["spec"], "evidence": evidence}
    ordering = [("commission", "commission", {sponsor}, _commission(agreement)),
                ("submit", "submit", {worker}, data)]
    references = _object(packet["transactions"], label="Frontier Capture transaction references")
    if challenge is not None:
        native.commitment(challenge)
        if "earlier_review" in references:
            def earlier_review(inputs):
                _object(inputs, set(data) | {"approve", "verdict"}, "earlier signed review")
                return (all(inputs[key] == value for key, value in data.items())
                        and type(inputs["approve"]) is bool and native.commitment(inputs["verdict"]) != verdict)

            ordering.append(("earlier_review", "review", {agreement["reviewer"]}, earlier_review))
        ordering.append(("dispute", "dispute", {worker, sponsor}, {"job": identity, "challenge": challenge}))
    ordering.extend((("review", "review", {expected_reviewer}, _review_inputs(data, verdict, True)),
                     ("accept", "accept", {sponsor}, {**data, "verdict": verdict}),
                     ("settle", "settle", {worker, sponsor}, {"job": identity})))
    if set(references) != {key for key, *_ in ordering}:
        raise LedgerError("certificate omits or adds a native phase reference")
    previous, fees, locations = (0, -1), {}, {}
    for key, phase, actors, inputs in ordering:
        location, payer, fee = _transaction(history, references[key], phase, actors, inputs)
        if previous >= location:
            raise LedgerError("native phase ordering conflicts with the agreement lifecycle")
        locations[key] = location
        previous = location
        fees[payer] = fees.get(payer, 0) + fee
    if challenge is not None and "earlier_review" not in references:
        _verify_no_prior_review(history, identity, locations["submit"], locations["dispute"])

    return {"schema": VERIFICATION, "agreement": job["spec"], "entitlement": entitlement_id(agreement), "job": identity,
            "source": trusted_source, "head": dict(trusted_head), "status": "settled", "reward_class": agreement["reward_class"],
            "reviewer": expected_reviewer, "beneficiary": worker, "evidence": evidence, "settlement": references["settle"],
            "claims": {"submission": "certified", "evidence_opening": "authenticated", "technical_result": "review-attested",
                       "acceptance": "native-review-and-sponsor", "entitlement": "certified-funded", "settlement": "certified",
                       "external_economic_value": "unverified", "successor_improvement": "unverified"},
            "accounting": {"principal": job["amount"], "available": 0, "reserved": 0, "paid": job["amount"],
                           "authorized_costs": 0, "refunded": 0, "native_fees": str(sum(fees.values())),
                           "native_fees_by_payer": {payer: str(amount) for payer, amount in sorted(fees.items())}},
            "scope": "certified-native-acceptance-and-settlement"}


def _verify_refund(history, head, packet, identity, job):
    reason = job["reason"]
    if (job["status"] != "refunded" or job["escrow"] != 0
            or reason not in ("expired", "worker-cancelled")):
        raise LedgerError("native Job record does not verify a refund")
    agreement = packet["agreement"]
    sponsor, worker = agreement["sponsor"], agreement["worker"]
    phase, actors = ("refund", {sponsor, worker}) if reason == "expired" else ("cancel", {worker})
    refs = _object(packet["transactions"], {"commission", "resolution"}, "refund transaction references")
    commissioned, commission_payer, commission_fee = _transaction(
        history, refs["commission"], "commission", {sponsor}, _commission(agreement))
    resolved, resolution_payer, resolution_fee = _transaction(
        history, refs["resolution"], phase, actors, {"job": identity})
    if resolved <= commissioned:
        raise LedgerError("refund must follow the signed native commission")
    return {"schema": REFUND_VERIFICATION, "agreement": job["spec"], "entitlement": entitlement_id(agreement),
            "job": identity, "source": agreement["source"], "head": dict(head), "reward_class": agreement["reward_class"],
            "status": "refunded", "reason": reason, "refund_recipient": sponsor,
            "evidence_commitment": job["evidence"], "verdict_commitment": job["verdict"],
            "challenge_commitment": job["challenge"], "resolution": refs["resolution"],
            "accounting": {"principal": job["amount"], "available": 0, "reserved": 0, "paid": 0,
                           "authorized_costs": 0, "refunded": job["amount"],
                           "commission_fee": {"payer": commission_payer, "units": str(commission_fee)},
                           "resolution_fee": {"payer": resolution_payer, "units": str(resolution_fee)}},
            "scope": "certified-native-refund"}


def _load_history(folder, checkpoint):
    from qualification.native_history import NativeHistory, seal_reader

    history = NativeHistory(read_json(folder / "genesis.json"), checkpoint["chain_id"],
                            seal_reader(folder / "seals"), retain_blocks=False)
    reached, _ = history.advance(checkpoint["height"], checkpoint["block_id"])
    if _head(reached) != checkpoint:
        raise LedgerError("replay differs from the independently retained checkpoint")
    return history


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    build = commands.add_parser("prepare", help="prepare an unsigned native wallet intent")
    bridge = commands.add_parser("prepare-handoff", help="prepare a native submit intent from a private FRONTIER draft")
    check = commands.add_parser("verify", help="verify a settlement or refund certificate")
    refund = commands.add_parser("certify-refund", help="build a refund certificate from certified transactions")
    for command in (build, bridge, check, refund):
        command.add_argument("history", type=Path)
        command.add_argument("--head", type=Path, required=True, help="independently retained chain and terminal root")
    build.add_argument("agreement", type=Path)
    build.add_argument("phase", choices=PHASES)
    build.add_argument("--actor")
    for name in ("evidence", "verdict"):
        build.add_argument(f"--{name}", type=Path)
    build.add_argument("--salt-file", type=Path, help="protected JSON string containing the disclosure salt")
    build.add_argument("--challenge")
    bridge.add_argument("handoff", type=Path)
    check.add_argument("certificate", type=Path)
    check.add_argument("--source", required=True)
    check.add_argument("--policy", type=Path)
    check.add_argument("--rights", type=Path)
    refund.add_argument("agreement", type=Path)
    refund.add_argument("references", type=Path, help="JSON with commission and resolution transaction references")
    refund.add_argument("--source", required=True)
    args = parser.parse_args(argv)

    def document(path):
        return None if path is None else read_json(path)

    try:
        head = read_json(args.head)
        history = _load_history(args.history, head)
        if args.action == "prepare":
            result = prepare(history.ledger, read_json(args.agreement), args.phase, actor=args.actor,
                             evidence=document(args.evidence), salt=document(args.salt_file),
                             verdict=document(args.verdict), challenge=args.challenge)
        elif args.action == "prepare-handoff":
            result = prepare_handoff(history.ledger, read_json(args.handoff))
        elif args.action == "certify-refund":
            result = refund_certificate(history, head, args.source, read_json(args.agreement), read_json(args.references))
        else:
            result = verify(history, head, args.source, read_json(args.certificate),
                            policy=document(args.policy), rights=document(args.rights))
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
