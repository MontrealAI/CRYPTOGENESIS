"""Compile contracts and inspect certified native Compute records."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet import write_json
from qualification.native_history import NativeHistory, seal_reader

from .native_sdk import inspect_application, proposal, record_proof
from .runtime import compile_contract


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compile_command = commands.add_parser("compile", help="compile WAT and record source and module commitments")
    compile_command.add_argument("source", type=Path)
    compile_command.add_argument("output", type=Path)
    for operation in ("inspect", "proof", "propose", "query-evm", "omega-position", "omega-escrow-operation"):
        command = commands.add_parser(operation)
        command.add_argument("genesis", type=Path)
        command.add_argument("seals", type=Path)
        command.add_argument("--chain", required=True)
        command.add_argument("--tip", required=True)
        command.add_argument("--height", type=int, required=True)
        if operation == "propose":
            command.add_argument("--actor", required=True)
            command.add_argument("--action", required=True)
            command.add_argument("--input", type=Path, required=True)
        elif operation in ("omega-position", "omega-escrow-operation"):
            command.add_argument("--actor", required=True)
            command.add_argument("--asset", required=True, type=int)
            command.add_argument("--description", required=True, type=Path)
            command.add_argument("--escrow", required=True, help="enrolled Solidity escrow address")
            if operation == "omega-escrow-operation":
                command.add_argument("--amount", required=True, type=int, help="charge from existing native escrow in base units")
                command.add_argument("--capability", type=int, default=1)
                command.add_argument("--gas", type=int, default=130_000)
        elif operation == "query-evm":
            command.add_argument("--actor", required=True)
            command.add_argument("--address", required=True)
            command.add_argument("--code", required=True, help="authenticated runtime-code commitment")
            command.add_argument("--data", required=True, help="unprefixed lowercase hexadecimal ABI calldata")
            command.add_argument("--gas", type=int, default=100_000)
        else:
            command.add_argument("--section", choices=("contracts", "jobs", "grants", "receipts", "evm", "wide_economy"),
                                 required=True)
            command.add_argument("--key", required=True)
        command.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "compile":
        source = args.source.read_bytes()
        module = compile_contract(source.decode("utf-8"))
        result = {"schema": "sovereign.compute-build.v1", "source_sha256": sha256(source).hexdigest(),
                  "code": digest("sovereign-compute-module-v1", module), "module": module}
    else:
        from cryptogenesis.wallet import read_json

        history = NativeHistory(read_json(args.genesis), args.chain, seal_reader(args.seals), retain_blocks=False)
        current, _ = history.advance(args.height, args.tip)
        if args.command == "propose":
            result = proposal(current, args.actor, args.action, read_json(args.input))
        elif args.command in ("omega-position", "omega-escrow-operation"):
            from . import omega_evm
            position = (current, args.actor, args.asset, read_json(args.description), args.escrow)
            if args.command == "omega-position":
                result = omega_evm.position(*position)
            else:
                result = omega_evm.prepare_operation(*position, args.amount, args.capability, gas=args.gas)
        elif args.command == "query-evm":
            from . import prague_client
            view = prague_client.query(current, args.actor, args.address, args.code, args.data, gas=args.gas)
            result = {"chain_id": current.chain_id, "height": current.height, "tip": current.tip,
                      "state_root": current.state_commitment(), "address": args.address, "code": args.code, "result": view}
        elif args.command == "proof":
            result = record_proof(current, args.section, args.key)
        else:
            result = inspect_application(current, args.section, args.key)
    if args.output:
        write_json(args.output, result)
    else:
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
