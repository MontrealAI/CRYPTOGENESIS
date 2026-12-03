"""Certify prospective frontier rewards and a licensed operating right on a valueless chain."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from secrets import token_hex
from subprocess import check_output

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, frontier_capture, native_jobs, native_sdk, omega_assets, omega_campaign, omega_commerce


ROOT = Path(__file__).resolve().parents[1]
REWARD_CLASSES = ("FC-D", "FC-I", "FC-C", "FC-S")
REWARDS = {"FC-D": 3, "FC-I": 11, "FC-C": 17, "FC-S": 5}
ASSET = 1
PRICE = 7
SPONSOR = "sponsor-0"
WORKER = "worker-0"
REVIEWER = "reviewer-0"
ARBITER = "arbiter"
BUYER = "sponsor-2"
PROSPECTIVE_HEIGHT_LIMIT = 42


def source():
    revision = check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    paths = ("qualification/frontier_capture_campaign.py", "qualification/frontier_capture_productive.py",
             "qualification/frontier_capture_certificate.schema.json", "qualification/frontier-capture-acceptance.json",
             "qualification/frontier_capture_inputs/policy.json", "qualification/frontier_capture_inputs/source-pins.json",
             "sovereign_compute/frontier_capture.py", "sovereign_compute/native_jobs.py", "sovereign_compute/native.py")
    hashes = {}
    for name in paths:
        data = (ROOT / name).read_bytes()
        if data != check_output(["git", "-C", str(ROOT), "show", f"{revision}:{name}"]):
            raise ValueError("working tree differs from the exact frontier capture source")
        hashes[name] = sha256(data).hexdigest()
    return revision, hashes


class Trial:
    def __init__(self, directory, *, sponsor_bound=False):
        crypto, roles, keys, genesis = batch_campaign.material()
        omega_campaign.policies(genesis)["native_compute"]["omega_commerce"] = omega_commerce.PROFILE
        if sponsor_bound:
            genesis["native_compute"][native_jobs.BOUND_FIELD] = native_jobs.BOUND_PROFILE
        self.committee = SealingFixture(StandardNativeLedger(genesis, crypto), roles, keys)
        self.directory, self.keys = directory, keys
        self.supply = sdk.native_supply(self.chain)["total"]
        self.initial_collector = self.chain.state["accounts"]["collector"]["balance"]
        self.fees = 0
        directory.mkdir(mode=0o700)
        wallet.write_json(directory / "genesis.json", genesis)

    @property
    def chain(self):
        return self.committee.ledger

    def envelope(self, proposal):
        actor = proposal["actor"]
        payload = native_sdk.read_proposal(self.chain, actor, proposal)
        body = self.chain.transaction("compute", actor, payload, valid_for=1)
        signed = wallet.sign_message(self.chain.crypto, self.keys[actor], ledger.tx_message(body))
        return ledger.envelope(body, signed)

    def certify(self, proposal):
        packet = self.envelope(proposal)
        self.committee.include(packet)
        chain = self.chain
        seal = self.committee.seals.pop()
        wallet.write_json(self.directory / f"seals/{chain.height:08d}.json", seal)
        tx = transaction_id(packet)
        row = chain.state["compute"]["receipts"][tx]
        if row["status"] != "committed" or sdk.native_supply(chain)["total"] != self.supply:
            raise ValueError("the certified trial failed or changed native supply")
        self.fees += row["fee"]
        if chain.state["accounts"]["collector"]["balance"] - self.initial_collector != self.fees:
            raise ValueError("fee custody differs from the signed application receipts")
        return {"height": chain.height, "transaction": tx}


def prove_refusal(chain, packet, label):
    before = state_head(chain)
    try:
        chain.prepare_block([packet])
    except ValueError as error:
        if label not in str(error):
            raise
    else:
        raise ValueError("refusal control unexpectedly prepared a block")
    if state_head(chain) != before:
        raise ValueError("a refused operation changed the certified checkpoint")


def campaign_history(directory, head):
    if type(head.get("height")) is not int or not 1 <= head["height"] <= PROSPECTIVE_HEIGHT_LIMIT:
        raise ValueError("select an independently held checkpoint inside the scope of this campaign")
    expected = {f"{n:08d}.json" for n in range(1, head["height"] + 1)}
    if {entry.name for entry in (directory / "seals").iterdir()} != expected:
        raise ValueError("native campaign certificates are incomplete or have a trailing suffix")
    genesis = wallet.read_json(directory / "genesis.json")
    if "financial_authority" in genesis:
        raise ValueError("the frontier capture campaign requires a valueless native profile")
    history = NativeHistory(genesis, head["chain_id"], seal_reader(directory / "seals"), retain_blocks=False)
    supply = sdk.native_supply(history.ledger)["total"]
    for height in range(1, head["height"] + 1):
        expected_tip = ledger.block_id(history.read_seal(height)["native_block"]["body"])
        history.advance(height, expected_tip)
        if sdk.native_supply(history.ledger)["total"] != supply:
            raise ValueError("independent replay changed conserved native supply")
    if state_head(history.ledger) != head:
        raise ValueError("the original state differs from the independently held checkpoint")
    return history


def asset_proposal(chain, actor, action, fields):
    return omega_assets.prepare(chain, actor, action, ASSET, fields)["proposal"]


def licence(trial, document):
    register = trial.certify(asset_proposal(trial.chain, WORKER, "register", {"description": document}))
    order = {"recipient": BUYER, "rights": ["operate"], "until": PROSPECTIVE_HEIGHT_LIMIT + 20,
             "exclusive": False, "revocable": False, "price": PRICE, "deadline": PROSPECTIVE_HEIGHT_LIMIT + 5}
    quote = trial.certify(asset_proposal(trial.chain, WORKER, "quote-licence", order))
    offer = omega_assets.inspect(trial.chain, ASSET, document, account=BUYER)["principal"]["paid_quote"]
    previous = trial.chain.state["accounts"][WORKER]["balance"]
    purchase = trial.certify(asset_proposal(trial.chain, BUYER, "buy-licence", {"quote": offer}))
    if trial.chain.state["accounts"][WORKER]["balance"] != previous + PRICE:
        raise ValueError("the signed licence payment did not reach the qualified owner")
    operate = trial.certify(asset_proposal(trial.chain, BUYER, "operate", {"capability": 1}))
    return {"register": register, "quote": quote, "purchase": purchase, "operate": operate}


def asset_proof(chain, document):
    proof = omega_assets.prove(chain, ASSET, document)
    asset_view(chain, proof)
    return proof


def asset_view(chain, proof):
    pins = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip, "root": chain.state_commitment()}
    buyer = chain.state["accounts"][BUYER]["compute_id"]
    asset = omega_assets.verify(proof, genesis=chain.genesis, pins=pins, principal=buyer)
    worker = chain.state["accounts"][WORKER]["compute_id"]
    right = asset["principal"]
    if (asset["qualification"] != "exact-settled-job" or asset["owner_id"] != worker or not right["can_operate"]
            or not right["licence_active"] or right["operation_sequence"] != 1):
        raise ValueError("the certified operating right and qualified contribution do not match")
    return asset


def recover(directory, head, destination):
    selected = campaign_history(directory, head)
    history = NativeHistory(selected.ledger.genesis, head["chain_id"], selected.read_seal, retain_blocks=False)
    restore(history, head["height"], head["block_id"], destination)
    if state_head(history.ledger) != head:
        raise ValueError("keyless recovery differs from the independently selected state root")
    return head


def commit(kind, value):
    return digest("sovereign-frontier-capture-campaign-material-v1", {"kind": kind, "value": value})


def terms(chain, revision, prospective):
    opportunity = frontier_capture.opportunity_id("frontier-omega", "flexible-load-capacity-screen",
                                                  commit("provenance", prospective["opportunity_sha256"]))
    opportunity_rev = frontier_capture.revision_id(opportunity, None, commit("opportunity", prospective["opportunity"]))
    rights = {"schema": frontier_capture.RIGHTS, "mode": "public",
              "asset": omega_assets.asset_id(chain.chain_id, ASSET),
              "attribution": commit("author", {"worker": WORKER, "source": revision}),
              "licence": commit("license", "Fixture grants a local execution right to the new software"),
              "operations": commit("operations", "Read-only schedule calculation on historical measurements"),
              "ownership": commit("ownership", "Native registry control of the commissioned software by the worker"),
              "revenue": commit("revenue", "Fixed test units on the valueless chain with no off-chain consideration")}
    policies, agreements = {}, {}
    route = (frontier_capture.BOUND_ROUTE if chain.compute_config().get(native_jobs.BOUND_FIELD) == native_jobs.BOUND_PROFILE
             else frontier_capture.ROUTE)
    for reward in REWARD_CLASSES:
        classes = ["A", "F"] if reward == "FC-S" else ["A", "B"]
        policy = {"schema": frontier_capture.POLICY, "classes": classes,
                  "criterion": commit("criteria", prospective["criteria"][reward]),
                  "baseline": commit("baseline", prospective["policy"]),
                  "method": commit("method", {"source": revision, "plan": prospective["policy_sha256"]}),
                  "trust": commit("trust", "One fixture administrator with separate native signing principals"),
                  "disputes": commit("disputes", "Native Job challenge with a separately keyed arbiter"),
                  "limits": {"evidence_bytes": 256 * 1024, "verification_cpu_ms": 300_000}}
        policies[reward] = policy
        agreements[reward] = {"schema": frontier_capture.AGREEMENT, "route": route,
                              "source": revision, "chain_id": chain.chain_id, "opportunity": opportunity,
                              "revision": opportunity_rev, "reward_class": reward, "milestone": "qualification-v1",
                              "sponsor": SPONSOR, "worker": WORKER, "reviewer": REVIEWER, "arbiter": ARBITER,
                              "amount": REWARDS[reward], "expires": 24 if reward == "FC-S" else 38,
                              "policy": frontier_capture.policy_id(policy), "rights": frontier_capture.rights_id(rights),
                              "dependencies": sorted(frontier_capture.entitlement_id(agreements[k]) for k in agreements)}
    return {"agreements": agreements, "opportunity": prospective, "policies": policies, "rights": rights}


def evidence(agreement, inputs):
    claim = inputs["claims"][agreement["reward_class"]]
    return {"schema": frontier_capture.EVIDENCE, "agreement": frontier_capture.agreement_id(agreement),
            "artifact": commit("artifact", claim["artifact"]),
            "inputs": commit("inputs", [inputs["opportunity_sha256"], inputs["policy_sha256"]]),
            "outputs": commit("outputs", claim["outcome_sha256"]),
            "measurements": commit("measurements", claim["evidence_sha256"]),
            "costs": commit("costs", inputs["resources"]),
            "adverse": commit("adverse", {"accepted": claim["accepted"], "evidence": claim["evidence_sha256"]}),
            "attribution": commit("attribution", WORKER),
            "availability": commit("availability", "Public input archive and reproduction tooling"),
            "retention": commit("retention", claim["retained"]) if claim["retained"] is not None else None}


def verdict(agreement, opening, salt, claim, *, reviewer=REVIEWER, decision=None):
    accepted = claim["accepted"] if decision is None else decision
    return {"schema": frontier_capture.VERDICT, "agreement": frontier_capture.agreement_id(agreement),
            "evidence": frontier_capture.evidence_id(agreement, opening, salt), "policy": agreement["policy"],
            "review": commit("review", {"anchor": claim["evidence_sha256"], "accepted": accepted,
                                        "scope": "internal qualification", "reviewer": reviewer}),
            "reviewer": reviewer, "approve": accepted}


def advance_reward(trial, agreement, input_receipt, commission):
    reward = agreement["reward_class"]
    claim = input_receipt["claims"][reward]
    opening, salt = evidence(agreement, input_receipt), token_hex(32)
    disclosure = {"evidence": opening, "salt": salt}
    end = verdict(agreement, opening, salt, claim, reviewer=ARBITER if reward == "FC-C" else REVIEWER)

    def advance(phase, **options):
        return trial.certify(frontier_capture.prepare(trial.chain, agreement, phase, **options))

    challenge = None
    stages = {"commission": commission, "submit": advance("submit", **disclosure)}
    if reward == "FC-C":
        initial = verdict(agreement, opening, salt, claim, decision=False)
        stages["earlier_review"] = advance("review", **disclosure, verdict=initial)
        challenge = commit("challenge", {"reason": "Reproduce the observation with the conventional method",
                                         "observations": claim["evidence_sha256"]})
        stages["dispute"] = advance("dispute", challenge=challenge, actor=WORKER)
    stages["review"] = advance("review", **disclosure, verdict=end)
    if end["approve"]:
        stages["accept"] = advance("accept", **disclosure, verdict=end)
        stages["settle"] = advance("settle")
    elif reward != "FC-S":
        raise ValueError("a required productive claim did not satisfy its technical policy")
    return {**disclosure, "verdict": end, "challenge": challenge, "stages": stages}


def asset_document(chain, charter, receipts, opening):
    agreement = charter["agreements"]["FC-C"]
    recorded = frontier_capture.evidence_id(agreement, opening["evidence"], opening["salt"])
    return {"schema": omega_assets.SCHEMA, "type": "capacity-screen", "version": "v1",
            "implementation": commit("artifact", receipts["claims"]["FC-C"]["artifact"]),
            "rights": agreement["rights"], "capabilities": ["flexible-load-capacity"],
            "qualification": {"job": frontier_capture.job_id(agreement),
                              "spec": frontier_capture.agreement_id(agreement), "evidence": recorded},
            "extensions": {"frontier.capture": {"asset": omega_assets.asset_id(chain.chain_id, ASSET),
                                                 "entitlement": frontier_capture.entitlement_id(agreement)}}}


def raw_job(chain, agreement, action):
    data = {"job": frontier_capture.job_id(agreement)}
    if action == "job_commission":
        data.update({name: agreement[name] for name in ("worker", "reviewer", "arbiter", "amount", "expires")},
                    spec=frontier_capture.agreement_id(agreement))
        if agreement["route"] == frontier_capture.BOUND_ROUTE:
            data["capture_slot"] = frontier_capture.entitlement_id(agreement)[:64]
    return native_sdk.proposal(chain, agreement["sponsor"], action, data)


def control(trial, name, agreement, action, error):
    packet = trial.envelope(raw_job(trial.chain, agreement, action))
    prove_refusal(trial.chain, packet, error)
    return {"name": name, "height": trial.chain.height, "packet": packet}


def certify(output, harness, *, sponsor_bound=False):
    from qualification import frontier_capture_productive as productive

    commit_sha, checks = source()
    prospective = productive.prospective()
    trial = Trial(output, sponsor_bound=sponsor_bound)
    charter = terms(trial.chain, commit_sha, prospective)
    agreements = charter["agreements"]
    present = {reward: trial.certify(frontier_capture.prepare(trial.chain, agreement, "commission"))
               for reward, agreement in agreements.items()}
    if sum(row["escrow"] for row in trial.chain.state["compute"]["jobs"].values()) != sum(REWARDS.values()):
        raise ValueError("prospective jobs were not fully funded before execution")
    wallet.write_json(output / "charter.json", charter)

    results = productive.run(output / "study", harness)
    # Repeat the published measurement before the disposable reviewers authorize it.
    technical = productive.verify(output / "study", harness)
    if results != technical:
        raise ValueError("productive runtime and independently reconstructed evidence differ")
    claims = {reward: advance_reward(trial, agreement, technical, present[reward])
              for reward, agreement in agreements.items()}
    successor = agreements["FC-S"]
    refusals = []
    if not claims["FC-S"]["verdict"]["approve"]:
        refusals.append(control(trial, "premature-refund", successor, "job_refund", "not eligible"))

    qualified = asset_document(trial.chain, charter, technical, claims["FC-C"])
    asset_transactions = licence(trial, qualified)
    if not claims["FC-S"]["verdict"]["approve"]:
        refund = trial.certify(frontier_capture.prepare(trial.chain, successor, "refund"))
        claims["FC-S"]["stages"]["refund"] = refund
    refusals.append(control(trial, "duplicate-entitlement", agreements["FC-C"], "job_commission", "requires a new ID"))

    head = state_head(trial.chain)
    history = campaign_history(output, head)
    for kind, record in claims.items():
        if record["verdict"]["approve"]:
            record["certificate"] = frontier_capture.certificate(history, agreements[kind], record["evidence"],
                record["salt"], record["verdict"], record["stages"], challenge=record["challenge"])
        else:
            stages = record["stages"]
            refs = {"commission": stages["commission"], "resolution": stages["refund"]}
            record["refund_certificate"] = frontier_capture.refund_certificate(
                history, head, commit_sha, agreements[kind], refs)
    wallet.write_json(output / "claims.json", claims)
    wallet.write_json(output / "asset-proof.json", asset_proof(trial.chain, qualified))
    wallet.write_json(output / "refusals.json", refusals)
    wallet.write_json(output / "head.json", head)
    wallet.write_json(output / "report.json", {"schema": "sovereign.frontier-capture-campaign.v1", "source": commit_sha,
                      "source_files": checks, "head": head, "technical": technical, "asset": asset_transactions,
                      "rewards": REWARDS, "conserved_supply": trial.supply, "native_fees": trial.fees})
    return verify(output, harness, head)


def signed_transaction(history, reference, actor, action):
    height = reference["height"]
    if type(height) is not int or not 1 <= height <= history.ledger.height:
        raise ValueError("transaction falls outside the independently certified history")
    packet, = history.blocks[height - 1]["body"]["transactions"]
    body = packet["body"]
    if ((body["actor"], body["kind"], body["payload"]["action"], transaction_id(packet))
            != (actor, "compute", action, reference["transaction"])):
        raise ValueError("native packet differs from its authorized campaign role")
    return packet


def rejected_successor(history, head, agreement, opening, *, policy, rights):
    stages = opening["stages"]
    if set(stages) != {"commission", "submit", "review", "refund"} or "certificate" in opening:
        raise ValueError("negative successor evidence cannot claim a settled certificate")
    packet = opening["refund_certificate"]
    if (packet["agreement"] != agreement
            or packet["transactions"] != {"commission": stages["commission"], "resolution": stages["refund"]}):
        raise ValueError("the refund certificate differs from the successor agreement or its history")
    refund = frontier_capture.verify(history, head, agreement["source"], packet, policy=policy, rights=rights)
    txs = {name: signed_transaction(history, stages[name], role, "job_" + name)
           for name, role in (("submit", WORKER), ("review", REVIEWER))}
    identity = frontier_capture.job_id(agreement)
    exact = {"job": identity, "spec": frontier_capture.agreement_id(agreement),
             "evidence": frontier_capture.evidence_id(agreement, opening["evidence"], opening["salt"])}
    decision = frontier_capture.verdict_id(agreement, exact["evidence"], opening["verdict"])
    if (txs["submit"]["body"]["payload"]["input"] != exact
            or txs["review"]["body"]["payload"]["input"] != (exact | {"approve": False, "verdict": decision})
            or not stages["commission"]["height"] < stages["submit"]["height"] < stages["review"]["height"]
            <= agreement["expires"] < stages["refund"]["height"]
            or (refund["status"], refund["reason"], refund["verdict_commitment"]) != ("refunded", "expired", decision)):
        raise ValueError("the native rejection and expiry refund do not match the actual successor finding")
    return {"status": "refunded", "reason": "successor policy not met", "amount": refund["accounting"]["refunded"]}


def replay_controls(directory, head, charter, successor_refused, history):
    records = wallet.read_json(directory / "refusals.json")
    expected = {"duplicate-entitlement": ("FC-C", "job_commission", "requires a new ID")}
    if successor_refused:
        expected["premature-refund"] = ("FC-S", "job_refund", "not eligible")
    if len(records) != len(expected) or {record["name"] for record in records} != set(expected):
        raise ValueError("the campaign omitted a required competed or premature operation")
    for record in records:
        key, action, error = expected[record["name"]]
        height = record["height"]
        if type(height) is not int or not 1 <= height <= head["height"]:
            raise ValueError("a refusal lies beyond the verified native prefix")
        have = history
        if height != head["height"]:
            have = NativeHistory(history.ledger.genesis, head["chain_id"], history.read_seal, retain_blocks=False)
            have.advance(height, history.tip_at(height))
        chain = have.ledger
        proposal = raw_job(chain, charter["agreements"][key], action)
        expected_body = chain.transaction("compute", proposal["actor"], proposal["payload"], valid_for=1)
        if record["packet"]["body"] != expected_body:
            raise ValueError("refusal packet differs from the current signed negative control")
        actor = expected_body["actor"]
        chain._authorize(chain.state["accounts"][actor]["policy"], record["packet"]["signatures"],
                         ledger.tx_message(expected_body), chain.state["retired_families"])
        prove_refusal(chain, record["packet"], error)
    return sorted(expected)


def replay_licence(history, report, proof, document):
    actions = {"register": (WORKER, "deploy"), "quote": (WORKER, omega_commerce.OFFER),
               "purchase": (BUYER, omega_commerce.BUY), "operate": (BUYER, "invoke")}
    refs = report["asset"]
    if set(refs) != set(actions) or sorted({row["height"] for row in refs.values()}) != [refs[key]["height"] for key in actions]:
        raise ValueError("asset operations are missing, duplicated or unordered")
    packets = {key: signed_transaction(history, refs[key], actor, action) for key, (actor, action) in actions.items()}
    chain = history.ledger
    asset = asset_view(chain, proof)
    if asset["description"] != document:
        raise ValueError("portable asset proof differs from the exact accepted application")
    purchase = omega_commerce.purchase_receipt(chain, packets["purchase"])
    if purchase["settlement"]["paid_test_units"] != PRICE:
        raise ValueError("native licence settlement differs from the scoped purchase")
    use = chain.state["compute"]["receipts"][refs["operate"]["transaction"]]
    expected_event = {"contract": ASSET, "kind": omega_assets.OPS["operate"], "values": [asset["principal"]["id"], 1]}
    if use["status"] != "committed" or expected_event not in use["events"]:
        raise ValueError("the licensed principal did not exercise the certified operating right")
    return {"asset": asset["id"], "owner": WORKER, "operator": BUYER, "paid_test_units": PRICE,
            "operation": refs["operate"], "qualification": asset["qualification"]}


def verify(directory, harness, head):
    from qualification import frontier_capture_productive as productive

    revision, checks = source()
    report = wallet.read_json(directory / "report.json")
    if ((report["schema"], report["source"], report["source_files"], report["head"], report["rewards"])
            != ("sovereign.frontier-capture-campaign.v1", revision, checks, head, REWARDS)):
        raise ValueError("qualification results do not identify the expected source, campaign and terminal head")
    history = campaign_history(directory, head)
    chain = history.ledger
    proposal = terms(chain, revision, productive.prospective())
    charter = wallet.read_json(directory / "charter.json")
    technical = productive.verify(directory / "study", harness)
    if charter != proposal or technical != report["technical"]:
        raise ValueError("prospective agreement or technical receipts differ from the reviewed public inputs")
    recorded = wallet.read_json(directory / "claims.json")
    if set(recorded) != set(REWARD_CLASSES) or set(technical["claims"]) != set(REWARD_CLASSES):
        raise ValueError("four independent reward classes must be accounted for")
    outcomes = {}
    prior = len(REWARD_CLASSES)
    for offset, reward in enumerate(REWARD_CLASSES, start=1):
        agreement = charter["agreements"][reward]
        item = recorded[reward]
        claim = technical["claims"][reward]
        expected = evidence(agreement, technical)
        reviewer = ARBITER if reward == "FC-C" else REVIEWER
        stages = item["stages"]
        if (stages["commission"]["height"] != offset or stages["submit"]["height"] <= prior
                or item["evidence"] != expected
                or item["verdict"] != verdict(agreement, expected, item["salt"], claim, reviewer=reviewer)):
            raise ValueError("certified evidence or verdict differs from the reproduced technical claim")
        if not claim["accepted"]:
            if reward != "FC-S":
                raise ValueError("a required frontier outcome failed its agreed methodology")
            outcomes[reward] = rejected_successor(history, head, agreement, item,
                                                 policy=charter["policies"][reward], rights=charter["rights"])
            continue
        certificate = item["certificate"]
        if ((certificate["agreement"], certificate["evidence"], certificate["salt"], certificate["verdict"],
                certificate["transactions"], certificate["challenge"])
                != (agreement, expected, item["salt"], item["verdict"], item["stages"], item["challenge"])):
            raise ValueError("settlement certificate does not carry the exact evidence and authorization")
        outcomes[reward] = frontier_capture.verify(history, head, revision, certificate,
                                                   policy=charter["policies"][reward], rights=charter["rights"])
        prior = stages["settle"]["height"]
    located = [ref["height"] for item in recorded.values() for ref in item["stages"].values()]
    located.extend(ref["height"] for ref in report["asset"].values())
    if sorted(located) != list(range(1, head["height"] + 1)):
        raise ValueError("the certified prefix contains a missing or reused campaign transaction")
    # A changed evidence opening must fail even when certificates and amounts remain valid.
    changed = deepcopy(recorded["FC-C"]["certificate"])
    changed["evidence"]["costs"] = commit("substitution", "tampered evidence")
    try:
        frontier_capture.verify(history, head, revision, changed)
    except ValueError:
        pass
    else:
        raise ValueError("the same settlement authenticated substituted evidence")

    lifecycle = replay_licence(history, report, wallet.read_json(directory / "asset-proof.json"),
                               asset_document(chain, charter, technical, recorded["FC-C"]))
    paid = sum(outcome["accounting"]["paid"] for outcome in outcomes.values() if outcome["status"] == "settled")
    refunded = sum(outcome["amount"] for outcome in outcomes.values() if outcome["status"] == "refunded")
    principal = sum(REWARDS.values())
    fees = chain.state["accounts"]["collector"]["balance"] - chain.genesis["accounts"]["collector"]["balance"]
    if (paid + refunded != principal or sdk.native_supply(chain)["total"] != report["conserved_supply"]
            or any(row["escrow"] for row in chain.state["compute"]["jobs"].values()) or fees != report["native_fees"]):
        raise ValueError("funded principal, fees or conserved supply fail reconciliation")
    adverse = replay_controls(directory, head, charter, outcomes["FC-S"]["status"] == "refunded", history)
    return {"source": revision, "head": head, "opportunity": charter["agreements"]["FC-D"]["opportunity"],
            "rewards": {reward: outcome["status"] for reward, outcome in outcomes.items()},
            "accounting": {"principal": principal, "paid": paid, "refunded": refunded, "reserved": 0, "native_fees_outside_principal": fees,
                           "conserved_native_supply": report["conserved_supply"]},
            "licence": lifecycle, "refusals": sorted([*adverse, "substituted-evidence"]),
            "retained": technical["claims"]["FC-I"]["retained"],
            "scope": "valueless technical campaign under common administration", "financial_authority": False}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify", "recover"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--harness", type=Path)
    parser.add_argument("--sponsor-bound", action="store_true", help="enroll a fresh strict valueless genesis for sponsor-bound Jobs")
    parser.add_argument("--head", type=Path, help="independently retained public native checkpoint")
    parser.add_argument("--observer", type=Path, help="new keyless observation store")
    args = parser.parse_args()
    if args.action != "recover" and args.harness is None:
        parser.error("--harness selects the exact public FRONTIER sources")
    if args.action != "certify" and args.head is None:
        parser.error("supply an independently held --head")
    if args.sponsor_bound and args.action != "certify":
        parser.error("the funding route for replay and recovery comes from the certified genesis")
    if args.action == "certify":
        result = certify(args.directory, args.harness, sponsor_bound=args.sponsor_bound)
    elif args.action == "verify":
        result = verify(args.directory, args.harness, wallet.read_json(args.head))
    else:
        if args.observer is None:
            parser.error("choose a new --observer destination")
        result = recover(args.directory, wallet.read_json(args.head), args.observer)
    print(canonical(result).decode())
