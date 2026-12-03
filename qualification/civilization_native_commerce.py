"""Turn an independently signed customer order into a scoped native operating right and sale-funded successor."""

import json
import math

from cryptogenesis import wallet
from qualification import civilization_native_settlement as origin
from qualification.civilization_native import HEX, pin, publish, require, sha
from sovereign_compute import native_sdk, omega_assets, omega_capital, omega_commerce


def read_external(path):
    """Read finite ordinary JSON from a signed off-chain procurement payload."""

    def pairs(entries):
        result = {}
        for key, value in entries:
            require(key not in result, "Duplicate key in signed external record")
            result[key] = value
        return result

    def reject(value):
        raise ValueError("Non-finite amount in external procurement record")

    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024 * 1024,
        "Select a bounded external record",
    )

    def decimal(value):
        number = float(value)
        require(
            math.isfinite(number), "Non-finite amount in external procurement record"
        )
        return number

    return json.loads(
        path.read_bytes(),
        object_pairs_hook=pairs,
        parse_constant=reject,
        parse_float=decimal,
    )


def preserve_external(source, destination):
    data = source.read_bytes()
    destination.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    if destination.exists():
        require(
            destination.read_bytes() == data,
            "Different previously retained external record",
        )
    else:
        with destination.open("xb") as stream:
            stream.write(data)


def terms(c):
    return wallet.read_json(c.folder / "charter.json")["mission"]


def inspect_customer(c, authorization, enrollment, expected_key):
    from qualification.civilization_economy import customer

    mission = terms(c)
    commercial = mission["terms"]["commerce"]
    require(
        HEX.fullmatch(expected_key),
        "Customer enrollment requires its separately retained public identity",
    )
    order = read_external(authorization)
    enrolled = read_external(enrollment)
    signed = customer.verify(
        order, enrolled, expected_key, mission["inputs"]["customer_policy"]
    )
    result = c.folder / "evaluations/FC-C.json"
    technical = wallet.read_json(result)
    require(
        c.performed("register-origin") and c.performed("quote-origin"),
        "Customer intake requires an existing qualified operating offer",
    )
    require(
        signed["technical_receipt_sha256"] == sha(result.read_bytes())
        and all(technical[k] == v for k, v in signed["technical_pins"].items())
        and signed["buyer_native_account"] == commercial["customer"]
        and not signed["paid_now"],
        "Customer did not accept this exact prior funding, study or delivery",
    )
    original = c.performed("quote-origin")
    bid = signed["certified_native_offer"]
    require(
        bid["native_transaction"] == original["transaction"]
        and bid["offer_height"] == original["height"],
        "Authorized offer is not this certified native quote",
    )
    require(
        bid["asset_registration_sha256"]
        == sha((c.folder / "registered-asset-receipt.json").read_bytes())
        and bid["amount_test"] == commercial["licence_price"]
        and bid["buyer"] == commercial["customer"]
        and bid["seller"] == commercial["owner"]
        and not bid["buyer_preexisting_operation_right"]
        and bid["rights"]
        == {
            "exclusive": False,
            "expires": commercial["until"],
            "revocable": False,
            "rights": ["operate"],
        },
        "The customer accepted different title, terms or amount",
    )
    for name, source in (
        ("customer-authorization.json", authorization),
        ("customer-enrollment.json", enrollment),
    ):
        preserve_external(source, c.folder / "commerce" / name)
    publish(
        c.folder / "commerce/customer-key.json",
        {
            "separate_spki_sha256": expected_key,
            "original_public_enrollment_sha256": sha(enrollment.read_bytes()),
        },
    )
    return signed


