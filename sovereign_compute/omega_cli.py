"""Inspect verified Ω Assets and deliver unsigned native intents."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, _integer
from cryptogenesis.wallet import read_json, write_json

from . import ordinary_job_archive
from . import omega_arrangements, omega_assets, omega_commerce, omega_graph, proof_bundle
from .handoff import Inbox


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "inspect", "prove", "verify", "discover", "commission", "receipt",
                                           "purchase-receipt", "verify-purchase", "fund-schedule", "verify-usage",
                                           "prepare-usage", "usage-receipt", "verify-usage-receipt", "portfolio",
                                           "portfolio-proof", "prepare-purchase", "prepare-management",
                                           "market-offers", "market-purchase", "capital-prepare", "capital-inspect",
                                           "service-order", "service-delivery", "service-review", "discover-page", "verify-discovery-page",
                                           "mandate-grant", "mandate-negotiate", "mandate-act", "mandate-revoke",
                                           "mandate-status", "mandate-next", "mandate-stages", "mandate-proof", "mandate-resume",
                                           "mission-prepare", "mission-cancel-review", "mission-sign", "mission-enroll",
                                           "mission-observe", "mission-next", "mission-cancel"))
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--inbox", type=Path)
    parser.add_argument("--journal", type=Path)
    parser.add_argument("--vault", type=Path, help="owner-controlled local vault for mission-sign")
    parser.add_argument("--key-name", help="enrolled owner key label for mission-sign")
    parser.add_argument("--approval", help="exact owner-reviewed commitment for mission-sign")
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
            if (claim and ordinary_job_archive.lookup(chain._state["compute"], claim["job"]) is not None
                    and ["jobs", claim["job"]] not in incoming["proof"]["selection"]):
                raise LedgerError("asset proof omits the available certified qualification Job")
            result["account"] = incoming["account"]
        else:
            result = omega_assets.verify(incoming["proof"], genesis=read_json(args.history / "genesis.json"), pins=pins,
                                         principal=incoming.get("principal"))
        if "expected_contract" in incoming and result["contract"] != _integer(
                incoming["expected_contract"], 1, label="requested asset contract"):
            raise LedgerError("certified asset differs from the requested contract")
    elif args.action.startswith("mission-"):
        from . import agent, mission_tree
        history = proof_bundle.verified_history(args.history, pins)
        ledger = history.ledger
        if args.action == "mission-prepare":
            statement = mission_tree.prepare(ledger, **incoming)
            result = mission_tree.review(ledger, statement, incoming["root_node"])
        elif args.action == "mission-cancel-review":
            result = mission_tree.cancel_review(ledger, **incoming)
        elif args.action == "mission-sign":
            if (not args.vault or not args.key_name or args.inbox or not args.output
                    or not args.approval or args.approval != incoming.get("approval")):
                parser.error("mission-sign requires the reviewed approval, owner vault, key name and detached output path")
            from getpass import getpass
            from cryptogenesis.wallet_sdk import Vault
            result = {"signatures": Vault(args.vault, ledger.crypto).sign_mission_tree(
                args.key_name, getpass("Owner vault passphrase: "), ledger, incoming)}
        else:
            if not args.journal:
                parser.error("mission coordination requires a private journal")
            with agent.Journal(args.journal, ledger.chain_id) as journal:
                if args.action == "mission-next":
                    result = {"proposal": mission_tree.advance(journal, history, incoming["mission"],
                                                               incoming["leaf"], incoming["request"])}
                elif args.action == "mission-enroll":
                    result = mission_tree.enroll(journal, history, incoming["statement"], incoming["signatures"],
                                                 incoming["root_node"])
                elif args.action == "mission-observe":
                    result = mission_tree.observe(journal, history, incoming["mission"], incoming["node"])
                else:
                    result = mission_tree.cancel(journal, history, incoming["mission"], incoming["signatures"])
    elif args.action == "mandate-resume":
        from cryptogenesis.codec import digest
        from qualification.native_history import seal_reader
        from . import agent, mandate_resume
        if not args.journal or args.inbox:
            parser.error("mandate-resume requires a private journal and provides a read-only result")
        if digest("genesis", read_json(args.history / "genesis.json")) != pins["chain_id"]:
            raise LedgerError("source genesis differs from the independently trusted chain")
        with agent.Journal(args.journal, pins["chain_id"]) as journal:
            result = mandate_resume.resume(journal, seal_reader(args.history / "seals"), pins, incoming["grant"],
                                           incoming["proof"], max_blocks=incoming["max_blocks"],
                                           after=incoming.get("after", 0))
    elif args.action.startswith("mandate-"):
        from . import agent, economic_delegation as mandates, economic_workflow
        history = proof_bundle.verified_history(args.history, pins)
        ledger = history.ledger
        if args.action == "mandate-proof":
            result = proof_bundle.create(ledger, [["grants", incoming["grant"]]])
        elif args.action in ("mandate-status", "mandate-next", "mandate-stages"):
            if not args.journal:
                parser.error("a private journal directory is required for stage recovery")
            with agent.Journal(args.journal, ledger.chain_id) as journal:
                if args.action == "mandate-next":
                    result = {"proposal": economic_workflow.advance(journal, history, incoming["grant"], incoming["request"])}
                elif args.action == "mandate-stages":
                    result = economic_workflow.stages(journal, history, incoming["grant"], incoming.get("after",0))
                else:
                    result = economic_workflow.recover(journal, history, incoming["grant"])
        elif args.action == "mandate-negotiate":
            result = mandates.choose_offer(ledger, incoming["agent"], incoming["grant"], incoming["offers"])
        elif args.action == "mandate-grant":
            result = {"proposal": mandates.grant(ledger, **incoming)}
        elif args.action == "mandate-act":
            result = {"proposal": mandates.act(ledger, incoming["agent"], incoming["grant"], incoming["request"])}
        else:
            result = {"proposal": mandates.revoke(ledger, incoming["owner"], incoming["grant"])}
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
        elif args.action in ("service-order", "service-delivery", "service-review"):
            from . import service_batch
            handler = {"service-order": service_batch.open_order, "service-delivery": service_batch.delivery,
                       "service-review": service_batch.approval}[args.action]
            result = handler(ledger, **incoming)
        elif args.action in ("capital-prepare", "capital-inspect"):
            from . import omega_capital
            handler = omega_capital.prepare if args.action == "capital-prepare" else omega_capital.inspect
            result = handler(ledger, **incoming)
        elif args.action in ("market-offers", "market-purchase"):
            from . import omega_market
            handler = omega_market.offers if args.action == "market-offers" else omega_market.purchase
            result = handler(ledger, **incoming)
        elif args.action in ("discover-page", "verify-discovery-page"):
            from . import graph_catalogue
            query = {key: incoming[key] for key in ("goal", "account", "unit")}
            if args.action == "discover-page":
                result = graph_catalogue.page(ledger, graph_catalogue.directory_source(incoming["descriptions"]),
                                              **query, after=incoming.get("after"))
            else:
                next_cursor = graph_catalogue.verify_page(ledger, incoming["page"], **query,
                                                          expected_after=incoming.get("expected_after"))
                result = {"next": next_cursor, "verified": True}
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
        if args.action not in ("prepare", "commission", "fund-schedule", "prepare-usage", "prepare-purchase", "prepare-management", "market-purchase", "capital-prepare", "service-order",
                               "mandate-grant", "mandate-negotiate", "mandate-act", "mandate-revoke", "mandate-next", "mission-next"):
            parser.error("inbox delivery requires an unsigned economic intent")
        if args.action in ("service-order", "capital-prepare", "mission-next") or args.action.startswith("mandate-"):
            from . import native_sdk
            proposal = result if args.action == "capital-prepare" else result["proposal"]
            tx = ledger.transaction("compute", proposal["actor"], proposal["payload"])
            result = {"proposal": proposal, "simulation": native_sdk.simulate(ledger, tx), "authority": "unsigned-only"}
        with Inbox(args.inbox) as inbox:
            result = {"inbox": inbox.deliver(result)}
    if args.output:
        write_json(args.output, result)
    else:
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
