"""Reproduce a pinned R01 checkpoint from original public native, scientific and economic records."""
from __future__ import annotations

import argparse
import json
from contextlib import contextmanager
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import stat
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from . import civilization_campaign as journal
from .civilization_economy.accounting import check_attestation, economic_record
from .civilization_economy.customer import verify as verify_buyer
from .civilization_economy.native import balance_sheet
from .civilization_evaluation.common import data, file_hash, require
from .civilization_evaluation.replay import verify_packet


def pinned(path, expected):
    require(isinstance(expected, str) and file_hash(path) == expected,
            f"Different externally held commitment for {path.name}")
    return data(path)


@contextmanager
def open_public_inputs(path, expected_pin, byte_budget):
    if path.is_dir():
        yield path
        return
    require(byte_budget > 0, "ZIP budget must be positive")
    with ZipFile(path) as archive, TemporaryDirectory(prefix="civilization-receiver-") as temp:
        entries = archive.infolist()
        require(len(entries) <= 100_000 and sum(item.file_size for item in entries) <= byte_budget,
                "Public archive exceeds configured read budget")
        names = set()
        for item in entries:
            name = PurePosixPath(item.filename)
            require(name.parts and not name.is_absolute() and ".." not in name.parts and
                    str(name) == item.filename and "\\" not in item.filename and
                    not stat.S_ISLNK(item.external_attr >> 16) and not item.is_dir() and name not in names,
                    "Ambiguous public archive member")
            names.add(name)
        require(archive.getinfo("pins.json").file_size <= 32768 and
                hashlib.sha256(archive.read("pins.json")).hexdigest() == expected_pin,
                "Archive has a different externally supplied checkpoint")
        root = Path(temp)
        for item in entries:
            target = root / item.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output, length=1 << 20)
        yield root