def purchase(c, authorization, enrollment, key, *, prepare_only=False):
    mission = terms(c)
    commercial = mission["terms"]["commerce"]
    statement = inspect_customer(c, authorization, enrollment, key)
    require(
        c.performed("fc-c-settle")
        and statement["primary"]["decision"] == "BUY"
        and statement["technical_eligible"]
        and statement["native_amount_authorized_test"] == commercial["licence_price"],
        "Buyer withheld its exact native spending authorization",
    )
    require(
        commercial["licence_price"]
        + commercial["customer_purchase_fee"]
        + commercial["customer_operating_fee"]
        <= commercial["customer_all_in_ceiling"],
        "Order exceeds funded buyer budget",
    )
    document = wallet.read_json(c.folder / "asset.json")
    buyer = commercial["customer"]
    contract = commercial["asset_contract"]
    record = c.performed("purchase-origin")
    if not record:
        inspected = omega_assets.inspect(c.chain, contract, document, account=buyer)
        require(
            not inspected["principal"]["can_operate"],
            "Buyer already held an operating right before purchase",
        )
        offer = inspected["principal"]["paid_quote"]
        action = omega_assets.prepare(
            c.chain, buyer, "buy-licence", contract, {"quote": offer}
        )["proposal"]
        record = origin.asset_intent(
            c,
            "purchase-origin",
            action,
            sha(authorization.read_bytes()),
            prepare_only=prepare_only,
        )
        if prepare_only:
            return record
    packet = wallet.read_json(c.folder / "actions" / f"{record['height']:08d}.json")[
        "packet"
    ]
    paid = omega_commerce.purchase_receipt(c.chain, packet)
    require(
        paid["settlement"]["paid_test_units"] == commercial["licence_price"]
        and record["account_deltas"][commercial["owner"]]
        == commercial["licence_price"],
        "Seller failed to receive the actual gross licence price",
    )
    publish(c.folder / "commerce/purchase.json", paid)
    return record


def operate(c, *, prepare_only=False):
    commercial = terms(c)["terms"]["commerce"]
    require(
        c.performed("purchase-origin"),
        "Customer operation requires a paid current licence",
    )
    record = c.performed("licensed-operation")
    asset = wallet.read_json(c.folder / "asset.json")
    buyer, contract = commercial["customer"], commercial["asset_contract"]
    if not record:
        view = omega_assets.inspect(c.chain, contract, asset, account=buyer)[
            "principal"
        ]
        require(
            view["can_operate"] and view["licence_active"],
            "Buyer lacks the actual registered operating right",
        )
        action = omega_assets.prepare(
            c.chain, buyer, "operate", contract, {"capability": 1}
        )["proposal"]
        record = origin.asset_intent(
            c,
            "licensed-operation",
            action,
            sha((c.folder / "commerce/purchase.json").read_bytes()),
            prepare_only=prepare_only,
        )
        if prepare_only:
            return record
    if c.chain.height != record["height"]:
        sealed = wallet.read_json(c.folder / "commerce/licensed-operating-proof.json")
        head = record["head"]
        verified = omega_assets.verify(
            sealed,
            genesis=c.chain.genesis,
            pins={
                "chain_id": head["chain_id"],
                "height": head["height"],
                "tip": head["block_id"],
                "root": head["state_root"],
            },
            principal=c.chain._state["accounts"][buyer]["compute_id"],
        )
        require(
            verified["principal"]["operation_sequence"] == 1
            and verified["principal"]["licence_active"],
            "Different prior licensed operation",
        )
        return record
    view = omega_assets.inspect(c.chain, contract, asset, account=buyer)
    require(
        view["principal"]["operation_sequence"] == 1
        and view["principal"]["licence_active"],
        "Certified operation did not consume the licensed right",
    )
    proof = omega_assets.prove(c.chain, contract, asset)
    checked = omega_assets.verify(
        proof,
        genesis=c.chain.genesis,
        pins={
            "chain_id": c.chain.chain_id,
            "height": c.chain.height,
            "tip": c.chain.tip,
            "root": c.chain.state_commitment(),
        },
        principal=c.chain._state["accounts"][buyer]["compute_id"],
    )
    require(
        checked["principal"]["operation_sequence"] == 1,
        "Portable operating proof differs",
    )
    publish(c.folder / "commerce/licensed-operating-proof.json", proof)
    return record


