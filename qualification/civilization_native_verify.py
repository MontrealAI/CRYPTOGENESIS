"""Independently replay the public economic history with externally retained funding and current native anchors."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis import sdk, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.civilization_native import (
    charter,
    pin,
    publish,
    replay,
    require,
    row,
    sha,
)
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import (
    frontier_capture as capture,
    omega_assets,
    omega_commerce,
)


def check(
    folder,
    funding,
    terminal,
    *,
    max_blocks=256,
    successor_funding=None,
    customer_key=None,
):
    first, trusted = wallet.read_json(funding), wallet.read_json(terminal)
    history = replay(folder, trusted, max_blocks=max_blocks)
    require(
        trusted["height"] >= first["height"] > 0
        and first["chain_id"] == trusted["chain_id"],
        "Wrong funded prefix or terminal",
    )
    state = StandardNativeLedger(history.ledger.genesis, StandardCrypto())
    origin = folder / "prospective-mission.json"
    mission = wallet.read_json(origin)
    frozen = wallet.read_json(folder / "charter.json")
    require(
        charter(state, mission, sha(origin.read_bytes())) == frozen,
        "Mission, funds, roles, rights, or policy differs from frozen charter",
    )
    funding_receipt = wallet.read_json(folder / "funding-receipt.json")
    require(
        funding_receipt["head"] == first
        and funding_receipt["mission_sha256"] == sha(origin.read_bytes())
        and funding_receipt["charter_sha256"]
        == sha((folder / "charter.json").read_bytes()),
        "Wrong external funding receipt",
    )
    phases = wallet.read_json(folder / "phases.json")
    require(
        len(phases) == trusted["height"],
        "Phase inventory differs from native certificates",
    )
    labels = {}
    refs = {}
    fees = 0
    verified = []
    snapshots = {}
    packets = {}
    for height, marked in enumerate(phases, 1):
        seal = history.read_seal(height)
        (packet,) = seal["native_block"]["body"]["transactions"]
        assignment = wallet.read_json(folder / "actions" / f"{height:08d}.json")
        require(
            assignment["packet"] == packet
            and len(seal["native_block"]["certificate"]) >= state.quorum,
            "Wrong signed intent or validator quorum",
        )
        next_state = verify_certified(state, seal)
        native = row(state, next_state, assignment, packet)
        label = native["phase"]
        require(
            native == marked and label not in labels,
            "Forged or duplicate phase receipt",
        )
        fees += native["fee"]
        labels[label] = native
        refs[label] = {"height": height, "transaction": transaction_id(packet)}
        packets[label] = packet
        require(
            next_state._state["accounts"]["collector"]["balance"]
            - next_state.genesis["accounts"]["collector"]["balance"]
            == fees,
            "Certified fees differ from collector custody",
        )
        if height <= first["height"]:
            require(
                label.startswith("fund-") and native["action"] == "job_commission",
                "The pre-work prefix contains other activities",
            )
            name = label.removeprefix("fund-")
            agreement = frozen["agreements"][name]
            data = packet["body"]["payload"]["input"]
            require(
                data == capture._commission(agreement)
                and packet["body"]["actor"] == agreement["sponsor"],
                "Commission differs from signed role terms",
            )
            job = next_state._state["compute"]["jobs"][capture.job_id(agreement)]
            require(
                job["status"] == "open"
                and job["escrow"]
                == agreement["amount"]
                == funding_receipt["escrows"][name]["principal"],
                "Pre-work escrow was absent",
            )
        if height == first["height"]:
            require(
                state_head(next_state) == first
                and int(sdk.native_supply(next_state)["job_escrow"])
                == funding_receipt["total_initial_escrow"],
                "Supplied pre-work head is outside this history",
            )
        if label in {
            "register-origin",
            "purchase-origin",
            "supplier-payment",
            "licensed-operation",
            "fund-successor",
            "fc-s-settle",
            "fc-s-refund",
        }:
            snapshots[label] = next_state
        state = next_state
    for entry in mission["terms"]["entitlements"]:
        stage, label = entry["stage"], entry["label"]
        agreement = frozen["agreements"][label]
        original = capture.job_id(agreement)
        job = state._state["compute"]["jobs"][original]
        prefix = stage.lower() + "-"
        if job["status"] in {
            "open",
            "submitted",
            "approved",
            "rejected",
            "disputed",
            "accepted",
        }:
            require(job["escrow"] == entry["amount"], "Unfinished award lost custody")
            continue
        if prefix + "cancel" in refs:
            cancelled = labels[prefix + "cancel"]
            require(
                job["status"] == "refunded"
                and job["reason"] == "worker-cancelled"
                and job["escrow"] == 0
                and cancelled["signer"] == entry["worker"]
                and cancelled["account_deltas"][entry["sponsor"]] == entry["amount"],
                "Worker cancellation did not return the original full escrow",
            )
            cert = capture.refund_certificate(
                history,
                trusted,
                mission["source"],
                agreement,
                {
                    "commission": refs["fund-" + label],
                    "resolution": refs[prefix + "cancel"],
                },
            )
            verification = capture.verify(
                history,
                trusted,
                mission["source"],
                cert,
                policy=frozen["policies"][label],
                rights=frozen["rights"],
            )
            verified.append(
                {
                    "stage": stage,
                    "status": "worker-cancelled",
                    "principal": entry["amount"],
                    "certificate_sha256": sha(canonical(cert) + b"\n"),
                    "validation": verification,
                }
            )
            continue
        evidence = wallet.read_json(folder / "evaluations" / (stage + ".json"))
        claim = wallet.read_json(folder / "claims" / (stage + ".json"))
        path = folder / "evaluations" / (stage + ".json")
        fingerprint = sha(path.read_bytes())
        require(
            evidence["stage"] == stage
            and evidence["contract_sha256"] == mission["evaluation"]["contract_sha256"]
            and evidence["population_commitment"]
            == mission["evaluation"]["population_commitment"]
            and evidence["stage_population_sha256"]
            == mission["evaluation"]["populations"][stage]
            and evidence["funding_checkpoint_sha256"] == sha(funding.read_bytes())
            and evidence["reviewer_address"] == entry["reviewer"]
            and claim["technical_receipt_sha256"] == fingerprint
            and claim["verdict"]["review"] == pin("technical-receipt", fingerprint),
            "Wrong evidence, reviewer, prior funding or population identity",
        )
        if job["status"] == "settled":
            require(
                evidence["eligible"] is True
                and evidence["decision"] == "GO"
                and job["escrow"] == 0,
                "Unqualified or duplicate award",
            )
            steps = {
                p: refs[prefix + p] for p in ("submit", "review", "accept", "settle")
            }
            steps["commission"] = refs["fund-" + label]
            cert = capture.certificate(
                history,
                agreement,
                claim["evidence"],
                claim["salt"],
                claim["verdict"],
                steps,
            )
            expected = labels[prefix + "settle"]["account_deltas"].get(entry["worker"])
            require(
                expected == entry["amount"],
                "Settlement did not credit the exact worker",
            )
        else:
            require(
                job["status"] == "refunded"
                and evidence["eligible"] is False
                and job["escrow"] == 0,
                "Unexpected adverse payout",
            )
            cert = capture.refund_certificate(
                history,
                trusted,
                mission["source"],
                agreement,
                {
                    "commission": refs["fund-" + label],
                    "resolution": refs[prefix + "refund"],
                },
            )
            require(
                labels[prefix + "refund"]["height"] > entry["expires"]
                and labels[prefix + "refund"]["account_deltas"][entry["sponsor"]]
                == entry["amount"] - labels[prefix + "refund"]["fee"],
                "Premature or incomplete refund",
            )
        verdict = capture.verify(
            history,
            trusted,
            mission["source"],
            cert,
            policy=frozen["policies"][label],
            rights=frozen["rights"],
        )
        verified.append(
            {
                "stage": stage,
                "status": job["status"],
                "principal": entry["amount"],
                "certificate_sha256": sha(canonical(cert) + b"\n"),
                "technical_receipt_sha256": fingerprint,
                "validation": verdict,
            }
        )
    asset_summary = None
    economic = None
    commercial = mission["terms"]["commerce"]
    if "register-origin" in snapshots:
        asset = wallet.read_json(folder / "asset.json")
        chain = snapshots["register-origin"]
        require(
            refs["fc-i-settle"]["height"] < refs["register-origin"]["height"],
            "Asset predates the settled implementation",
        )
        owner = omega_assets.inspect(
            chain, commercial["asset_contract"], asset, account=commercial["owner"]
        )
        require(
            owner["qualification"] == "exact-settled-job"
            and owner["principal"]["can_operate"],
            "Invalid native operating title",
        )
        asset_summary = {
            "id": owner["id"],
            "issuer": commercial["owner"],
            "registered_height": chain.height,
        }
    if "purchase-origin" in snapshots:
        paid = omega_commerce.purchase_receipt(
            snapshots["purchase-origin"], packets["purchase-origin"]
        )["settlement"]
        require(
            paid["paid_test_units"] == commercial["licence_price"]
            and labels["purchase-origin"]["account_deltas"][commercial["owner"]]
            == commercial["licence_price"],
            "Owner did not receive the exact native sale",
        )
        require(
            refs["register-origin"]["height"]
            < refs["quote-origin"]["height"]
            < refs["purchase-origin"]["height"],
            "Sale predates the asset or exact offer",
        )
        economic = {
            "gross_native_sale": paid["paid_test_units"],
            "transaction": paid["transaction"],
        }
    if "licensed-operation" in snapshots:
        chain = snapshots["licensed-operation"]
        view = omega_assets.inspect(
            chain, commercial["asset_contract"], asset, account=commercial["customer"]
        )
        require(
            view["principal"]["licence_active"]
            and view["principal"]["can_operate"]
            and view["principal"]["operation_sequence"] == 1,
            "Buyer lacks the certified operating licence",
        )
        asset_summary["customer_operated_at_height"] = chain.height
    from qualification import civilization_native_capital as capital

    if "purchase-origin" in snapshots:
        economic["verified_customer"] = capital.verify_customer(
            folder, labels, mission, customer_key
        )
    if "supplier-payment" in snapshots:
        economic["verified_supplier"] = capital.verify_supplier(folder, labels, mission)
    if "fund-successor" in snapshots:
        economic["capital"] = capital.verify_capital(
            folder, labels, packets, snapshots, mission, successor_funding
        )
    stipends = {}
    for stage, amount in mission["terms"]["stipends"].items():
        label = stage.lower() + "-stipend"
        if label in labels:
            order = (
                mission["terms"]["successor"]
                if stage == "FC-S"
                else next(
                    item
                    for item in mission["terms"]["entitlements"]
                    if item["stage"] == stage
                )
            )
            native = labels[label]
            require(
                native["height"] > labels[stage.lower() + "-review"]["height"]
                and native["signer"] == order["sponsor"]
                and native["action"] == "transfer"
                and native["account_deltas"][order["reviewer"]] == amount
                and native["evidence_sha256"]
                == sha((folder / "evaluations" / (stage + ".json")).read_bytes()),
                "Stipend does not match the actually delivered review",
            )
            stipends[stage] = {
                "recipient": order["reviewer"],
                "amount": amount,
                "fee": native["fee"],
                "transaction": native["transaction"],
            }
    return {
        "schema": "civilization.native-public-replay.v1",
        "financial_activation": False,
        "stage_anchor": first,
        "head": trusted,
        "fees": fees,
        "total_native_supply": sdk.native_supply(state),
        "verified_awards_and_refunds": verified,
        "asset": asset_summary,
        "book": economic,
        "paid_review_stipends": stipends,
        "certified_transitions": len(phases),
        "three_of_four_native_seats": state.quorum == 3
        and len(state.genesis["validators"]) == 4,
        "external_receipts": 0,
        "actual_independent_organizations": 0,
    }


def main():
    p = ArgumentParser(description=__doc__)
    for option in ("campaign", "funding", "terminal", "output"):
        p.add_argument("--" + option, type=Path, required=True)
    p.add_argument("--max-blocks", type=int, default=256)
    p.add_argument("--successor-funding", type=Path)
    p.add_argument("--customer-key")
    a = p.parse_args()
    verdict = check(
        a.campaign,
        a.funding,
        a.terminal,
        max_blocks=a.max_blocks,
        successor_funding=a.successor_funding,
        customer_key=a.customer_key,
    )
    publish(a.output, verdict)
    print(sha(a.output.read_bytes()), verdict["certified_transitions"])


if __name__ == "__main__":
    main()
