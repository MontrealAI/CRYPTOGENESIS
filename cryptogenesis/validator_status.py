"""Verify native validator evidence and recover public state without signing."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import sqlite3

from .codec import MAX_BYTES, canonical, loads
from .ledger import COMMITTEE_TEST_PROFILE, COMPONENT_TEST_PROFILE, LedgerError, _identifier, _object
from .research_storage import read_bounded
from .wallet import read_json
from .validator_registry_governance import FIELD as REGISTRY
from qualification import proof_components
from qualification.native_history import restore, seal_reader
from qualification.testnet_history_ops import checkpoint_pin, native


EVIDENCE_ERRORS = (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error)


def component_reader(seals, chain_id):
    """Give the existing native replay reader the exact reconstructed seal."""
    def read(height):
        folder = seals / f"{height:08d}"
        if folder.is_symlink() or (folder / "parts").is_symlink():
            raise LedgerError("component history requires local regular storage")
        raw = read_bounded(folder / "manifest.json", MAX_BYTES + 1)
        if not raw.endswith(b"\n"):
            raise LedgerError("component manifest lacks its record delimiter")
        manifest = _object(loads(raw[:-1]), label="component manifest")
        scope = _object(manifest.get("anchor"), label="component manifest scope")
        if scope.get("chain_id") != chain_id or scope.get("height") != height:
            raise LedgerError("component history differs from its independently retained position")
        record = _object(proof_components.load(folder, "seal", scope), {"source", "seal"}, "component seal")
        seal = _object(record["seal"], label="native finality seal")
        if seal.get("anchor") != scope:
            raise LedgerError("component manifest and native proof have different scopes")
        return seal

    return read


def checkpoint_role(state, role):
    """A verified roster can establish assignment, never signer health or live authority."""
    row = state.get(REGISTRY, {}).get(role)
    if role in state.get("retired_validators", ()) or (row is not None and row["exited"]):
        return "retired", False, "permanent_exit", "keep_signer_stopped"
    if role in state["validators"]:
        return "assigned", True, "certified_committee", "check_sync_and_exclusive_custody"
    if row is not None:
        return "standby", True, "outside_current_committee", "stay_synced_wait_for_rotation"
    return "absent", False, "no_certified_enrollment", "verify_role_and_enrollment"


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
    if (genesis.get("validator_capacity") in (COMPONENT_TEST_PROFILE, COMMITTEE_TEST_PROFILE)
            and (seals / "00000001").is_dir()):
        source = component_reader(seals, pin["chain_id"])
    else:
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
        roster_status, eligible, reason, next_action = checkpoint_role(state, role)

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
        "eligible_at_checkpoint": eligible,
        "duty_at_checkpoint": "assigned" if roster_status == "assigned" else "none",
        "reason": reason, "next_action": next_action,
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
    parser.add_argument("--dynamic-sov", action="store_true", help="open the separate witnessed dynamic SOV observer")
    parser.add_argument("--evidence", type=Path, help="public folder containing genesis.json and seals/")
    parser.add_argument("--checkpoint", type=Path, help="checkpoint JSON obtained through a separate trusted channel")
    parser.add_argument("--role", help="enrolled validator role to inspect")
    parser.add_argument("--restore", type=Path, help="new directory for a keyless public-state restore")
    parser.add_argument("--chain-id", help="independently retained chain ID for the dynamic SOV observer")
    parser.add_argument("--witness-pin", help="independently retained dynamic SOV witness policy commitment")
    parser.add_argument("--previous", type=Path, help="previously verified checkpoint anchor for dynamic SOV")
    parser.add_argument("--action", choices=("join", "retire", "replace", "recover"),
                        help="dynamic SOV evidence to inspect")
    args = parser.parse_args(argv)
    dynamic_inputs = (args.chain_id, args.witness_pin, args.previous, args.action)
    if args.dynamic_sov:
        if args.checkpoint is not None:
            parser.error("dynamic SOV uses a signed current checkpoint and an independent witness pin")
        if any(value is not None for value in (*dynamic_inputs, args.evidence, args.role, args.restore)):
            if not all((args.evidence, args.chain_id, args.witness_pin, args.role)):
                parser.error("dynamic SOV requires --evidence, --chain-id, --witness-pin and --role together")
            from .validator_sov_status import verify as verify_dynamic_sov

            try:
                previous = read_json(args.previous) if args.previous is not None else None
                if args.previous is not None and previous is None:
                    raise LedgerError("a previously verified checkpoint object is required")
                report = verify_dynamic_sov(args.evidence, args.chain_id, args.witness_pin, args.role,
                    action=args.action or ("recover" if args.restore else "join"),
                    previous=previous, destination=args.restore)
            except EVIDENCE_ERRORS as error:
                parser.exit(2, f"{error}\n")
            print(canonical(report).decode())
            return
        try:
            from .validator_sov_status_gui import launch

            launch(args.lang)
        except (ImportError, RuntimeError) as error:
            parser.exit(2, f"{error}\n")
        return
    if any(value is not None for value in dynamic_inputs):
        parser.error("--chain-id, --witness-pin, --previous and --action require --dynamic-sov")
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