def derive_supplier(c, source_record, output):
    mission = terms(c)
    commercial = mission["terms"]["commerce"]
    technical = wallet.read_json(c.folder / "evaluations/FC-C.json")
    report = read_external(source_record)
    require(
        sha(source_record.read_bytes()) == technical["evaluation_sha256"]
        and report["all_cases_passed"] is True
        and report["stage"] == "FC-C",
        "Original metered source report differs from the independently accepted customer evaluation",
    )
    records = [
        v["physical"]
        for v in report["results"]
        if v["accepted"] and v["physical"]["classification"] == "verified-complete"
    ]
    require(
        len(records) == 1,
        "This invoiced operating order requires exactly one completed customer delivery",
    )
    physical = records[0]
    ranges = physical["ranges"]
    counts = {
        "range_requests": len(ranges),
        "source_offers": sorted({r["provider"] for r in ranges}),
        "body_bytes": sum(r["body_bytes"] for r in ranges),
        "framing_bytes": sum(r["fixed_bytes"] for r in ranges),
        "written_and_rehashed_output_bytes": physical["output_bytes"],
        "holding_bytes_rechecked": physical["initial_holding_bytes"],
    }
    accepted = read_external(c.folder / "commerce/customer-authorization.json")[
        "statement"
    ]["productive_service"]
    require(
        all(accepted[k] == v for k, v in counts.items())
        and len(counts["source_offers"]) == 1
        and counts["range_requests"] == physical["requests"]
        and counts["body_bytes"] == physical["body_bytes"]
        and counts["body_bytes"] + counts["framing_bytes"]
        == physical["billed_bytes"]
        == technical["complete_resource_usage"]["case_cold_wire_bytes"],
        "Measured source delivery and separately signed customer service acceptance disagree",
    )
    data = {
        "schema": "civilization.exercised-supplier-service.v1",
        "supplier_native_account": commercial["supplier"],
        "paid_by": commercial["owner"],
        "technical_receipt_sha256": sha(
            (c.folder / "evaluations/FC-C.json").read_bytes()
        ),
        "technical_report_sha256": sha(source_record.read_bytes()),
        "delivery_sha256": technical["delivery_sha256"],
        "charged_test": commercial["supplier_service"],
        "actual_requests": counts["range_requests"],
        "actual_source_bytes": counts["body_bytes"],
        "customer_service": counts,
        "physical_ranges": ranges,
        "customer_authorization_sha256": sha(
            (c.folder / "commerce/customer-authorization.json").read_bytes()
        ),
        "economic_scope": "The simulated enrolled source provider receives the contractual reimbursement for verified bytes actually served in the funded customer order. No external supplier or real invoice.",
    }
    publish(output, data)
    preserve_external(
        source_record, c.folder / "commerce/supplier-independent-technical-report.json"
    )
    return data


def admit_supplier(c, source_record):
    commercial = terms(c)["terms"]["commerce"]
    source = wallet.read_json(source_record)
    expected = derive_supplier(
        c,
        c.folder / "commerce/supplier-independent-technical-report.json",
        source_record,
    )
    require(
        source == expected,
        "Supplier claim differs from signed customer and independently metered outputs",
    )
    result = c.folder / "evaluations/FC-C.json"
    capture = wallet.read_json(result)
    require(
        c.performed("licensed-operation")
        and source["schema"] == "civilization.exercised-supplier-service.v1"
        and source["supplier_native_account"] == commercial["supplier"]
        and source["technical_receipt_sha256"] == sha(result.read_bytes())
        and source["delivery_sha256"] == capture["delivery_sha256"]
        and source["charged_test"] == commercial["supplier_service"]
        and type(source["actual_requests"]) is int
        and source["actual_requests"] > 0
        and type(source["actual_source_bytes"]) is int
        and source["actual_source_bytes"] > 0,
        "Supplier reimbursement requires actual measured source delivery under the registered terms",
    )
    publish(c.folder / "commerce/supplier-service.json", source)
    return origin.transfer(
        c,
        "supplier-payment",
        commercial["owner"],
        commercial["supplier"],
        commercial["supplier_service"],
        sha(source_record.read_bytes()),
    )


