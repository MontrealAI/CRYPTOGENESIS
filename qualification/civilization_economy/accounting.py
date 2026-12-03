"""Price evidenced work and customer alternatives without treating native TEST as real revenue."""

import argparse
import base64
import math
import tempfile
from pathlib import Path

from .customer import HERE, encode, load, openssl, require, sha


def value(record, expression):
    """Read known numeric observations from an authenticated original; plain numbers are disclosed estimates."""
    if isinstance(expression, list):
        return sum(value(record, term) for term in expression)
    if isinstance(expression, dict) and set(expression) == {"maximum"}:
        return max((value(record, term) for term in expression["maximum"]), default=0)
    if isinstance(expression, (int, float)):
        require(expression >= 0 and math.isfinite(expression), "invalid observation")
        return expression
    parts = expression.split("/")
    v = record
    for key in parts:
        v = v[int(key)] if isinstance(v, list) else v[key]
    require(
        type(v) in (int, float) and v >= 0 and math.isfinite(v),
        "non-numeric resource observation",
    )
    return v


def resource_rows(directory, spec):
    rows = []
    identities = set()
    for source in spec["sources"]:
        path = directory / source["file"]
        require(
            path.resolve().is_relative_to(directory.resolve()),
            "source escapes the evidence directory",
        )
        require(
            sha(path.read_bytes()) == source["sha256"],
            "changed resource source: " + source["file"],
        )
        record = load(path)
        for event in source["observations"]:
            name = event["name"]
            require(name not in identities, "overlapping resource observation identity")
            identities.add(name)

            def units(label, default=0, *, event=event, record=record):
                raw = event.get(label, default)
                if isinstance(raw, dict):
                    return value(record, raw["value"]) * raw.get("scale", 1)
                return value(record, raw)

            cpu = units("cpu_seconds")
            wall = units("wall_seconds")
            peak = units("peak_rss_kib")
            retained = units("retained_bytes")
            network = units("chargeable_transfer_bytes")
            require(
                event["treatment"] in {"fixed", "marginal", "disclosed_only"}
                and event["role"]
                in {"engineering", "review", "administration", "automation"},
                "invalid economic allocation",
            )
            rows.append(
                {
                    "name": name,
                    "source_file": source["file"],
                    "source_sha256": source["sha256"],
                    "treatment": event["treatment"],
                    "role": event["role"],
                    "note": event["note"],
                    "cpu_seconds": cpu,
                    "wall_seconds": wall,
                    "peak_rss_kib": peak,
                    "gibibyte_seconds_at_peak": wall * peak / (1024**2),
                    "retained_bytes": retained,
                    "chargeable_transfer_bytes": network,
                    "observed_role_window_minutes": units("role_window_seconds") / 60,
                }
            )
    return rows


