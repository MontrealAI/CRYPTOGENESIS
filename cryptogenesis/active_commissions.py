"""Signed, bounded storage reservation for the native active commission map."""

from .codec import canonical
from .ledger import LedgerError, _integer, _object

FIELD = "active_commission_pages"
PROFILE = "sov-paged-active-commissions-v1"
KIND = "grow_commission_pages"
SIZE = 16
MAX_PAGES = 256
MAX_ROW_BYTES = 4096
# Reserve space for two digests, four 64-character reviewer IDs and the terminal height.
SETTLEMENT_HEADROOM = 1024
PROOF = "sov.active-commission-page-proof.v1"


def configure(genesis, state):
    cfg = _object(genesis[FIELD], {"profile", "pages"}, "active commission storage")
    if cfg["profile"] != PROFILE or "commission_archive" not in genesis:
        raise LedgerError("active pages require the authenticated commission archive")
    state["omega_reserve"]["active_pages"] = _integer(cfg["pages"], 1, MAX_PAGES, "opening commission pages")


def growth(chain, state, payload):
    _object(payload, {"parent", "pages"}, "governed page expansion")
    if FIELD not in chain._genesis or payload["parent"] != chain.tip:
        raise LedgerError("active storage expansion requires the enrolled, certified parent")
    return _integer(payload["pages"], state["omega_reserve"]["active_pages"] + 1, MAX_PAGES, "expanded page reservation")


def check_row(job, order):
    _object(order, label="retained commission record")
    allowance = MAX_ROW_BYTES if "reward_height" in order else MAX_ROW_BYTES - SETTLEMENT_HEADROOM
    if len(canonical([job, order])) > allowance:
        raise LedgerError("active commission exceeds its per-row storage reservation")


def proof(ledger, job):
    from .state_proof import record_proof
    if FIELD not in ledger.genesis:
        raise LedgerError("chain did not enroll paged active commissions")
    return record_proof(ledger, "commissions", job, PROOF)


def verify(proof, trusted_state_root, job):
    from .state_proof import verify_record_proof
    row = verify_record_proof(proof, trusted_state_root, "commissions", job, PROOF)
    check_row(job, row)
    return row


def main():
    import argparse
    import json
    from pathlib import Path
    from . import wallet
    from qualification.native_history import NativeHistory, seal_reader

    parser = argparse.ArgumentParser(description="Export or verify a retained native commission against a certified state root.")
    commands = parser.add_subparsers(dest="action", required=True)
    export = commands.add_parser("export")
    export.add_argument("history", type=Path)
    export.add_argument("--pins", required=True, type=Path)
    check = commands.add_parser("verify")
    check.add_argument("packet", type=Path)
    check.add_argument("--state-root", required=True)
    for command in (export, check):
        command.add_argument("--job", required=True)
    args = parser.parse_args()
    if args.action == "verify":
        row = verify(wallet.read_json(args.packet), args.state_root, args.job)
        result = {"job": args.job, "state_root": args.state_root, "row": row}
    else:
        pins = wallet.read_json(args.pins)
        genesis = wallet.read_json(args.history / "genesis.json")
        history = NativeHistory(genesis, pins["chain_id"], seal_reader(args.history / "seals"), retain_blocks=False)
        chain, _ = history.advance(pins["height"], pins["block_id"])
        if chain.state_commitment() != pins["state_root"]:
            raise LedgerError("commission page export requires the pinned checkpoint")
        result = proof(chain, args.job)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
