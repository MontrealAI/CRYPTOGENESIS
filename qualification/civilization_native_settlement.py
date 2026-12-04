"""Bind technical findings, licensed operation, paid source work and a fresh successor to certified native receipts."""

from cryptogenesis import wallet
from qualification.civilization_native import HEX, pin, publish, require, sha
from sovereign_compute import (
    frontier_capture as capture,
    omega_assets,
)


def selected(campaign, stage):
    charter = wallet.read_json(campaign.folder / "charter.json")
    terms = charter["mission"]["terms"]
    (order,) = [entry for entry in terms["entitlements"] if entry["stage"] == stage]
    return charter, order, charter["agreements"][order["label"]]


def retain_evaluation(campaign, stage, file, funding_pin):
    charter, order, agreement = selected(campaign, stage)
    r = wallet.read_json(file)
    evaluate = charter["mission"]["evaluation"]
    require(
        r["schema"] == "sovereign.civilization.evaluation-receipt.v1"
        and r["stage"] == stage,
        "Technical decision addresses a different entitlement",
    )
    require(
        r["contract_sha256"] == evaluate["contract_sha256"]
        and r["population_commitment"] == evaluate["population_commitment"]
        and r["stage_population_sha256"] == evaluate["populations"][stage],
        "Evaluation policy or preregistered population differs",
    )
    require(
        r["funding_checkpoint_sha256"] == sha(funding_pin.read_bytes())
        and wallet.read_json(funding_pin)
        == wallet.read_json(campaign.folder / "funding-receipt.json")["head"],
        "Technical decision lacks the true prospective funding witness",
    )
    require(
        r["reviewer_address"] == order["reviewer"]
        and type(r["eligible"]) is bool
        and r["decision"] in {"GO", "NO-GO", "INCONCLUSIVE"},
        "Wrong technical reviewer or outcome",
    )
    require(
        r["eligible"] == (r["decision"] == "GO"),
        "Eligibility must follow the exact positive verdict",
    )
    for field in ("instrument_sha256", "delivery_sha256"):
        require(
            isinstance(r[field], str) and HEX.fullmatch(r[field]),
            "Missing exact artifact or delivery hash",
        )
    identity = sha(file.read_bytes())
    destination = campaign.folder / "evaluations" / (stage + ".json")
    destination.parent.mkdir(mode=0o700, exist_ok=True)
    if destination.exists():
        require(
            destination.read_bytes() == file.read_bytes(),
            "Conflicting technical receipt",
        )
    else:
        with destination.open("xb") as out:
            out.write(file.read_bytes())
    return r, identity, agreement


def disclosure(agreement, evaluation, receipt_hash):
    proof = {
        "schema": capture.EVIDENCE,
        "agreement": capture.agreement_id(agreement),
        "artifact": pin("instrument", evaluation["instrument_sha256"]),
        "inputs": pin(
            "evaluation-inputs",
            [
                evaluation["contract_sha256"],
                evaluation["population_commitment"],
                evaluation["funding_checkpoint_sha256"],
            ],
        ),
        "outputs": pin("delivery", evaluation["delivery_sha256"]),
        "measurements": pin("technical-receipt", receipt_hash),
        "costs": pin("resources", evaluation["complete_resource_usage"]),
        "adverse": pin(
            "decision",
            [evaluation["decision"], evaluation["eligible"], evaluation["comparison"]],
        ),
        "attribution": pin("worker", agreement["worker"]),
        "availability": pin(
            "availability", "Portable public campaign proof and source"
        ),
        "retention": pin("parent", evaluation["parent_sha256"])
        if evaluation.get("parent_sha256")
        else None,
    }
    return proof


