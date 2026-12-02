"""Inspect verified Ω Assets and deliver unsigned native intents."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, _integer
from cryptogenesis.wallet import read_json, write_json

from . import omega_arrangements, omega_assets, omega_commerce, omega_graph, proof_bundle
from .handoff import Inbox


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "inspect", "prove", "verify", "discover", "commission", "receipt",
                                           "purchase-receipt", "verify-purchase", "fund-schedule", "verify-usage",
                                           "prepare-usage", "usage-receipt", "verify-usage-receipt", "portfolio",
                                           "portfolio-proof", "prepare-purchase", "prepare-management"))
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--inbox", type=Path)
    args = parser.parse_args(argv)
    pins = read_json(args.pins)
    incoming = read_json(args.input)
    if args.action == "verify":
        if "account" in incoming:
            if "principal" in incoming:
                parser.error("choose a certified account or a separately supplied principal")
            chain = proof_bundle.load_history(args.history, pins)
            principal = omega_assets._actor(chain, incoming["account"])
            result = omega_assets.verify(incoming["proof"], genesis=chain.genesis, pins=pins, principal=principal)
            claim = result["description"].get("qualification")
            if (claim and claim["job"] in chain.state["compute"]["jobs"]
                    and ["jobs", claim["job"]] not in incoming["proof"]["selection"]):
                raise LedgerError("asset proof omits the available certified qualification Job")
            result["account"] = incoming["account"]
        else:
            result = omega_assets.verify(incoming["proof"], genesis=read_json(args.history / "genesis.json"), pins=pins,
                                         principal=incoming.get("principal"))
        if "expected_contract" in incoming and result["contract"] != _integer(
                incoming["expected_contract"], 1, label="requested asset contract"):
            raise LedgerError("certified asset differs from the requested contract")
    elif args.action == "verify-purchase":
        ledger = proof_bundle.load_history(args.history, pins)
        result = omega_commerce.verify_purchase(incoming["proof"], ledger.state_commitment(),
                                               financial="financial_authority" in ledger.genesis)
    else:
        ledger = proof_bundle.load_history(args.history, pins)
        if args.action in ("prepare", "prepare-usage") and "root" in incoming and incoming["root"] != ledger.state_commitment():
            raise LedgerError("the certified action root changed before wallet review")
        if args.action == "prepare":
            result = omega_assets.prepare(ledger, incoming["actor"], incoming["action"], incoming["contract"], incoming["parameters"])
        elif args.action in ("commission", "receipt"):
            handler = omega_arrangements.commission if args.action == "commission" else omega_arrangements.receipt
            result = handler(ledger, incoming["agreement"], incoming["asset"])
        elif args.action == "fund-schedule":
            result = omega_arrangements.fund_schedule(ledger, incoming["schedule"], incoming["asset"])
        elif args.action == "verify-usage":
            result = omega_arrangements.native_usage(ledger, incoming["schedule"], incoming["asset"],
                                                      incoming["period"], incoming["operation_receipts"])
        elif args.action == "prepare-usage":
            result = omega_arrangements.prepare_usage(ledger, incoming["actor"], incoming["action"], incoming["job"],
                                                        capability=incoming.get("capability"), decision=incoming.get("decision"),
                                                        contracts=incoming.get("contracts"))
        elif args.action == "usage-receipt":
            result = omega_arrangements.usage_receipt(ledger, incoming["job"])
        elif args.action == "verify-usage-receipt":
            result = omega_arrangements.verify_usage_receipt(incoming["proof"], ledger.state_commitment(), incoming["job"])
        elif args.action == "portfolio":
            result = omega_graph.portfolio(ledger, incoming["catalogue"], incoming["account"],
                                           artifact_root=args.artifacts, after=incoming.get("after", 0),
                                           contracts=incoming.get("contracts"), service_after=incoming.get("service_after", ""),
                                           expected_root=incoming.get("expected_root"),
                                           expected_catalogue=incoming.get("expected_catalogue"))
        elif args.action == "prepare-management":
            result = omega_graph.prepare_management(ledger, incoming["account"], incoming["job"], incoming["action"],
                                                    incoming["contracts"], incoming["root"], decision=incoming.get("decision"))
        elif args.action in ("portfolio-proof", "prepare-purchase"):
            view = omega_graph.enrolled_asset(ledger, incoming["catalogue"], incoming["account"], incoming["contract"])
            if args.action == "portfolio-proof":
                result = omega_assets.prove(ledger, view["contract"], view["description"])
            else:
                quote = view["principal"].get("paid_quote")
                if quote is None or omega_graph.quote_commitment(quote) != incoming["quote"]:
                    parser.error("the exact reviewed quote is no longer available")
                result = omega_assets.prepare(ledger, incoming["account"], "buy-licence", view["contract"],
                                              {"quote": quote})
        elif args.action == "prove":
            result = omega_assets.prove(ledger, incoming["contract"], incoming["description"])
        elif args.action == "purchase-receipt":
            result = omega_commerce.purchase_receipt(ledger, incoming["packet"])
        elif args.action == "inspect":
            result = omega_assets.inspect(ledger, incoming["contract"], incoming["description"], account=incoming.get("account"))
        else:
            result = omega_graph.discover(ledger, incoming["catalogue"], incoming["goal"], incoming["account"],
                                          artifact_root=args.artifacts, contracts=incoming.get("contracts"))
    if args.inbox:
        if args.action not in ("prepare", "commission", "fund-schedule", "prepare-usage", "prepare-purchase", "prepare-management"):
            parser.error("inbox delivery requires an unsigned economic intent")
        with Inbox(args.inbox) as inbox:
            result = {"inbox": inbox.deliver(result)}
    if args.output:
        write_json(args.output, result)
    else:
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
