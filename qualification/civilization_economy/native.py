"""Read a separately pinned certified history and reconcile research, revenue and successor cash."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from cryptogenesis import sdk
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import observe_history
from sovereign_compute import omega_assets, omega_capital

from .customer import HERE, encode, load, require, sha, verify


def balance_sheet(
    folder, pin_path, pin_hash, terms_path=HERE / "terms.json", *, customer=None
):
    require(
        sha(pin_path.read_bytes()) == pin_hash,
        "wrong external terminal checkpoint file",
    )
    pin = load(pin_path)
    mission_path = folder / "prospective-mission.json"
    charter_path = folder / "charter.json"
    funding_path = folder / "funding-receipt.json"
    mission, charter, funding = [
        load(path) for path in (mission_path, charter_path, funding_path)
    ]
    terms_hash = sha(terms_path.read_bytes())
    require(
        mission["inputs"]["customer_policy"] == terms_hash
        and terms_hash in mission["inputs"].values()
        or any(
            isinstance(value, dict) and terms_hash in value.values()
            for value in mission["inputs"].values()
        ),
        "campaign did not commit the expected customer tender",
    )
    require(
        charter["mission_sha256"] == funding["mission_sha256"]
        and sha(mission_path.read_bytes()) == funding["mission_sha256"]
        and sha(charter_path.read_bytes()) == funding["charter_sha256"]
        and funding["only_commissions"]
        and funding["total_initial_escrow"] == 5500,
        "campaign funding or contractual provenance differs",
    )
    terms = mission["terms"]
    offers = terms["commerce"]
    buyer, seller = offers["customer"], offers["owner"]
    labels = {v["job"]: label for label, v in funding["escrows"].items()}
    stages = {entry["label"]: entry["stage"] for entry in terms["entitlements"]}
    grants, sales, fees, operation, transfers, allocations, rows = (
        [],
        [],
        [],
        [],
        [],
        [],
        [],
    )
    balances = {}
    supply = None
    amounts = Counter()
    declared = load(folder / "phases.json")
    require(
        len(declared) >= pin["height"] >= 4, "incomplete native accounting interval"
    )
    asset_purchases = set()

    def inspect(chain, block):
        nonlocal supply, balances
        new = {
            name: account["balance"]
            for name, account in chain._state["accounts"].items()
        }
        totals = sdk.native_supply(chain)
        if block is None:
            require(
                chain.genesis["native_asset"]["symbol"] == "TEST",
                "unexpected native unit",
            )
            supply = totals["total"]
            balances = new
            return
        require(totals["total"] == supply, "native supply changed")
        h = chain.height
        action_file = folder / "actions" / f"{h:08d}.json"
        assignment = load(action_file)
        (packet,) = block["body"]["transactions"]
        require(
            assignment["packet"] == packet, "action not the certified signed packet"
        )
        tx = transaction_id(packet)
        body = packet["body"]
        actor = body["actor"]
        payload = body["payload"]
        method = payload.get("action", body["kind"])
        data = payload.get("input", {})
        receipt = chain._state.get("compute", {}).get("receipts", {}).get(tx)
        if body["kind"] == "compute":
            require(
                receipt and receipt["status"] == "committed",
                "missing successful compute receipt",
            )
        fee = receipt["fee"] if receipt else payload.get("fee", 0)
        payer = (
            (receipt or {})
            .get("capital_fee", {})
            .get("payer", payload.get("fee_sponsor", {}).get("account", actor))
        )
        delta = {
            n: value - balances[n] for n, value in new.items() if value != balances[n]
        }
        phase = assignment["phase"]
        row = {
            "height": h,
            "transaction": tx,
            "signer": actor,
            "action": method,
            "phase": phase,
            "fee": fee,
            "account_deltas": delta,
            "supply": totals,
            "head": state_head(chain),
            "evidence_sha256": assignment["evidence_sha256"],
        }
        require(
            row == declared[h - 1], "phase rollup does not match the signed transition"
        )
        if h == funding["head"]["height"]:
            require(
                state_head(chain) == funding["head"],
                "first escrow head differs from frozen funding",
            )
        fees.append(
            {
                "transaction": tx,
                "height": h,
                "payer": payer,
                "test": fee,
                "phase": phase,
            }
        )
        event = {
            "height": h,
            "transaction": tx,
            "phase": phase,
            "evidence_sha256": assignment["evidence_sha256"],
        }
        if receipt and "capital_sale" in receipt:
            sale = receipt["capital_sale"]
            require(
                sale
                == {"seller": seller, "buyer": buyer, "gross": offers["licence_price"]}
                and tx not in asset_purchases
                and actor == buyer,
                "unexpected sale counterparty, duplicate or amount",
            )
            require(
                customer is not None,
                "certified sale requires the separately enrolled customer authorization",
            )
            order = verify(*customer, terms_hash)
            require(
                order["primary"]["decision"] == "BUY"
                and order["technical_eligible"]
                and order["native_amount_authorized_test"] == sale["gross"]
                and order["technical_receipt_sha256"]
                == sha((folder / "evaluations/FC-C.json").read_bytes()),
                "sale differs from the actual signed customer delivery",
            )
            require(
                new[seller] - balances[seller] == sale["gross"]
                and balances[buyer] - new[buyer] == sale["gross"] + fee,
                "gross does not reconcile with the sale cash movements",
            )
            asset_purchases.add(tx)
            sales.append(
                {
                    **event,
                    **sale,
                    "customer_order": order["exact_order_id"],
                    "buyer_fee": fee,
                }
            )
        if method == "job_commission":
            job = data["job"]
            require(
                job in labels and funding["escrows"][labels[job]]["transaction"] == tx,
                "unrecognized initial commission",
            )
        if method in ("job_settle", "job_refund"):
            job_id = data["job"]
            job = chain._state["compute"]["jobs"][job_id]
            stage = stages[labels[job_id]] if job_id in labels else "FC-S"
            require(stage != "FC-S" or "capital" in job, "unrecognized successor")
            key = (
                "research_awards_paid"
                if method == "job_settle"
                else "research_principal_refunded"
            )
            amounts[key] += job["amount"]
            grants.append(
                {
                    **event,
                    "stage": stage,
                    "classification": key,
                    "test": job["amount"],
                    "recipient": job["worker"]
                    if method == "job_settle"
                    else job["sponsor"],
                }
            )
        if body["kind"] == "transfer":
            transfers.append(
                {
                    **event,
                    "payer": actor,
                    "recipient": payload["to"],
                    "test": payload["amount"],
                    "fee": fee,
                }
            )
        if method == omega_capital.ACTION:
            require(
                data["purchase"] in asset_purchases,
                "successor lacks an earlier checked cash sale",
            )
            job_id = omega_capital.job_id(data["purchase"])
            job = chain._state["compute"]["jobs"][job_id]
            basis = job["capital"]
            math = omega_capital.accounting(basis, job["amount"])
            original_cost = folder / "successor/capital-basis.json"
            amended_cost = folder / "successor/revised-capital-basis.json"
            candidates = [
                path
                for path in (original_cost, amended_cost)
                if path.exists() and sha(path.read_bytes()) == basis["cost_evidence"]
            ]
            require(
                len(candidates) == 1,
                "certified sale-funded budget has no unique original",
            )
            budget_path = candidates[0]
            amendment_value = None
            if budget_path == amended_cost:
                amendment_path = (
                    folder / "successor/prospective-dual-review-amendment.json"
                )
                refusal_path = (
                    folder / "adverse/original-reserved-successor-refusal.json"
                )
                amendment_value = load(amendment_path)
                refusal = load(refusal_path)
                require(
                    load(budget_path)["amendment_sha256"]
                    == sha(amendment_path.read_bytes())
                    and load(budget_path)["original_capital_basis_sha256"]
                    == sha(original_cost.read_bytes())
                    and amendment_value["original_refusal_sha256"]
                    == sha(refusal_path.read_bytes())
                    and refusal["native_successor_escrow"] == 0
                    and refusal["native_head_unchanged"] is True
                    and amendment_value["purchase"] == data["purchase"]
                    and amendment_value["native_reviewer"] == job["reviewer"]
                    and amendment_value["technical_reviewer"]
                    == terms["successor"]["reviewer"],
                    "amended reviewer, former refusal or expense schedule not bound to this receipt",
                )
            charter_file = folder / "successor/charter.json"
            budget = load(budget_path)
            opening = load(charter_file)
            require(
                basis["cost_evidence"] == sha(budget_path.read_bytes())
                and data["successor"]["spec"]
                == digest("civilization-native-sale-funded-fc-s-v1", opening)
                and opening["realized_sale"] == data["purchase"]
                and opening["supplier_receipt"] in {t["transaction"] for t in transfers}
                and job["sponsor"] == seller
                and job["worker"] == terms["successor"]["worker"]
                and job["worker"] != seller
                and opening["allocation_judgment"]["ring_fenced_units"]
                == offers["reserve"],
                "unbound successor decision, liability budget or worker",
            )
            expense_ledger = budget["paid_or_accrued_units"]
            require(
                sum(expense_ledger.values()) == basis["expenses_units"]
                and expense_ledger["paid_source_service"] == offers["supplier_service"]
                and expense_ledger["accrued_successor_review_stipend"]
                == terms["stipends"]["FC-S"],
                "unreconciled economic liabilities",
            )

            supplier_paid = [
                t
                for t in transfers
                if t["payer"] == seller and t["recipient"] == offers["supplier"]
            ]
            require(
                sum(t["test"] for t in supplier_paid) == offers["supplier_service"]
                and basis["expenses_units"] >= offers["supplier_service"],
                "successor lacks certified supplier cash payment",
            )
            require(
                job["amount"] <= terms["successor"]["principal"]
                and basis["refund_reserve_units"] >= offers["reserve"]
                and int(math["unallocated_units"]) >= 0,
                "successor uses protected or unearned proceeds",
            )
            by_tx = {f["transaction"]: f for f in fees}
            require(
                all(
                    by_tx[k]["payer"] == seller and by_tx[k]["test"] == v
                    for k, v in basis["fees"].items()
                ),
                "seller cost does not match a certified fee",
            )
            allocations.append(
                {
                    **event,
                    "job": job_id,
                    "principal": job["amount"],
                    "basis": basis,
                    "accounting": math,
                    "signed_budget_sha256": sha(budget_path.read_bytes()),
                    "prospective_role_amendment": amendment_value,
                    "signed_research_judgment_sha256": sha(charter_file.read_bytes()),
                    "research_judgment": opening["allocation_judgment"],
                    "paid_and_accrued_cost_breakdown": expense_ledger,
                    "certified_supplier_transfers": [
                        t["transaction"] for t in supplier_paid
                    ],
                }
            )
        if (
            actor in (buyer, seller)
            and method == "invoke"
            and data.get("contract") == offers["asset_contract"]
            and data.get("call", {}).get("operation") == omega_assets.OPS["operate"]
        ):
            operation.append({**event, "actor": actor, "fee": fee})
        rows.append(row)
        balances = new

    chain = observe_history(folder / "genesis.json", folder / "seals", pin, inspect)
    require(
        state_head(chain) == pin, "replayed state, block, network or height differs"
    )
    require(
        len(sales) <= 1 and len(allocations) <= 1,
        "a single discrete new customer order was authorized",
    )
    jobs = {}
    for job_id, job in chain._state["compute"]["jobs"].items():
        stage = stages[labels[job_id]] if job_id in labels else "FC-S"
        jobs[stage] = {
            k: job[k]
            for k in (
                "amount",
                "escrow",
                "status",
                "sponsor",
                "worker",
                "reviewer",
                "arbiter",
            )
        }
    stipends = [t for t in transfers if t["phase"].endswith("-stipend")]
    for t in stipends:
        stage = t["phase"].removesuffix("-stipend").upper()
        require(
            terms["stipends"][stage] == t["test"],
            "review stipend differs from agreed schedule",
        )
    seller_fees = sum(f["test"] for f in fees if f["payer"] == seller)
    paid_supplier = sum(
        t["test"]
        for t in transfers
        if t["payer"] == seller and t["recipient"] == offers["supplier"]
    )
    gross = sum(s["gross"] for s in sales)
    advance = sum(a["principal"] for a in allocations)
    seller_comp = sum(t["test"] for t in stipends if t["payer"] == seller)
    reserve = offers["reserve"] if sales else 0
    refunds = sum(a["basis"]["refund_units"] for a in allocations)
    solvent = (
        gross - seller_fees - paid_supplier - seller_comp - refunds - reserve - advance
    )
    eligible_research = {
        stage: job["amount"]
        for stage, job in jobs.items()
        if job["status"] in {"accepted", "settled"}
    }
    earned_unpaid = {
        stage: job["amount"]
        for stage, job in jobs.items()
        if job["status"] == "accepted"
    }
    recovered = sum(
        t["test"]
        for t in grants
        if t["classification"] == "research_principal_refunded"
        and t["stage"] == "FC-S"
        and t["recipient"] == seller
    )
    unspent_liabilities = {}
    if sales and paid_supplier < offers["supplier_service"]:
        unspent_liabilities["accrued_source_service"] = (
            offers["supplier_service"] - paid_supplier
        )
        unspent_liabilities["source_service_payout_fee"] = chain.genesis["native_fees"][
            "transfer"
        ]
    if allocations:
        expenses = allocations[0]["paid_and_accrued_cost_breakdown"]
        phases = {r["phase"] for r in rows}
        if "fc-s-stipend" not in phases:
            unspent_liabilities["independent_reviewer_stipend"] = expenses[
                "accrued_successor_review_stipend"
            ]
            unspent_liabilities["independent_reviewer_payout_fee"] = expenses[
                "accrued_stipend_transfer_fee"
            ]
        # Additional unspent budget is still subject to the originally signed restriction.
        original_keys = {
            "paid_source_service",
            "paid_source_transfer_fee",
            "paid_origin_worker_phase_fees",
            "accrued_successor_review_stipend",
            "accrued_stipend_transfer_fee",
            "accrued_successor_accept_settle_fees",
        }
        for category in expenses.keys() - original_keys:
            unspent_liabilities[category] = expenses[category]
        if jobs["FC-S"]["status"] not in ("refunded", "settled"):
            service_due = expenses["accrued_successor_accept_settle_fees"]
            covered = sum(
                f["test"]
                for f in fees
                if f["payer"] == seller and f["phase"] in ("fc-s-accept", "fc-s-settle")
            )
            unspent_liabilities["possible_acceptance_and_settlement"] = max(
                0, service_due - covered
            )
    residual = solvent + recovered - sum(unspent_liabilities.values()) if sales else 0
    # Commerce transfer and mandatory customer operation are separate. Count only a certified post-sale use.
    post_sale_use = [
        o
        for o in operation
        if sales and o["actor"] == buyer and o["height"] > sales[0]["height"]
    ]
    return {
        "schema": "sovereign.civilization.native-economic-replay.v1",
        "authority": "SIMULATED / one administrator / valueless TEST",
        "checkpoint_sha256": pin_hash,
        "head": pin,
        "terms_sha256": terms_hash,
        "genesis_sha256": sha((folder / "genesis.json").read_bytes()),
        "mission_sha256": funding["mission_sha256"],
        "funding_receipt_sha256": sha(funding_path.read_bytes()),
        "original_sponsored_principal_test": funding["total_initial_escrow"],
        "funded_jobs": jobs,
        "sponsored_or_successor_awards_earned_test": eligible_research,
        "earned_unpaid_research_test": earned_unpaid,
        "research_awards_paid_test": amounts["research_awards_paid"],
        "sponsored_principal_refunded_test": amounts["research_principal_refunded"],
        "commerce_gross_earned_and_collected_test": gross,
        "commercial_orders_test": len(sales),
        "postpurchase_operations": post_sale_use,
        "fully_delivered_paid_orders": int(bool(sales and post_sale_use)),
        "seller_fees_paid_all_test": seller_fees,
        "supplier_reimbursement_paid_test": paid_supplier,
        "reviewer_stipends_paid_all_test": sum(t["test"] for t in stipends),
        "seller_paid_stipends_test": seller_comp,
        "sale_refunds_paid_test": refunds,
        "sale_refund_maintenance_reserve_test": reserve,
        "actual_sale_funded_successor_principal_test": advance,
        "sale_cash_after_paid_fees_supplier_review_reserve_and_successor_test": solvent
        if sales
        else 0,
        "potential_or_unpaid_successor_liabilities_test": unspent_liabilities,
        "successor_second_native_review_fees_actually_incurred_test": sum(
            f["test"]
            for f in fees
            if f["phase"] == "fc-s-review"
            and allocations
            and allocations[0]["prospective_role_amendment"]
        ),
        "sale_funded_principal_recovered_to_seller_test": recovered,
        "unrestricted_sale_cash_after_liabilities_test": residual,
        "canonical_capital_unallocated_test": int(
            allocations[0]["accounting"]["unallocated_units"]
        )
        if allocations
        else None,
        "total_fees_paid_test": sum(f["test"] for f in fees),
        "conserved_native_supply": sdk.native_supply(chain),
        "payments": grants,
        "stipends": stipends,
        "transfers": transfers,
        "sales": sales,
        "successor_capital": allocations,
        "fees": fees,
        "audit": {
            "checked_transactions": len(rows),
            "certified_phase_rows_sha256": sha(encode(rows)),
            "end_balances_touched": {
                n: balances[n]
                for n in sorted({k for r in rows for k in r["account_deltas"]})
            },
        },
        "external_customers": 0,
        "actual_external_revenue_usd": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--head", type=Path, required=True)
    parser.add_argument("--head-sha256", required=True)
    parser.add_argument("--customer-authorization", type=Path)
    parser.add_argument("--customer-enrollment", type=Path)
    parser.add_argument("--customer-key-sha256")
    args = parser.parse_args()
    provided = [
        args.customer_authorization,
        args.customer_enrollment,
        args.customer_key_sha256,
    ]
    require(
        all(provided) or not any(provided),
        "provide the three customer arguments together",
    )
    customer = (
        (
            load(args.customer_authorization),
            load(args.customer_enrollment),
            args.customer_key_sha256,
        )
        if all(provided)
        else None
    )
    print(
        encode(
            balance_sheet(args.folder, args.head, args.head_sha256, customer=customer)
        ).decode(),
        end="",
    )


if __name__ == "__main__":
    main()