def adjudicate(campaign, stage, evaluation, funding_pin, *, submit_only=False):
    receipt, fingerprint, agreement = retain_evaluation(
        campaign, stage, evaluation, funding_pin
    )
    if stage == "FC-C":
        require(
            campaign.performed("register-origin")
            and campaign.performed("quote-origin"),
            "Fresh qualified owner trial must follow registration and this specific quote",
        )
        if receipt["eligible"] and not submit_only:
            from qualification.civilization_economy import customer
            from qualification.civilization_native_commerce import read_external

            commerce = campaign.folder / "commerce"
            key = wallet.read_json(commerce / "customer-key.json")[
                "separate_spki_sha256"
            ]
            signed = customer.verify(
                read_external(commerce / "customer-authorization.json"),
                read_external(commerce / "customer-enrollment.json"),
                key,
                wallet.read_json(campaign.folder / "charter.json")["mission"]["inputs"][
                    "customer_policy"
                ],
            )
            require(
                signed["technical_receipt_sha256"] == fingerprint
                and signed["primary"]["decision"] == "BUY"
                and signed["technical_eligible"],
                "Independent customer acceptance for this exact owner delivery was withheld",
            )
    path = campaign.folder / "claims" / (stage + ".json")
    if path.exists():
        claim = wallet.read_json(path)
        require(
            claim["technical_receipt_sha256"] == fingerprint,
            "Previously submitted evidence differs",
        )
    else:
        evidence = disclosure(agreement, receipt, fingerprint)
        salt = capture.new_salt()
        verdict = {
            "schema": capture.VERDICT,
            "agreement": capture.agreement_id(agreement),
            "evidence": capture.evidence_id(agreement, evidence, salt),
            "policy": agreement["policy"],
            "review": pin("technical-receipt", fingerprint),
            "reviewer": agreement["reviewer"],
            "approve": receipt["eligible"],
        }
        claim = {
            "evidence": evidence,
            "salt": salt,
            "verdict": verdict,
            "technical_receipt_sha256": fingerprint,
        }
        publish(path, claim)
    for phase in (
        ["submit", "review", "accept", "settle"]
        if receipt["eligible"]
        else ["submit", "review"]
    ):
        label = stage.lower() + "-" + phase
        if campaign.performed(label):
            continue
        options = (
            {"evidence": claim["evidence"], "salt": claim["salt"]}
            if phase in {"submit", "review", "accept"}
            else {}
        )
        if phase in {"review", "accept"}:
            options["verdict"] = claim["verdict"]
        proposal = capture.prepare(campaign.chain, agreement, phase, **options)
        approval = (
            {"binding": receipt, "native_input": proposal["payload"]["input"]}
            if phase == "review"
            else None
        )
        if phase == "review":
            publish(campaign.folder / "review-intents" / (stage + ".json"), approval)
            if submit_only:
                return claim
        campaign.certify(
            label, proposal, approval=approval, evidence_sha256=fingerprint
        )
    return claim


def refund(campaign, stage):
    _, _, agreement = selected(campaign, stage)
    rejected = wallet.read_json(campaign.folder / "evaluations" / (stage + ".json"))
    require(
        rejected["decision"] in {"NO-GO", "INCONCLUSIVE"} and not rejected["eligible"],
        "Refund requires its separately returned negative verdict",
    )
    return campaign.performed(stage.lower() + "-refund") or campaign.certify(
        stage.lower() + "-refund", capture.prepare(campaign.chain, agreement, "refund")
    )


def asset_intent(
    campaign, label, proposal, evidence_sha256=None, *, prepare_only=False
):
    pending = {
        "phase": label,
        "actor": proposal["actor"],
        "payload": proposal["payload"],
        "evidence_sha256": evidence_sha256,
    }
    publish(campaign.folder / "asset-intents" / (label + ".json"), pending)
    if prepare_only:
        return pending
    return campaign.certify(label, proposal, evidence_sha256=evidence_sha256)


