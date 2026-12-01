"""Inspect verified Ω Assets and deliver unsigned native intents."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json, write_json

from . import omega_arrangements, omega_assets, omega_graph, proof_bundle
from .handoff import Inbox


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "inspect", "prove", "verify", "discover", "commission", "receipt"))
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
        result = omega_assets.verify(incoming["proof"], genesis=read_json(args.history / "genesis.json"), pins=pins,
                                     principal=incoming.get("principal"))
    else:
        ledger = proof_bundle.load_history(args.history, pins)
        if args.action == "prepare":
            result = omega_assets.prepare(ledger, incoming["actor"], incoming["action"], incoming["contract"], incoming["parameters"])
        elif args.action in ("commission", "receipt"):
            handler = omega_arrangements.commission if args.action == "commission" else omega_arrangements.receipt
            result = handler(ledger, incoming["agreement"], incoming["asset"])
        elif args.action == "prove":
            result = omega_assets.prove(ledger, incoming["contract"], incoming["description"])
        elif args.action == "inspect":
            result = omega_assets.inspect(ledger, incoming["contract"], incoming["description"], account=incoming.get("account"))
        else:
            result = omega_graph.discover(ledger, incoming["catalogue"], incoming["goal"], incoming["account"],
                                          artifact_root=args.artifacts)
    if args.inbox:
        if args.action not in ("prepare", "commission"):
            parser.error("inbox delivery requires an unsigned economic intent")
        with Inbox(args.inbox) as inbox:
            result = {"inbox": inbox.deliver(result)}
    if args.output:
        write_json(args.output, result)
    else:
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