def fund_successor(
    c,
    anchor,
    *,
    retained_source,
    flywheel,
    retention_receipt,
    amendment=None,
    additional_cost=None,
    prepare_only=False,
):
    from qualification import civilization_assurance as assurance

    existing = c.performed("fund-successor")
    existing_file = c.folder / "successor/funding-receipt.json"
    if existing and existing_file.is_file():
        previous = wallet.read_json(existing_file)
        require(
            previous["ref"] == existing
            and previous["head"] == existing["head"]
            and previous["absent_earlier_escrow_amendment_sha256"]
            == (sha(amendment.read_bytes()) if amendment is not None else None),
            "Different capital retry",
        )
        publish(anchor, existing["head"])
        return existing
    mission = terms(c)
    terms_ = mission["terms"]
    commercial = terms_["commerce"]
    follow = terms_["successor"]
    sale = c.performed("purchase-origin")
    require(
        sale and c.performed("licensed-operation") and c.performed("supplier-payment"),
        "Only earned, exercised and paid licence proceeds can fund the successor",
    )
    purchase = wallet.read_json(c.folder / "actions" / f"{sale['height']:08d}.json")[
        "packet"
    ]
    orig_eval = wallet.read_json(c.folder / "evaluations/FC-I.json")
    op = c.performed("licensed-operation")
    supplier = c.performed("supplier-payment")
    origin_asset = wallet.read_json(c.folder / "asset.json")
    owner_right = omega_assets.inspect(
        c.chain, commercial["asset_contract"], origin_asset, account=commercial["owner"]
    )
    require(
        owner_right["qualification"] == "exact-settled-job"
        and owner_right["principal"]["can_operate"],
        "The registered owner no longer has the right needed to supervise retained-capability research",
    )
    retained = read_external(retention_receipt)
    record = sha(flywheel.read_bytes())
    code = sha(retained_source.read_bytes())
    require(
        code == orig_eval["instrument_sha256"]
        and retained["record"] == record
        and retained["authority"]["owner"] == commercial["owner"]
        and retained["authority"]["review"]
        == sha((c.folder / "evaluations/FC-I.json").read_bytes()),
        "Different owner, retained capability or qualified technical receipt",
    )
    preserve_external(flywheel, c.folder / "successor/retained-flywheel.json")
    preserve_external(retention_receipt, c.folder / "successor/retention-receipt.json")
    opening = {
        "schema": "civilization.sale-funded-fc-s.v1",
        "supervised_research_grant": {
            "principal": commercial["owner"],
            "research_worker": follow["worker"],
            "registered_asset": owner_right["id"],
            "owner_id": owner_right["owner_id"],
            "origin_flywheel_id": record,
            "owner_retention_receipt_sha256": sha(retention_receipt.read_bytes()),
            "owner_right_proof_sha256": sha(
                (c.folder / "registered-asset-proof.json").read_bytes()
            ),
            "retained_source_sha256": orig_eval["instrument_sha256"],
            "customer_licence_delegation": False,
            "scope": "The registered owner authorizes this worker to inspect and use the exact public origin source for the declared FC-S comparison under owner supervision. The buyer retains its separately purchased nonexclusive operating right. This grant confers no independent commercial right, external copyright transfer, signing key, or treasury authority. It binds the sale-derived native commission specification and the seller's signed native capital transaction.",
        },
        "allocation_judgment": {
            "scope": "Simulated research allocation by the registered owner",
            "maximum_principal": follow["principal"],
            "ring_fenced_units": commercial["reserve"],
            "hypothesis": follow["criterion"],
            "rationale": "The first funded source solved authorized recovery and the actual sale produced cash. A bounded fresh two-site test can measure whether retaining that source improves subsequent deliveries. The owner covers recorded expenses and the refund reserve first. A failed scientific comparator withholds the successor reward. Native reinvestment does not establish real-world program profitability.",
        },
        "reward_class": "FC-S",
        "realized_sale": sale["transaction"],
        "realized_operating_receipt": op["transaction"],
        "qualified_origin_instrument_sha256": orig_eval["instrument_sha256"],
        "successor_criterion": follow["criterion"],
        "mission_sha256": sha((c.folder / "prospective-mission.json").read_bytes()),
        "evaluation_contract_sha256": mission["evaluation"]["contract_sha256"],
        "population_commitment": mission["evaluation"]["population_commitment"],
        "stage_population_sha256": mission["evaluation"]["populations"]["FC-S"],
        "current_owner": commercial["owner"],
        "supplier_receipt": supplier["transaction"],
        "common_administration": True,
    }
    publish(c.folder / "successor/charter.json", opening)
    enrolled = c.folder / "successor/commission-terms.json"
    if enrolled.exists():
        native = wallet.read_json(enrolled)
    else:
        native = {k: follow[k] for k in ("worker", "reviewer", "arbiter")}
        native.update(
            amount=follow["principal"],
            expires=c.chain.height + follow["deadline_after_funding"],
            spec=pin("sale-funded-fc-s", opening),
        )
        publish(enrolled, native)
    scopes = {
        **native,
        "sponsor": commercial["owner"],
        "local_verdict_class": assurance.STAGES["FC-S"],
    }
    for actor in (
        commercial["owner"],
        native["worker"],
        native["reviewer"],
        native["arbiter"],
    ):
        assurance.add_successor_scope(c.custody, actor, sale["transaction"], scopes)
    fees = {
        label: c.performed(label)["fee"]
        for label in ("register-origin", "quote-origin")
    }
    expenses = {
        "paid_source_service": commercial["supplier_service"],
        "paid_source_transfer_fee": supplier["fee"],
        "paid_origin_worker_phase_fees": sum(
            row["fee"]
            for row in c.phases
            if row["signer"] == commercial["owner"] and row["action"] == "job_submit"
        ),
        "accrued_successor_review_stipend": terms_["stipends"]["FC-S"],
        "accrued_stipend_transfer_fee": c.chain.genesis["native_fees"]["transfer"],
        "accrued_successor_accept_settle_fees": 2
        * c.chain.compute_config()["base_fee"],
    }
    basis = {
        "paid_or_accrued_units": expenses,
        "prior_same_asset_expense_receipts": fees,
        "reserve": commercial["reserve"],
        "successor_principal": follow["principal"],
        "reinvestment_fee": c.chain.compute_config()["base_fee"],
        "sale_gross": commercial["licence_price"],
        "customer_purchase_and_use_fees_paid_by_buyer": commercial[
            "customer_purchase_fee"
        ]
        + commercial["customer_operating_fee"],
        "valuation": "Native units only. Initial commissioning awards are separate. External labor, commercial invoicing, and USD costs are reconciled independently.",
    }
    base_cost = c.folder / "successor/capital-basis.json"
    publish(base_cost, basis)
    active_cost = base_cost
    active_terms = native
    attached_approval = None
    if amendment is not None:
        amendment_data = wallet.read_json(amendment)
        original_scopes = wallet.read_json(
            c.folder / "successor/original-role-terms.json"
        )
        revised_scopes = wallet.read_json(
            c.folder / "successor/revised-role-terms.json"
        )
        refusal = c.folder / "adverse/original-reserved-successor-refusal.json"
        failed = wallet.read_json(refusal)
        require(
            scopes == original_scopes
            and {**original_scopes, "reviewer": amendment_data["native_reviewer"]}
            == revised_scopes
            and original_scopes["reviewer"] == amendment_data["technical_reviewer"]
            and amendment_data["purchase"] == sale["transaction"]
            and amendment_data["contract_sha256"]
            == mission["evaluation"]["contract_sha256"]
            and amendment_data["population_commitment"]
            == mission["evaluation"]["population_commitment"]
            and amendment_data["stage_population_sha256"]
            == mission["evaluation"]["populations"]["FC-S"]
            and amendment_data["original_refusal_sha256"] == sha(refusal.read_bytes())
            and failed["native_successor_escrow"] == 0
            and failed["native_head_unchanged"] is True,
            "Revised native reviewer requires a separately retained prior refusal and unchanged science",
        )
        for who in {
            commercial["owner"],
            native["worker"],
            native["reviewer"],
            native["arbiter"],
            revised_scopes["reviewer"],
        }:
            assurance.add_successor_amendment(
                c.custody,
                who,
                sale["transaction"],
                original_scopes,
                revised_scopes,
                amendment_data,
            )
        active_terms = {**native, "reviewer": revised_scopes["reviewer"]}
        if additional_cost is not None:
            authorized = wallet.read_json(additional_cost)
            require(
                authorized["schema"] == "civilization.review-amendment-cost.v1"
                and authorized["purchase"] == sale["transaction"]
                and authorized["amendment_sha256"] == sha(amendment.read_bytes())
                and authorized["native_reviewer"] == active_terms["reviewer"],
                "Added review costs do not match the independently frozen source and reviewer",
            )
            for label, amount in authorized["additional_accrued_test"].items():
                require(
                    label not in expenses and type(amount) is int and amount >= 0,
                    "Invalid additional review costs",
                )
                expenses[label] = amount
        active_cost = c.folder / "successor/revised-capital-basis.json"
        revised_basis = {
            **basis,
            "paid_or_accrued_units": expenses,
            "original_capital_basis_sha256": sha(base_cost.read_bytes()),
            "amendment_sha256": sha(amendment.read_bytes()),
            "technical_and_native_role_terms_sha256": assurance.fingerprint(
                revised_scopes
            ),
            "additional_cost_basis_sha256": sha(additional_cost.read_bytes())
            if additional_cost
            else None,
            "scope": "The signed native cost evidence commits the prior schedule and separate role-separation authorization. Exact native Job spec and expiry continue from the original frozen mission.",
        }
        publish(active_cost, revised_basis)
        attached_approval = sha(amendment.read_bytes())
    rec = c.performed("fund-successor")
    if not rec:
        prop = omega_capital.prepare(
            c.chain,
            commercial["owner"],
            purchase,
            active_terms,
            expense_receipts=[c.performed(k)["transaction"] for k in fees],
            expenses_units=sum(expenses.values()),
            cost_evidence=sha(active_cost.read_bytes()),
            refund_reserve_units=commercial["reserve"],
        )
        rec = origin.asset_intent(
            c,
            "fund-successor",
            prop,
            sha((c.folder / "successor/charter.json").read_bytes()),
            prepare_only=prepare_only,
        )
        if prepare_only:
            return rec
    inspection = omega_capital.inspect(c.chain, sale["transaction"])
    require(
        inspection["status"] == "open"
        and int(inspection["escrow_units"]) == follow["principal"],
        "Fresh funded successor was not open",
    )
    publish(
        c.folder / "successor/funding-receipt.json",
        {
            "head": rec["head"],
            "funded_principal": follow["principal"],
            "native_job": inspection["job"],
            "ref": rec,
            "sale": sale,
            "disposition": inspection,
            "opening": opening,
            "native_terms": active_terms,
            "absent_earlier_escrow_amendment_sha256": attached_approval,
            "active_capital_basis_sha256": sha(active_cost.read_bytes()),
        },
    )
    publish(anchor, rec["head"])
    return rec