def asset_registration(campaign, *, prepare_only=False):
    charter, _, agreement = selected(campaign, "FC-I")
    terms = charter["mission"]["terms"]["commerce"]
    require(
        campaign.performed("fc-i-settle"),
        "First settle the verified origin contribution",
    )
    claim = wallet.read_json(campaign.folder / "claims/FC-I.json")
    evaluation = wallet.read_json(campaign.folder / "evaluations/FC-I.json")
    asset = {
        "schema": omega_assets.SCHEMA,
        "type": "history-recovery",
        "version": "v1",
        "implementation": pin("instrument", evaluation["instrument_sha256"]),
        "rights": agreement["rights"],
        "capabilities": ["authenticated-recovery"],
        "qualification": {
            "job": capture.job_id(agreement),
            "spec": capture.agreement_id(agreement),
            "evidence": capture.evidence_id(
                agreement, claim["evidence"], claim["salt"]
            ),
        },
        "extensions": {
            "civilization.origin": {
                "instrument_sha256": evaluation["instrument_sha256"],
                "evaluation_sha256": claim["technical_receipt_sha256"],
            }
        },
    }
    publish(campaign.folder / "asset.json", asset)
    if not campaign.performed("register-origin"):
        request = asset_intent(
            campaign,
            "register-origin",
            omega_assets.prepare(
                campaign.chain,
                terms["owner"],
                "register",
                terms["asset_contract"],
                {"description": asset},
            )["proposal"],
            claim["technical_receipt_sha256"],
            prepare_only=prepare_only,
        )
        if prepare_only:
            return request
    view = omega_assets.inspect(
        campaign.chain, terms["asset_contract"], asset, account=terms["owner"]
    )
    require(
        view["qualification"] == "exact-settled-job"
        and view["principal"]["can_operate"],
        "Registered asset lacks the owner's qualified operating authority",
    )
    registered = campaign.performed("register-origin")
    if campaign.chain.height == registered["height"]:
        proof = omega_assets.prove(campaign.chain, terms["asset_contract"], asset)
        pins = {
            "chain_id": campaign.chain.chain_id,
            "height": campaign.chain.height,
            "tip": campaign.chain.tip,
            "root": campaign.chain.state_commitment(),
        }
        checked = omega_assets.verify(
            proof,
            genesis=campaign.chain.genesis,
            pins=pins,
            principal=campaign.chain._state["accounts"][terms["owner"]]["compute_id"],
        )
        require(
            checked["qualification"] == "exact-settled-job"
            and checked["principal"]["can_operate"],
            "Independent native state proof did not confer origin owner rights",
        )
        publish(campaign.folder / "registered-asset-proof.json", proof)
        publish(
            campaign.folder / "registered-asset-receipt.json",
            {
                "schema": "civilization.native-registered-asset.v1",
                "native_asset": view["id"],
                "owner": terms["owner"],
                "owner_can_operate": True,
                "qualification": checked["qualification"],
                "exact_funded_job": capture.job_id(agreement),
                "implementation_sha256": evaluation["instrument_sha256"],
                "technical_decision_sha256": claim["technical_receipt_sha256"],
                "asset_descriptor_sha256": sha(
                    (campaign.folder / "asset.json").read_bytes()
                ),
                "state_proof_sha256": sha(
                    (campaign.folder / "registered-asset-proof.json").read_bytes()
                ),
                "settlement": campaign.performed("fc-i-settle"),
                "registration": registered,
                "head": registered["head"],
                "external_title": False,
            },
        )
    return asset


def quote(campaign, *, prepare_only=False):
    charter = wallet.read_json(campaign.folder / "charter.json")
    terms = charter["mission"]["terms"]["commerce"]
    require(
        campaign.performed("register-origin"),
        "Origin qualification and registration must precede the offer",
    )
    if not campaign.performed("quote-origin"):
        args = dict(
            recipient=terms["customer"],
            rights=["operate"],
            until=terms["until"],
            exclusive=False,
            revocable=False,
            price=terms["licence_price"],
            deadline=terms["purchase_deadline"],
        )
        return asset_intent(
            campaign,
            "quote-origin",
            omega_assets.prepare(
                campaign.chain,
                terms["owner"],
                "quote-licence",
                terms["asset_contract"],
                args,
            )["proposal"],
            prepare_only=prepare_only,
        )
    return campaign.performed("quote-origin")


def transfer(campaign, label, payer, recipient, amount, evidence):
    done = campaign.performed(label)
    if done:
        return done
    return campaign.certify(
        label,
        campaign.chain.transaction(
            "transfer", payer, {"to": recipient, "amount": amount}, valid_for=1
        ),
        evidence_sha256=evidence,
    )
