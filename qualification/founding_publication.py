"""Prepare and verify the signed inventory for the SOV founding release."""

from argparse import ArgumentParser
from hashlib import file_digest
import os
from pathlib import Path
import re
import stat
from time import time

from cryptogenesis import financial_gate
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import LedgerError
from cryptogenesis.monetary_activity import financial_admission_inputs
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_storage import regular_fd

from . import production_release
from .founding_monetary_rehearsal import VerifyOnlyCrypto
from .unified_rules import StandardNativeLedger


MANIFEST = "sovereign.founding-release-manifest.v1"
READBACK = "sovereign.founding-publication-readback.v1"
TAG = "v1.0.0"
ASSET_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


def _asset(path):
    with os.fdopen(regular_fd(path), "rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode) or not before.st_size:
            raise LedgerError("each release asset must be a nonempty regular file")
        digest = file_digest(source, "sha256").hexdigest()
        after = os.fstat(source.fileno())
        if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (
            before.st_size, before.st_mtime_ns, before.st_ctime_ns
        ):
            raise LedgerError("release asset changed during verification")
    return {"size": before.st_size, "sha256": digest}


def manifest(ledger, source, assets):
    """Bind one curated asset inventory to the exact source and financially distinct genesis."""
    if (ledger.genesis.get("native_asset", {}).get("symbol") != "SOV"
            or "financial_authority" not in ledger.genesis):
        raise LedgerError("the founding release inventory requires a financially distinct SOV genesis")
    if type(source) is not str or not re.fullmatch(r"[0-9a-f]{40}", source):
        raise LedgerError("the founding release requires an exact source commit")
    if assets.is_symlink():
        raise LedgerError("the release asset directory must be a real local directory")
    entries = sorted(assets.iterdir())
    names = {entry.name.lower() for entry in entries}
    if not entries or len(names) != len(entries) or not all(ASSET_NAME.fullmatch(entry.name) for entry in entries):
        raise LedgerError("the release inventory contains missing or ambiguous asset names")
    if "release-manifest.json" in names:
        raise LedgerError("retain the release manifest outside the asset directory")
    records = {entry.name: _asset(entry) for entry in entries}
    if sorted(assets.iterdir()) != entries:
        raise LedgerError("the release inventory changed during verification")
    result = {"schema": MANIFEST, "tag": TAG, "chain_id": ledger.chain_id, "source": source, "assets": records}
    if len(canonical(result)) + 1 > MAX_BYTES:
        raise LedgerError("the release manifest exceeds its supported size")
    return result


def verify(ledger, source, assets, admission, *, now, publication_policy_pin=None):
    """Bind the published software to the separate authenticated SOV founding decision."""
    approval = read_json(admission / "activation-approval.json")
    policy, scope = financial_admission_inputs(ledger, admission, (), now)
    authorization = financial_gate.verify(ledger, policy, approval, at_unix=now, **scope)
    if authorization.founding_decisions is None or authorization.release_sha != source:
        raise LedgerError("the founding decisions must cover the exact publication source")
    path = scope["founding_package"] / financial_gate.FOUNDING_FILES["release_manifest"]
    approved = read_bounded(path, MAX_BYTES)
    commitment = financial_gate.document_commitment(approved)
    if commitment != approval["statement"]["founding_package"]["release_manifest"]:
        raise LedgerError("the release manifest changed after approval verification")
    inventory = loads(approved)
    if type(inventory) is dict and inventory.get("schema") == production_release.MANIFEST:
        if publication_policy_pin is None:
            raise LedgerError("the production delivery needs an independently retained publication policy pin")
        published_manifest = assets / "release-manifest.json"
        if read_bounded(published_manifest, MAX_BYTES) != approved:
            raise LedgerError("published manifest differs from the signed founding release")
        production_release.verify(assets, source, inventory["tree"], publication_policy_pin)
        if read_bounded(published_manifest, MAX_BYTES) != approved:
            raise LedgerError("published manifest changed during verification")
        tag, count = production_release.TAG, len(inventory["files"])
    else:
        candidate = manifest(ledger, source, assets)
        if inventory != candidate:
            raise LedgerError("the candidate asset inventory differs from the signed founding release")
        tag, count = TAG, len(candidate["assets"])
    return {"schema": READBACK, "tag": tag, "source": source, "chain_id": ledger.chain_id,
            "approval": authorization.approval_id, "manifest": commitment, "assets": count}


def main(argv=None):
    shared = ArgumentParser(add_help=False)
    shared.add_argument("--genesis", type=Path, required=True)
    shared.add_argument("--chain-id", required=True, help="independently retained SOV chain commitment")
    shared.add_argument("--source", required=True, help="exact canonical candidate source")
    shared.add_argument("--assets", type=Path, required=True, help="curated directory of release downloads")
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", parents=[shared], help="write the unsigned manifest to standard output")
    audited = commands.add_parser("verify", parents=[shared], help="write a keyless publication readback")
    audited.add_argument("--admission", type=Path, required=True)
    audited.add_argument("--publication-policy-pin", help="independently retained production publication policy pin")
    args = parser.parse_args(argv)
    try:
        ledger = StandardNativeLedger(read_json(args.genesis), VerifyOnlyCrypto())
        if ledger.chain_id != args.chain_id:
            raise LedgerError("genesis differs from the independent chain identity")
        if args.command == "prepare":
            result = manifest(ledger, args.source, args.assets)
        else:
            result = verify(ledger, args.source, args.assets, args.admission, now=int(time()),
                            publication_policy_pin=args.publication_policy_pin)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")
    print(canonical(result).decode("utf-8"))


if __name__ == "__main__":
    main()
