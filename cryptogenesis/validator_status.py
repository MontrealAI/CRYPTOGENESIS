"""Verify native TEST validator participation and recover public state without signing."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import sqlite3

from .codec import canonical
from .ledger import LedgerError, _identifier, _object
from .wallet import read_json
from qualification.native_history import restore, seal_reader
from qualification.testnet_history_ops import checkpoint_pin, native


EVIDENCE_ERRORS = (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error)


def verify(evidence, checkpoint, role, *, destination=None):
    """Read public evidence against a checkpoint retained through a separate channel."""
    role = _identifier(role, "validator role")
    evidence = Path(evidence).resolve(strict=True)
    seals = evidence / "seals"
    if not seals.is_dir() or seals.is_symlink():
        raise LedgerError("choose a public history folder with its own seals directory")
    checkpoint_document = _object(read_json(checkpoint), label="retained checkpoint")
    pin = checkpoint_pin(checkpoint_document)
    genesis = _object(read_json(evidence / "genesis.json"), label="TEST genesis")
    asset = _object(genesis.get("native_asset", {}), label="native asset")
    if (asset.get("symbol", "TEST") != "TEST"
            or "financial_authority" in genesis):
        raise LedgerError("validator status supports valueless native TEST evidence only")
    source = seal_reader(seals)
    signed_blocks = 0
    last_signed = None

    def read(height):
        nonlocal signed_blocks, last_signed
        seal = source(height)
        if role in seal["native_block"]["certificate"]:
            signed_blocks += 1
            last_signed = height
        return seal

    with closing(native(genesis, pin, read)) as history:
        history.advance(pin["height"], pin["tip"])
        ledger = history.ledger
        state = ledger.state
        state_root = ledger.state_commitment()
        if "state_root" in checkpoint_document and state_root != checkpoint_document["state_root"]:
            raise LedgerError("replayed state differs from the retained state commitment")
        if role in state["validators"]:
            roster_status = "assigned"
        elif role in state.get("retired_validators", ()):
            roster_status = "retired"
        else:
            roster_status = "absent"

    if destination is not None:
        destination = Path(destination)
        if (destination.parent.resolve() / destination.name).is_relative_to(evidence):
            raise LedgerError("choose a recovery folder outside the public evidence")
        with closing(native(genesis, pin, source)) as recovery:
            restore(recovery, pin["height"], pin["tip"], destination)

    return {
        "schema": "sovereign.validator-checkpoint-status.v1",
        "network": "TEST",
        "role": role,
        "checkpoint": {**pin, "state_root": state_root},
        "roster_status": roster_status,
        "roster_size": ledger.validator_count,
        "quorum": ledger.quorum,
        "blocks_cosigned": signed_blocks,
        "last_cosigned_height": last_signed,
        "live_connection_verified": False,
        "public_state_restored": destination is not None,
        "real_value_rewards_active": False,
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("en", "fr"), help="graphical interface language")
    parser.add_argument("--evidence", type=Path, help="public folder containing genesis.json and seals/")
    parser.add_argument("--checkpoint", type=Path, help="checkpoint JSON obtained through a separate trusted channel")
    parser.add_argument("--role", help="enrolled validator role to inspect")
    parser.add_argument("--restore", type=Path, help="new directory for a keyless public-state restore")
    args = parser.parse_args(argv)
    if any(value is not None for value in (args.evidence, args.checkpoint, args.role, args.restore)):
        if not all((args.evidence, args.checkpoint, args.role)):
            parser.error("--evidence, --checkpoint and --role are required together")
        try:
            report = verify(args.evidence, args.checkpoint, args.role, destination=args.restore)
        except EVIDENCE_ERRORS as error:
            parser.exit(2, f"{error}\n")
        print(canonical(report).decode())
        return
    try:
        from .validator_status_gui import launch

        launch(args.lang)
    except (ImportError, RuntimeError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
