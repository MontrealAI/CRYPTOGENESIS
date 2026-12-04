"""Open the certified sale, expenses and scoped successor against independent native checkpoints."""

from cryptogenesis import ledger, wallet
from qualification.checkpoint_sync import state_head
from qualification.civilization_native import pin, require, sha
from qualification.civilization_native_commerce import read_external
from sovereign_compute import native_sdk, omega_capital


def receipt_digest(folder, name):
    return sha((folder / name).read_bytes())


def verify_customer(folder, labels, mission, expected_key):
    from qualification.civilization_economy import customer

    commerce = folder / "commerce"
    terms = mission["terms"]["commerce"]
    retained = wallet.read_json(commerce / "customer-key.json")
    enrollment = read_external(commerce / "customer-enrollment.json")
    authorization = read_external(commerce / "customer-authorization.json")
    key = retained["separate_spki_sha256"]
    if expected_key is not None:
        require(key == expected_key, "Unexpected payer enrollment identity")
    signed = customer.verify(
        authorization, enrollment, key, mission["inputs"]["customer_policy"]
    )
    purchase = labels["purchase-origin"]
    source = wallet.read_json(folder / "evaluations/FC-C.json")
    require(
        signed["primary"]["decision"] == "BUY"
        and signed["technical_eligible"] is True
        and signed["technical_receipt_sha256"]
        == receipt_digest(folder, "evaluations/FC-C.json")
        and all(
            source[name] == value for name, value in signed["technical_pins"].items()
        )
        and signed["certified_native_offer"]["native_transaction"]
        == labels["quote-origin"]["transaction"]
        and signed["native_amount_authorized_test"] == terms["licence_price"]
        and purchase["signer"] == signed["buyer_native_account"] == terms["customer"]
        and purchase["evidence_sha256"]
        == receipt_digest(commerce, "customer-authorization.json")
        and receipt_digest(commerce, "customer-enrollment.json")
        == retained["original_public_enrollment_sha256"]
        and labels["fc-c-settle"]["height"] < purchase["height"],
        "Purchase lacks its exact accepted order and qualified trial",
    )
    return {
        "authorization_sha256": purchase["evidence_sha256"],
        "customer_spki_sha256": key,
        "native_amount": signed["native_amount_authorized_test"],
        "buyer_all_in_ceiling": terms["customer_all_in_ceiling"],
    }


def verify_supplier(folder, labels, mission):
    terms = mission["terms"]["commerce"]
    bill = wallet.read_json(folder / "commerce/supplier-invoice.json")
    technical = wallet.read_json(folder / "evaluations/FC-C.json")
    full = read_external(folder / "commerce/supplier-independent-technical-report.json")
    (delivery,) = [
        row["physical"]
        for row in full["results"]
        if row["accepted"] and row["physical"]["classification"] == "verified-complete"
    ]
    ranges = delivery["ranges"]
    record = labels["supplier-payment"]
    amount = terms["supplier_service"]
    require(
        receipt_digest(folder, "commerce/supplier-independent-technical-report.json")
        == technical["evaluation_sha256"]
        == bill["technical_report_sha256"]
        and bill["technical_receipt_sha256"]
        == receipt_digest(folder, "evaluations/FC-C.json")
        and technical["delivery_sha256"] == bill["delivery_sha256"]
        and bill["physical_ranges"] == ranges
        and len(ranges) == bill["actual_requests"] > 0
        and sum(span["body_bytes"] for span in ranges)
        == bill["actual_source_bytes"]
        > 0
        and sum(span["body_bytes"] + span["fixed_bytes"] for span in ranges)
        == delivery["billed_bytes"]
        == technical["complete_resource_usage"]["case_cold_wire_bytes"]
        and bill["customer_authorization_sha256"]
        == receipt_digest(folder, "commerce/customer-authorization.json")
        and record["evidence_sha256"]
        == receipt_digest(folder, "commerce/supplier-invoice.json")
        and record["signer"] == terms["owner"]
        and record["account_deltas"][terms["supplier"]] == amount
        and record["account_deltas"][terms["owner"]] == -amount - record["fee"],
        "Source service or its native settlement differs from actual accepted physical ranges",
    )
    return {
        "supplier": terms["supplier"],
        "paid_units": amount,
        "transfer_fee": record["fee"],
        "measured_wire_bytes": delivery["billed_bytes"],
        "requests": len(ranges),
        "verified_output_bytes": delivery["output_bytes"],
        "transaction": record["transaction"],
    }


