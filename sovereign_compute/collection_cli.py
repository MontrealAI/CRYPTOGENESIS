"""Prepare and inspect certified open collections / Préparer et vérifier des collections certifiées."""

from argparse import ArgumentParser, ArgumentTypeError
from hashlib import sha384, sha3_384
from pathlib import Path
import re

from cryptogenesis.codec import MAX_INT, canonical
from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import read_json, write_json

from . import assets, native_sdk, open_collections, proof_bundle
from .handoff import Inbox


def base_units(text):
    if not re.fullmatch(r"0|[1-9][0-9]{0,18}", text) or int(text) > MAX_INT:
        raise ArgumentTypeError("enter a canonical nonnegative integer / saisir un entier positif ou nul")
    return int(text)


def document_pin(path):
    if not path.is_file():
        raise ValueError("choose a regular document / choisir un fichier ordinaire")
    hashes = (sha384(), sha3_384())
    with path.open("rb") as source:
        while chunk := source.read(65536):
            for algorithm in hashes:
                algorithm.update(chunk)
    return ":".join(algorithm.hexdigest() for algorithm in hashes)


def parser():
    result = ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="action", required=True)
    pin = commands.add_parser("pin-document", help="hash exact file bytes / calculer l’empreinte d’un document")
    pin.add_argument("document", type=Path)
    for action in ("deploy", *open_collections.OPERATIONS, "inspect", "verify"):
        command = commands.add_parser(action)
        if action == "verify":
            command.add_argument("--proof", type=Path, required=True, help="exported position / preuve exportée")
        else:
            command.add_argument("--history", type=Path, required=True, help="certified history / historique certifié")
        command.add_argument("--pins", type=Path, required=True, help="trusted checkpoint / point de contrôle fiable")
        command.add_argument("--catalogue", type=Path, required=True)
        command.add_argument("--contract", type=base_units, required=True)
        destination = command.add_mutually_exclusive_group()
        destination.add_argument("--output", type=Path, help="new JSON file / nouveau fichier JSON")
        if action not in ("inspect", "verify"):
            destination.add_argument("--inbox", type=Path, help="private wallet inbox / boîte privée du portefeuille")
            command.add_argument("--actor", required=True, help="acting account / compte qui agit")
        if action != "deploy":
            command.add_argument("--asset", type=base_units, required=True, help="item ID / identifiant de l’actif")
        if action == "define":
            command.add_argument("--kind", choices=tuple(assets.KINDS.values()), required=True)
        if action in ("inspect", "verify", "revoke", "transfer-from"):
            command.add_argument("--holder", required=True)
        if action in ("mint", "transfer", "transfer-from"):
            command.add_argument("--to", required=True)
        if action in ("increase", "decrease", "clear", "inspect", "verify"):
            command.add_argument("--delegate", required=action not in ("inspect", "verify"))
        if action not in ("deploy", "clear", "inspect", "verify"):
            command.add_argument("--amount", type=base_units, required=True, help="exact quantity / quantité exacte")
    return result


def execute(ledger, args, catalogue):
    expected = open_collections.catalogue_commitment(catalogue)
    if args.action == "deploy":
        proposal = open_collections.deploy(ledger, args.actor, args.contract, catalogue)
    else:
        record = ledger.state.get("compute", {}).get("contracts", {}).get(str(args.contract))
        if record is None or open_collections.catalogue_pin(record) != expected:
            raise LedgerError("collection differs from the pinned catalogue / catalogue incompatible")
        if str(args.asset) not in catalogue["items"]:
            raise LedgerError("item is absent from the catalogue / actif absent du catalogue")
        if args.action == "inspect":
            return open_collections.inspect(ledger, args.contract, args.asset, args.holder,
                                            delegate=args.delegate, document=catalogue)
        if args.action == "define":
            other = next(form for form, name in assets.KINDS.items() if name == args.kind)
        elif args.action in ("mint", "transfer", "transfer-from"):
            other = args.to
        elif args.action in ("increase", "decrease", "clear"):
            other = args.delegate
        elif args.action == "revoke":
            other = args.holder
        elif args.action == "burn":
            other = args.actor
        else:
            raise ValueError("unsupported collection action")
        proposal = open_collections.prepare(
            ledger, args.actor, args.contract, args.asset, args.action, other,
            0 if args.action == "clear" else args.amount,
            holder=args.holder if args.action == "transfer-from" else None,
        )
    intent = ledger.transaction("compute", args.actor, proposal["payload"], valid_for=1)
    simulation = native_sdk.simulate(ledger, intent)
    if simulation["execution"]["status"] != "committed":
        raise LedgerError("simulation declined / simulation refusée")
    return {"proposal": proposal, "simulation": simulation, "authority": "unsigned-only"}


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    try:
        if args.action == "pin-document":
            print(document_pin(args.document))
            return
        pins, catalogue = read_json(args.pins), read_json(args.catalogue)
        if args.action == "verify":
            packet = read_json(args.proof)
            if any(packet[key] != pins[key] for key in ("chain_id", "height", "tip", "root")):
                raise LedgerError("proof head differs from trusted pins / preuve liée à un autre bloc")
            result = open_collections.verify_position(
                pins["root"], args.contract, args.asset, args.holder, packet["proof"], packet["account_proofs"],
                delegate=args.delegate, document=catalogue,
            )
            result.update({key: pins[key] for key in ("chain_id", "height", "tip", "root")})
        else:
            chain = proof_bundle.load_history(args.history, pins)
            result = execute(chain, args, catalogue)
        if getattr(args, "inbox", None):
            with Inbox(args.inbox) as inbox:
                result = {"inbox_receipt": inbox.deliver(result), "authority": "unsigned-only"}
        if args.output:
            write_json(args.output, result)
        else:
            print(canonical(result).decode("ascii"))
    except (OSError, ValueError, KeyError) as error:
        cli.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