def price(terms, rows, *, paid_orders):
    usd = terms["usd_model"]
    require(
        type(paid_orders) is int and paid_orders in (0, 1),
        "only one distinct managed site was commissioned",
    )
    labor_rates = {
        "engineering": usd["engineer_per_hour"],
        "review": usd["review_per_hour"],
        "administration": usd["administration_per_hour"],
    }
    floors = usd["unmetered_build_minutes"]
    observed = {
        r: sum(
            e["observed_role_window_minutes"]
            for e in rows
            if e["role"] == r and e["treatment"] == "fixed"
        )
        for r in labor_rates
    }
    fixed_minutes = {
        r: max(n, observed[r])
        for r, n in {
            "engineering": floors["research_and_engineering"],
            "review": floors["review"],
            "administration": floors["administration"],
        }.items()
    }
    fixed_labor = sum(fixed_minutes[r] * labor_rates[r] / 60 for r in labor_rates)
    service = usd["per_ticket_minutes"]
    marginal_labor = (
        (service["delivery_engineering"] + service["maintenance"])
        * labor_rates["engineering"]
        + service["proof_review"] * labor_rates["review"]
        + service["administration"] * labor_rates["administration"]
    ) / 60

    def nonlabor(treatment, network):
        group = [r for r in rows if r["treatment"] == treatment]
        return {
            "metered_cpu_replacement_usd": sum(r["cpu_seconds"] for r in group)
            / 3600
            * usd["cloud_vcpu_hour_usd"],
            "metered_peak_memory_upper_allocation_usd": sum(
                r["gibibyte_seconds_at_peak"] for r in group
            )
            / 3600
            * usd["cloud_gb_hour_usd"],
            "metered_egress_scenario_usd": sum(
                r["chargeable_transfer_bytes"] for r in group
            )
            / 1e9
            * network,
            "measured_retention_one_month_usd": sum(r["retained_bytes"] for r in group)
            / 1e9
            * usd["storage_usd_per_gb_month_scenario"],
        }

    def scenario(name, labor_scale, demand_price, model_name, network):
        inference = usd["inference_sensitivity"][model_name]
        model = (
            inference["input_tokens"] * usd["input_usd_per_million"]
            + inference["output_tokens"] * usd["output_usd_per_million"]
        ) / 1e6
        fixed_machine = nonlabor("fixed", network)
        marginal_machine = nonlabor("marginal", network)
        fixed = fixed_labor * labor_scale + model + sum(fixed_machine.values())
        marginal = marginal_labor * labor_scale + sum(marginal_machine.values())
        margin = demand_price - marginal
        break_even = math.ceil(fixed / margin) if margin > 0 else None
        counts = sorted(
            {0, 1, 5, 10, 12, 20, *([] if break_even is None else [break_even])}
        )
        return {
            "name": name,
            "fixed_role_cost_usd": round(fixed_labor * labor_scale, 6),
            "fixed_machine": fixed_machine,
            "modeled_inference_usd": model,
            "inference_tokens_scenario": inference,
            "marginal_service_labor_usd": round(marginal_labor * labor_scale, 6),
            "marginal_machine": marginal_machine,
            "modeled_value_per_distinct_paid_site_usd": demand_price,
            "fixed_cost_usd": round(fixed, 6),
            "marginal_cost_usd": round(marginal, 6),
            "contribution_per_additional_distinct_site_usd": round(margin, 6),
            "hypothetical_break_even_distinct_paid_sites": break_even,
            "economic_observed_completed_native_orders": paid_orders,
            "modeled_service_value_at_observed_order_count_usd": demand_price
            * paid_orders,
            "fully_loaded_cost_at_observed_order_count_usd": round(
                fixed + marginal * paid_orders, 6
            ),
            "net_value_at_observed_order_count_usd": round(
                demand_price * paid_orders - (fixed + marginal * paid_orders), 6
            ),
            "volume_sensitivity": [
                {
                    "distinct_site_orders": count,
                    "net_modeled_usd": round(margin * count - fixed, 6),
                }
                for count in counts
            ],
        }

    scenarios = [
        scenario(
            "base",
            1,
            usd["managed_ticket_usd"],
            "base",
            usd["outbound_usd_per_decimal_gb"],
        ),
        scenario(
            "lower-cost higher-value / usage inside free transfer allowance",
            0.75,
            usd["maximum_modeled_service_value_usd"],
            "low",
            0,
        ),
        scenario(
            "higher-cost lower-value / paid transfer",
            1.5,
            usd["managed_ticket_usd"] * 0.75,
            "high",
            usd["outbound_usd_per_decimal_gb"],
        ),
        scenario(
            "equivalent incumbent or free self-service wins the same order",
            1,
            0,
            "base",
            usd["outbound_usd_per_decimal_gb"],
        ),
    ]
    return {
        "schema": "sovereign.civilization.full-cost-sensitivity.v1",
        "currency": "USD comparison only; no native conversion",
        "labor_rates_assumed_usd_per_hour": labor_rates,
        "fixed_minutes_charged": fixed_minutes,
        "nonoverlapping_measured_role_window_minutes": observed,
        "engineering_minutes_for_failed_or_abandoned_paths_within_fixed_assumption": floors[
            "failed_paths_engineering_within_research_minimum"
        ],
        "per_ticket_service_minutes": service,
        "discrete_new_paid_sites_observed": paid_orders,
        "source_invoices_or_timesheets_available": False,
        "actual_billed_program_cost_usd": None,
        "actual_tokens_billed": None,
        "actual_external_revenue_usd": 0,
        "external_customer_orders": 0,
        "pricing_basis": terms["sources"],
        "scenarios": scenarios,
        "interpretation": "Prices substitute for unbilled resources. Roles and model consumption are scenarios. CPU, wall, storage and transfer derive from retained originals where measured. Overlapping timing and replay-only diagnostics are labeled. Network prices show billable or free-tier cases; storage assumes one month. Unobserved preparation, key management, operator support and adverse routes remain in the fixed role floors. Volume rows describe different future customers; no repeated demonstration earns revenue.",
    }