def verify_capital(folder, labels, packets, snapshots, mission, external_funding):
    require(
        external_funding is not None,
        "Supply the separately retained successor funding checkpoint",
    )
    funded = wallet.read_json(folder / "successor/funding-receipt.json")
    anchor = wallet.read_json(external_funding)
    signed = packets["fund-successor"]["body"]["payload"]["input"]
    original = wallet.read_json(folder / "successor/commission-terms.json")
    charter = wallet.read_json(folder / "successor/charter.json")
    active = funded["native_terms"]
    commercial = mission["terms"]["commerce"]
    allocation = omega_capital.inspect(
        snapshots["fund-successor"], labels["purchase-origin"]["transaction"]
    )
    record = labels["fund-successor"]
    require(
        state_head(snapshots["fund-successor"])
        == funded["head"]
        == record["head"]
        == anchor
        and funded["ref"] == record
        and funded["sale"] == labels["purchase-origin"]
        and funded["disposition"] == allocation
        and funded["opening"] == charter
        and pin("sale-funded-fc-s", charter) == original["spec"] == active["spec"]
        and signed["purchase"] == labels["purchase-origin"]["transaction"]
        and signed["successor"] == active
        and funded["native_job"]
        == allocation["job"]
        == omega_capital.job_id(signed["purchase"])
        and allocation["basis"]["cost_evidence"]
        == signed["cost_evidence"]
        == funded["active_capital_basis_sha256"]
        and allocation["sponsor"] == commercial["owner"]
        and int(allocation["escrow_units"])
        == mission["terms"]["successor"]["principal"]
        and int(allocation["gross_units"]) == commercial["licence_price"]
        and int(allocation["unallocated_units"]) >= 0,
        "The independently held funding checkpoint, signed commercial source, budget or escrow differs",
    )
    terms = mission["terms"]["successor"]
    grant = charter["supervised_research_grant"]
    source = wallet.read_json(folder / "evaluations/FC-I.json")["instrument_sha256"]
    retention = read_external(folder / "successor/retention-receipt.json")
    require(
        grant["retained_source_sha256"] == source
        and grant["principal"] == commercial["owner"]
        and grant["research_worker"] == terms["worker"]
        and grant["origin_flywheel_id"]
        == receipt_digest(folder, "successor/retained-flywheel.json")
        == retention["record"]
        and grant["owner_retention_receipt_sha256"]
        == receipt_digest(folder, "successor/retention-receipt.json")
        and grant["customer_licence_delegation"] is False,
        "Successor lacks the registered owner’s exact retained research grant",
    )
    note = funded["absent_earlier_escrow_amendment_sha256"]
    outcome = {
        "funding": allocation,
        "funding_checkpoint_sha256": sha(external_funding.read_bytes()),
        "owner_research_grant_sha256": receipt_digest(folder, "successor/charter.json"),
    }
    if note:
        refusal = wallet.read_json(
            folder / "adverse/original-reserved-successor-refusal.json"
        )
        amendment = wallet.read_json(
            folder / "successor/prospective-dual-review-amendment.json"
        )
        pre = snapshots["supplier-payment"]
        rejected = refusal["original_intent"]
        require(
            refusal["head"] == state_head(pre)
            and refusal["native_successor_escrow"] == 0
            and allocation["job"] not in pre._state["compute"]["jobs"]
            and amendment["original_refusal_sha256"]
            == receipt_digest(
                folder, "adverse/original-reserved-successor-refusal.json"
            )
            and note
            == receipt_digest(
                folder, "successor/prospective-dual-review-amendment.json"
            )
            and amendment["purchase"] == signed["purchase"]
            and amendment["contract_sha256"] == mission["evaluation"]["contract_sha256"]
            and amendment["stage_population_sha256"]
            == mission["evaluation"]["populations"]["FC-S"]
            and original["reviewer"]
            == amendment["technical_reviewer"]
            == terms["reviewer"]
            and active == {**original, "reviewer": amendment["native_reviewer"]}
            and rejected["payload"]["input"]["successor"] == original
            and rejected["payload"]["input"]["purchase"] == signed["purchase"],
            "The prospective reviewer correction did not preserve the original refused policy",
        )
        try:
            native_sdk.simulate(
                pre,
                pre.transaction("compute", commercial["owner"], rejected["payload"]),
            )
        except ledger.LedgerError as rejection:
            require(
                str(rejection) == refusal["refusal"], "Recorded native refusal differs"
            )
        else:
            raise ValueError(
                "The claimed unmodified commercial appointment was actually accepted"
            )
        basis = wallet.read_json(folder / "successor/revised-capital-basis.json")
        require(
            signed["cost_evidence"]
            == receipt_digest(folder, "successor/revised-capital-basis.json")
            and basis["amendment_sha256"] == note
            and basis["original_capital_basis_sha256"]
            == receipt_digest(folder, "successor/capital-basis.json")
            and basis["additional_cost_basis_sha256"]
            == receipt_digest(folder, "successor/prospective-review-expense.json")
            and sum(basis["paid_or_accrued_units"].values()) == signed["expenses_units"]
            and basis["reserve"] == signed["refund_reserve_units"],
            "The amended charges are absent from the owner-signed capital action",
        )
        outcome.update(original_refusal=refusal["refusal"], amendment_sha256=note)
    if "fc-s-review" in labels:
        from qualification import civilization_assurance_amendment as dual

        technical = wallet.read_json(folder / "evaluations/FC-S.json")
        review = packets["fc-s-review"]["body"]
        inp = review["payload"]["input"]
        evaluation_sha = receipt_digest(folder, "evaluations/FC-S.json")
        evidence = pin(
            "successor-evidence",
            [active["spec"], evaluation_sha, technical["delivery_sha256"], source],
        )
        verdict = pin(
            "successor-verdict", [evidence, evaluation_sha, technical["decision"]]
        )
        require(
            technical["reviewer_address"] == terms["reviewer"]
            and technical["funding_checkpoint_sha256"]
            == sha(external_funding.read_bytes())
            and technical["parent_sha256"] == source
            and technical["instrument_sha256"] != source
            and technical["contract_sha256"] == mission["evaluation"]["contract_sha256"]
            and technical["stage_population_sha256"]
            == mission["evaluation"]["populations"]["FC-S"]
            and technical["population_commitment"]
            == mission["evaluation"]["population_commitment"]
            and technical["eligible"] is (technical["decision"] == "GO")
            and review["actor"] == active["reviewer"]
            and inp
            == {
                "spec": active["spec"],
                "job": allocation["job"],
                "evidence": evidence,
                "verdict": verdict,
                "approve": technical["eligible"],
            }
            and packets["fc-s-submit"]["body"]["actor"] == active["worker"]
            and packets["fc-s-submit"]["body"]["payload"]["input"]
            == {k: inp[k] for k in ("job", "spec", "evidence")},
            "Successor review or submitted evidence differs from the scoped scientific decision",
        )
        if note:
            policy = wallet.read_json(
                folder / "assurance-successor/successor-amendments.json"
            )[active["reviewer"]]
            science = wallet.read_json(folder / "successor/scientific-result.json")
            require(
                policy["document"] == amendment
                and policy["technical_policy"]
                == pre.genesis["accounts"][original["reviewer"]]["policy"]
                and policy["native_policy"]
                == pre.genesis["accounts"][active["reviewer"]]["policy"],
                "Different independent reviewer signing policies",
            )
            outcome["scientific_countersignature_sha256"] = dual.verify(
                policy, technical, inp, science
            )
        outcome["technical_receipt_sha256"] = evaluation_sha
    for key, status in [("fc-s-settle", "settled"), ("fc-s-refund", "refunded")]:
        if key not in labels:
            continue
        final = omega_capital.inspect(snapshots[key], signed["purchase"])
        target = active["worker"] if status == "settled" else commercial["owner"]
        units = labels[key]["account_deltas"][target]
        require(
            "fc-s-review" in labels
            and ((status == "settled") is technical["eligible"])
            and final["status"] == status
            and int(final["escrow_units"]) == 0
            and units
            == active["amount"]
            - (labels[key]["fee"] if target == labels[key]["signer"] else 0),
            "Incorrect final sale-derived disposition",
        )
        outcome["terminal"] = final
    return outcome