def reproduce(root, commitment, *, rerun_solvers=False, max_blocks=256):
    from .civilization_assurance_reader import verify as verify_roles
    from .civilization_native_verify import check as verify_native

    pins = pinned(root / "pins.json", commitment)
    require(pins["schema"] == "civilization.joined-public-pins.v1", "Unexpected checkpoint manifest")
    native, economy, science = root / "native", root / "economy", root / "science"
    admission = root / "anchors"
    funding, end = admission / "funded.json", root / "end.json"
    start = pinned(funding, pins["funding"])
    head = pinned(end, pins["end"])
    records = journal.verify(root / "journal", pins["journal"])
    rows, _ = journal.history(root / "journal")
    events = {r["stage"]: r["evidence"] for r in rows}
    require({"purchase", "reinvest"} <= events.keys(), "Journal precedes paid productive reinvestment")
    require(events["fund"]["funded_head"]["sha256"] == pins["funding"] and
            events["rights"]["asset"]["sha256"] == file_hash(native / "asset.json") and
            events["purchase"]["payment"]["sha256"] == file_hash(native / "commerce/purchase.json") and
            events["reinvest"]["funded_head"]["sha256"] == pins["successor"] and
            events["reinvest"]["sale_lineage"]["sha256"] == pins["sale_assignment"],
            "Journal, funding, asset or sale belongs to a different history")
    sale_head, assignment = root / "successor-funded.json", native / "successor/funding-receipt.json"
    native_result = verify_native(native, funding, end, max_blocks=max_blocks,
                                  successor_funding=sale_head, customer_key=pins["buyer_spki"])
    roles = verify_roles(native, admission, pins["admission"], root / "roles", max_blocks=max_blocks,
                         terminal=end, terminal_sha=pins["end"], successor_head=sale_head,
                         successor_head_sha=pins["successor"], successor_receipt=assignment,
                         successor_receipt_sha=pins["sale_assignment"], amendment_sha=pins["eligibility_amendment"])
    require(native_result["stage_anchor"] == start and native_result["head"] == roles["selected_head"] == head,
            "Witnesses reconstructed different native histories")
    held_assignment = data(assignment)
    scope = roles["certified_successor_sale_assignment"]
    require(scope["assignment"] == held_assignment["ref"]["transaction"] and
            scope["sale"] == held_assignment["sale"]["transaction"] and
            scope["native_job"] == held_assignment["native_job"] and
            scope["principal_units"] == held_assignment["funded_principal"],
            "Economic authority differs from the held assignment")

    stages = {"FC-X", "FC-D", "FC-I", "FC-C"}
    native_successor = (native / "evaluations/FC-S.json").is_file()
    require(native_successor == (science / "stages/FC-S/FC-S.json").is_file(),
            "Successor evaluation and its native admission must travel together")
    if native_successor:
        stages.add("FC-S")
    require(records["stage"] not in {"close", "resolve"} or native_successor,
            "A closed campaign requires the successor evaluation")
    for stage in stages:
        expected = file_hash(native / "evaluations" / f"{stage}.json")
        require(file_hash(science / "stages" / stage / f"{stage}.json") == expected,
                "Scientific receipt differs from the evidence admitted by the chain")
    measured = verify_packet(science, rerun_solvers=rerun_solvers, stages=stages)
    agreement = data(native / "commerce/customer-authorization.json")
    enrollment = data(native / "commerce/customer-enrollment.json")
    statement = verify_buyer(agreement, enrollment, pins["buyer_spki"], pins["customer_terms"])
    require(statement["technical_receipt_sha256"] == file_hash(native / "evaluations/FC-C.json"),
            "Paid buyer decision refers to a different delivery")
    accounts = balance_sheet(native, end, pins["end"], customer=(agreement, enrollment, pins["buyer_spki"]))
    require(accounts["head"] == head and accounts["actual_external_revenue_usd"] == 0 and
            native_result["book"]["gross_native_sale"] == accounts["commerce_gross_earned_and_collected_test"],
            "Gross sale differs between certified settlement and the economic reader")
    dollars = pinned(economy / "account.json", pins["economic_report"])
    signature = data(economy / "signature.json")
    check_attestation(dollars, signature, pins["economic_spki"])
    model = economic_record(economy / "resources", economy / "cost-inputs.json",
                            economy / "account-native.json", economy / "ordinary-procurement.json",
                            (native / "commerce/customer-authorization.json",
                             native / "commerce/customer-enrollment.json", pins["buyer_spki"]))
    require(dollars == model, "Economic signature and full-cost reconstruction differ")
    cost_head = pinned(economy / "account-head.json", dollars["native"]["checkpoint_sha256"])
    require(cost_head["chain_id"] == head["chain_id"] and start["height"] <= cost_head["height"] <= head["height"],
            "Priced observation uses a different native chain or future observation")
    prior = (accounts if cost_head == head else
             balance_sheet(native, economy / "account-head.json", dollars["native"]["checkpoint_sha256"],
                           customer=(agreement, enrollment, pins["buyer_spki"])))
    priced = dict(dollars["native"])
    # H28 predates the separately enrolled second settlement reviewer. Its original
    # report recorded all existing accounts before this fee column was introduced.
    if cost_head["height"] < scope["height"]:
        priced.setdefault("successor_second_native_review_fees_actually_incurred_test", 0)
    require(prior == priced, "Cost calculation uses a different subset of native accounts")

    return {
        "schema": "civilization.joined-public-readback.v1",
        "journal": records,
        "held_manifest_sha256": commitment,
        "certified_height": head["height"],
        "native_supply": accounts["conserved_native_supply"],
        "simulated_paid_orders": accounts["commercial_orders_test"],
        "gross_test_units": accounts["commerce_gross_earned_and_collected_test"],
        "successor_principal_test": accounts["actual_sale_funded_successor_principal_test"],
        "unrestricted_sale_cash_test": accounts["unrestricted_sale_cash_after_liabilities_test"],
        "scientific_stages": measured["stages"],
        "role_identity_signatures": roles["domain_bound_role_signatures"],
        "cost_account_height": cost_head["height"],
        "cost_dispositions": dollars["cg08_dispositions"],
        "external_customers": accounts["external_customers"],
        "external_commercial_receipts_usd": 0,
        "administrator_count": roles["administrators"],
        "solver_processes_rerun": rerun_solvers,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, help="Independent SHA-256 of pins.json")
    parser.add_argument("--rerun-solvers", action="store_true")
    parser.add_argument("--max-blocks", type=int, default=256)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-archive-bytes", type=int, default=1024 ** 3)
    args = parser.parse_args()
    with open_public_inputs(args.evidence, args.sha256, args.max_archive_bytes) as source:
        result = reproduce(source, args.sha256, rerun_solvers=args.rerun_solvers,
                           max_blocks=args.max_blocks)
    text = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