def economic_record(evidence, manifest, native, ordinary, buyer):
    from .customer import verify
    from .ordinary import readback

    spec = load(manifest)
    native_state = load(native)
    require(
        sha(native.read_bytes()) == spec["native_replay_sha256"],
        "different native economic replay",
    )
    require(
        native_state["schema"] == "sovereign.civilization.native-economic-replay.v1",
        "unexpected native state",
    )
    obs = resource_rows(evidence, spec)
    commercial = {}
    if ordinary or buyer:
        require(
            ordinary and buyer,
            "both matched ordinary benchmark and buyer authorization required",
        )
        packet, enrollment, external_key = buyer
        terms_hash = sha((HERE / "terms.json").read_bytes())
        order = verify(load(packet), load(enrollment), external_key, terms_hash)
        proof = load(ordinary)
        require(
            sha(ordinary.read_bytes()) == order["ordinary_proof_sha256"]
            and order["ordinary_checkpoint_sha256"]
            == spec["ordinary_checkpoint_sha256"],
            "buyer benchmark differs from separate conventional checkpoint",
        )
        cold = readback(
            proof, spec["ordinary_checkpoint_sha256"], order["technical_receipt_sha256"]
        )
        require(
            not native_state["commercial_orders_test"]
            or order["primary"]["decision"] == "BUY",
            "settlement without customer authorization",
        )
        commercial = {
            "decision": order["primary"],
            "incumbent": order["mandatory_incumbent_counterfactual"],
            "lower_offer": order["cheaper_qualified_bid_control"],
            "self_service": order["self_service_equivalence_control"],
            "signed_customer_sha256": sha(packet.read_bytes()),
            "technical_receipt_sha256": order["technical_receipt_sha256"],
            "ordinary_control": cold,
            "ordinary_timing_and_bytes": proof["metrics"],
        }
    else:
        require(
            not native_state["commercial_orders_test"],
            "settled sale requires detached order",
        )
    model = price(
        load(HERE / "terms.json"),
        obs,
        paid_orders=native_state["fully_delivered_paid_orders"],
    )
    base = model["scenarios"][0]
    paid = native_state["fully_delivered_paid_orders"]
    operating = {
        "status": "PAID_AND_EXERCISED_TEST_ONLY" if paid else "NO_COMPLETED_PAID_SITE",
        "customer_gross_test": native_state["commerce_gross_earned_and_collected_test"],
        "paid_supplier_test": native_state["supplier_reimbursement_paid_test"],
        "reserve_test": native_state["sale_refund_maintenance_reserve_test"],
        "genuinely_committed_successor_test": native_state[
            "actual_sale_funded_successor_principal_test"
        ],
        "cash_after_all_listed_liabilities_test": native_state.get(
            "unrestricted_sale_cash_after_liabilities_test",
            native_state[
                "sale_cash_after_paid_fees_supplier_review_reserve_and_successor_test"
            ],
        ),
        "external_market_wealth_demonstrated": False,
    }
    conditional_margin = {
        "status": "POSITIVE_CONDITIONAL_UNIT_CONTRIBUTION"
        if paid and base["contribution_per_additional_distinct_site_usd"] > 0
        else "NO_OBSERVED_POSITIVE_UNIT_CONTRIBUTION",
        "actual_distinct_paid_exercise_sites": paid,
        "unit_value_assumption_usd": base["modeled_value_per_distinct_paid_site_usd"],
        "unit_cost_assumption_usd": base["marginal_cost_usd"],
        "shadow_unit_contribution_usd": base[
            "contribution_per_additional_distinct_site_usd"
        ],
        "positive_vs_incumbent_equivalent_demonstrated": False,
    }
    full = {
        "status": "WHOLE_PROGRAM_MODELED_DEFICIT"
        if base["net_value_at_observed_order_count_usd"] < 0
        else "WHOLE_PROGRAM_MODELED_BREAK_EVEN_OR_ABOVE",
        "modeled_net_usd": base["net_value_at_observed_order_count_usd"],
        "actual_external_cash_usd": 0,
        "hypothetical_break_even_distinct_paid_sites": base[
            "hypothetical_break_even_distinct_paid_sites"
        ],
        "actually_earned_external_orders": 0,
        "positive_new_wealth_demonstrated": False,
    }
    return {
        "schema": "sovereign.civilization.economic-conclusion.v1",
        "cg08_dispositions": {
            "operating_test_treasury": operating,
            "incremental_managed_site_scenario": conditional_margin,
            "whole_program_complete_cost": full,
        },
        "institution": "One administration, valueless exercise",
        "native": native_state,
        "customer_and_counterfactual": commercial,
        "cost_inputs": obs,
        "cost_input_manifest_sha256": sha(manifest.read_bytes()),
        "resource_coverage_notes": spec["unmetered_and_overlap"],
        "real_currency_and_external_orders": {
            "actual_external_customers": 0,
            "actual_external_cash_collected_usd": 0,
            "actual_external_trade": False,
            "actual_staff_or_model_bill_available": False,
            "actual_billed_cost_usd": None,
        },
        "usd_scenarios": model,
        "base_whole_program_meets_modeled_break_even": model["scenarios"][0][
            "net_value_at_observed_order_count_usd"
        ]
        >= 0,
        "ordinary_necessity_assessment": "A single-operator ordinary signed SQLite checkout and isolated worker can deliver equivalent managed rights, audit history and escrow functions in this exercise. Native certificates establish the selected test network's common governed state; organizational independence and positive external demand are unobserved.",
    }


