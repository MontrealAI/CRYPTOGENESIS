"""Replay a detached TEST-Y checkpoint. This tool never signs or contacts peers."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import Ledger
from newnet import continuity, node, profile, program

# https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8194268693
GENESIS = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8"
ARCHIVE = "c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d"
ARCHIVE_BYTES = 2_562_146
WITNESSES = {
    14: "8f6fba629c30f28466d3fa65a71a37cd2ddeaa0b59ae48415fbad010a903c1b8",
    15: "fc7e5ecedb24e8252e6f1070ba6ebd0ac124a1d9edbd43cdaf682513e34dc9c4",
}
PAYMENTS = {
    13: ("352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0", 250),
    14: ("58ddcb6fb51760d8479ff2a3f1d4da4a0ea10f622fa74e0c48306a6727c360ed", 700),
    15: ("d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a", 888),
}
SCHEMA = "sovereign.test-y.detached-receipts.v1"
HEX = re.compile("[0-9a-f]{64}")


class Rejected(ValueError):
    """Stable, non-sensitive reason code."""


def require(ok, code):
    if not ok:
        raise Rejected(code)


def anchors(height, witness):
    require(type(height) is int and 15 <= height <= continuity._MAX_HEIGHT, "height")
    if witness is None:
        require(height == 15, "external_checkpoint_required")
        return dict(WITNESSES)
    require(type(witness) is str and HEX.fullmatch(witness)
            and witness != "0" * 64, "checkpoint_digest")
    require(witness == WITNESSES[15] if height == 15 else witness not in WITNESSES.values(),
            "checkpoint_height")
    return {**WITNESSES, height: witness}


def check_names(directory, height):
    expected = {"genesis.json"} | {f"{kind}-{n}" for kind in ("block", "witness")
                                   for n in range(1, height + 1)}
    if isinstance(directory, zipfile.ZipFile):
        for member in directory.infolist():
            require(member.filename in expected and member.compress_type == zipfile.ZIP_STORED
                    and 0 < member.file_size <= MAX_BYTES,
                    "invalid_archive_entry")
            expected.remove(member.filename)
    else:
        with os.scandir(directory) as entries:
            for entry in entries:
                require(entry.name in expected, "unexpected_entry")
                expected.remove(entry.name)
    require(not expected, "missing_record")


def record(directory, name, expected=None):
    if isinstance(directory, zipfile.ZipFile):
        size = directory.getinfo(name).file_size
        with directory.open(name) as stream:
            raw = stream.read(MAX_BYTES + 1)
    else:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            meta = os.fstat(fd)
            size = meta.st_size
            require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1
                    and 0 < size <= MAX_BYTES, "invalid_record")
            raw = stream.read(MAX_BYTES + 1)
    require(len(raw) == size, "record_size")
    digest = sha256(raw).hexdigest()
    require(expected is None or digest == expected, "record_digest")
    value = loads(raw)
    require(type(value) is dict and canonical(value) == raw, "noncanonical_record")
    return value, digest


def replay(directory, height, pins, receipt, preflight=False):
    check_names(directory, height)
    genesis, pin = record(directory, "genesis.json", GENESIS)
    records = [pin]
    invariant = None
    require(profile.selected(genesis) and
            profile.build_pin() == genesis["constitutional_test"]["mandate"]["build"],
            "runtime_mismatch")
    ledger = Ledger(genesis)
    seen, rows = set(), []
    owner_amount = owner_fees = 0
    for n in range(1, height + 1):
        block, block_pin = record(directory, f"block-{n}")
        witness, digest = record(directory, f"witness-{n}", pins.get(n))
        # Validates the exact native proposal, dual-family certificates, state
        # transition, execution receipts, supply and the witness signatures.
        ledger = continuity.verify_next(ledger, block, witness)
        require(ledger.height == n, "height_mismatch")
        if preflight:
            import transition
            records.extend((block_pin, digest))
            if n == node.END:
                invariant = transition.protected(ledger)
            elif n > node.END:
                require(transition.protected(ledger) == invariant, "protected_state_change")
        item, = block["body"]["transactions"]
        txid = continuity.payment_id(item)
        require(txid not in seen, "duplicate_receipt")
        seen.add(txid)
        body = item["body"]
        row = {"height": n, "block": ledger.tip, "id": txid, "kind": body["kind"],
               "actor": body["actor"], "state_root": ledger.state_commitment(),
               "validators": sorted(block["certificate"]), "witnesses": sorted(witness["proof"]),
               "witness_sha256": digest}
        if body["kind"] == "compute":
            row["execution"] = ledger.state["compute"]["receipts"][txid]
        if body["kind"] == "transfer":
            row.update({key: body["payload"][key] for key in ("to", "amount", "fee")})
        if n > node.END:
            if n in PAYMENTS:
                require((txid, row["amount"]) == PAYMENTS[n], "commissioning_receipt")
            owner_amount += row["amount"]
            owner_fees += row["fee"]
            balance = ledger.state["accounts"]["visitor"]["balance"]
            require(owner_fees == (n - node.END) * continuity.FEE
                    and balance == continuity.BUDGET - owner_amount - owner_fees >= 0,
                    "owner_accounting")
            row["balance_atoms"] = balance
        if receipt is None or txid == receipt:
            rows.append(row)
    require(rows, "receipt_absent")
    check_names(directory, height)
    if preflight:
        return transition.measure(ledger, invariant, records)
    return {"schema": SCHEMA, "status": "VERIFIED_PREFIX", "freshness": "UNKNOWN",
            "network": ledger.genesis["name"], "genesis_sha256": GENESIS,
            "profile_sha256": profile.build_pin(), "head": node.checkpoint(ledger),
            "witness_sha256": pins[height], "verified_blocks": len(seen),
            "supply_atoms": str(program._supply(ledger)),
            "visitor": {"amount_atoms": owner_amount, "fee_atoms": owner_fees,
                        "balance_atoms": ledger.state["accounts"]["visitor"]["balance"]},
            "receipts": rows}


def verify(path, height=15, witness=None, receipt=None, *, preflight=False):
    require(not preflight or receipt is None, "incompatible_options")
    pins = anchors(height, witness)
    require(receipt is None or type(receipt) is str and HEX.fullmatch(receipt), "receipt_id")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        meta = os.fstat(fd)
        if stat.S_ISDIR(meta.st_mode):
            return replay(fd, height, pins, receipt, preflight)
        # The distributed ZIP is a flat H15 snapshot. Never extract members.
        require(height == 15 and stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1
                and meta.st_size == ARCHIVE_BYTES, "invalid_archive")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(ARCHIVE_BYTES + 1)
        require(sha256(raw).hexdigest() == ARCHIVE, "archive_digest")
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            return replay(archive, height, pins, receipt, preflight)
    finally:
        os.close(fd)


def reconcile(report, envelope):
    """Use only a just-replayed, complete prefix. Absence never permits a retry."""
    require(type(envelope) is str and HEX.fullmatch(envelope), "receipt_id")
    require(report["status"] == "VERIFIED_PREFIX" and
            report["verified_blocks"] == len(report["receipts"]), "incomplete_replay")
    rows = [r for r in report["receipts"] if r["id"] == envelope]
    require(len(rows) <= 1, "duplicate_receipt")
    transfer = rows and rows[0]["kind"] == "transfer"
    status = "FINALIZED_IN_PREFIX" if transfer else "NOT_A_TRANSFER" if rows else "UNRESOLVED"
    return {"schema": "sovereign.test-y.payment-recovery.v1", "status": status,
            "envelope_id": envelope, "receipt": rows[0] if transfer else None,
            "permissions": [], "retry": False,
            **{k: report[k] for k in ("head", "genesis_sha256", "profile_sha256",
                                       "witness_sha256", "freshness", "supply_atoms", "visitor")}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("history", type=Path, help="flat H15 ZIP or directory of detached records")
    parser.add_argument("--through", type=int, default=15, help="expected last block (default 15)")
    parser.add_argument("--witness-sha256", help="independent final witness digest, required after H15")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--receipt", help="return only this envelope ID after replaying every block")
    action.add_argument("--reconcile", help="recover a payment by original signed envelope ID")
    action.add_argument("--transition", action="store_true",
                        help="test the installed predecessor, exit 3 on a verified HOLD")
    args = parser.parse_args(argv)
    try:
        result = verify(args.history, args.through, args.witness_sha256, args.receipt,
                        preflight=args.transition)
        if args.reconcile is not None:
            result = reconcile(result, args.reconcile)
    except (ValueError, OSError, TypeError, KeyError, RuntimeError, IndexError, EOFError,
            zipfile.BadZipFile) as exc:
        # Do not echo raw node input, sensitive paths or partially verified rows.
        reason = str(exc) if isinstance(exc, Rejected) else "native_or_input_error"
        print(json.dumps({"schema": SCHEMA, "status": "REJECTED", "reason": reason}),
              file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    if args.transition:
        return 3
    if args.reconcile is not None and result["status"] != "FINALIZED_IN_PREFIX":
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