def resolve_successor(c, evaluation_file, anchor, *, submit_only=False):
    mission = terms(c)
    follow = mission["terms"]["successor"]
    opening = wallet.read_json(c.folder / "successor/charter.json")
    funded = wallet.read_json(c.folder / "successor/funding-receipt.json")
    rated = wallet.read_json(evaluation_file)
    digest = sha(evaluation_file.read_bytes())
    require(
        wallet.read_json(anchor) == funded["head"]
        and rated["funding_checkpoint_sha256"] == sha(anchor.read_bytes())
        and rated["stage"] == "FC-S"
        and rated["stage_population_sha256"]
        == mission["evaluation"]["populations"]["FC-S"]
        and rated["population_commitment"]
        == mission["evaluation"]["population_commitment"]
        and rated["contract_sha256"] == mission["evaluation"]["contract_sha256"]
        and rated["reviewer_address"] == follow["reviewer"]
        and rated["parent_sha256"] == opening["qualified_origin_instrument_sha256"]
        and rated["instrument_sha256"] != rated["parent_sha256"]
        and HEX.fullmatch(rated["instrument_sha256"]),
        "Different funded successor, parent, reviewer or retained technical contract",
    )
    require(
        type(rated["eligible"]) is bool
        and rated["decision"] in {"GO", "NO-GO", "INCONCLUSIVE"}
        and rated["eligible"] == (rated["decision"] == "GO"),
        "Invalid independent successor decision",
    )
    destination = c.folder / "evaluations/FC-S.json"
    destination.parent.mkdir(exist_ok=True)
    if destination.exists():
        require(
            destination.read_bytes() == evaluation_file.read_bytes(),
            "Conflicting successor receipt",
        )
    else:
        with destination.open("xb") as output:
            output.write(evaluation_file.read_bytes())
    spec = wallet.read_json(c.folder / "successor/commission-terms.json")["spec"]
    identity = funded["native_job"]
    evidence = pin(
        "successor-evidence",
        [spec, digest, rated["delivery_sha256"], rated["parent_sha256"]],
    )
    decision = pin("successor-verdict", [evidence, digest, rated["decision"]])
    common = {"job": identity, "spec": spec, "evidence": evidence}
    routine = [
        ("submit", follow["worker"], common),
        (
            "review",
            funded.get("native_terms", follow)["reviewer"],
            {**common, "verdict": decision, "approve": rated["eligible"]},
        ),
    ]
    if rated["eligible"]:
        routine.extend(
            [
                ("accept", follow["sponsor"], {**common, "verdict": decision}),
                ("settle", follow["sponsor"], {"job": identity}),
            ]
        )
    for phase, who, inputs in routine:
        name = "fc-s-" + phase
        if c.performed(name):
            continue
        proposal = native_sdk.proposal(c.chain, who, "job_" + phase, inputs)
        approval = (
            {"binding": rated, "native_input": inputs} if phase == "review" else None
        )
        if phase == "review":
            publish(c.folder / "review-intents/FC-S.json", approval)
            if submit_only:
                return {"awaits": "FC-S reviewer", "job": identity}
        c.certify(name, proposal, approval=approval, evidence_sha256=digest)
    return {
        "status": c.chain._state["compute"]["jobs"][identity]["status"],
        "scope": "sale-derived FC-S native capital Job",
        "job": identity,
    }