def attest(record):
    with tempfile.TemporaryDirectory(prefix="economic-engineering-evidence-") as temp:
        path = Path(temp)
        key = path / "private"
        openssl(["genpkey", "-algorithm", "ED25519", "-out", key])
        pub = openssl(["pkey", "-in", key, "-pubout", "-outform", "DER"])
        cs = sha(encode(record))
        statement = {
            "schema": "sovereign.civilization.economic-evidence-signature.v1",
            "scope": "AUTOMATED ECONOMIC ENGINEERING EXERCISE / ONE ADMINISTRATOR / NO OUTSIDE AUTHORITY",
            "report_sha256": cs,
            "spki_sha256": sha(pub),
            "external_financial_standing": False,
        }
        (path / "statement").write_bytes(encode(statement))
        sig = openssl(
            ["pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", path / "statement"]
        )
        return {
            "statement": statement,
            "public_key_der_b64": base64.b64encode(pub).decode(),
            "signature_ed25519_b64": base64.b64encode(sig).decode(),
        }


def check_attestation(record, signature, expected_key):
    data = signature["statement"]
    pub = base64.b64decode(signature["public_key_der_b64"], validate=True)
    require(
        sha(encode(record)) == data["report_sha256"]
        and sha(pub) == data["spki_sha256"] == expected_key
        and data["external_financial_standing"] is False
        and data["schema"] == "sovereign.civilization.economic-evidence-signature.v1",
        "economic conclusion, signer or authority differs",
    )
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "key").write_bytes(pub)
        (path / "data").write_bytes(encode(data))
        (path / "signature").write_bytes(
            base64.b64decode(signature["signature_ed25519_b64"], validate=True)
        )
        openssl(
            [
                "pkeyutl",
                "-verify",
                "-rawin",
                "-pubin",
                "-keyform",
                "DER",
                "-inkey",
                path / "key",
                "-in",
                path / "data",
                "-sigfile",
                path / "signature",
            ]
        )
    return {
        "verified": True,
        "spki_sha256": expected_key,
        "report_sha256": data["report_sha256"],
        "external_financial_authority": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("report")
    run.add_argument("--evidence", type=Path, required=True)
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--native", type=Path, required=True)
    run.add_argument("--ordinary", type=Path)
    run.add_argument("--buyer", type=Path)
    run.add_argument("--enrollment", type=Path)
    run.add_argument("--buyer-key-sha256")
    issue = sub.add_parser("sign")
    issue.add_argument("--report", type=Path, required=True)
    cold = sub.add_parser("verify")
    cold.add_argument("--report", type=Path, required=True)
    cold.add_argument("--signature", type=Path, required=True)
    cold.add_argument("--key-sha256", required=True)
    args = parser.parse_args()
    if args.action == "report":
        options = [args.buyer, args.enrollment, args.buyer_key_sha256]
        require(all(options) or not any(options), "supply all three customer bindings")
        result = economic_record(
            args.evidence,
            args.manifest,
            args.native,
            args.ordinary,
            options if all(options) else None,
        )
    elif args.action == "sign":
        result = attest(load(args.report))
    else:
        result = check_attestation(
            load(args.report), load(args.signature), args.key_sha256
        )
    print(encode(result).decode(), end="")


if __name__ == "__main__":
    main()
