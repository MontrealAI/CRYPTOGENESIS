"""Prepare and verify the signed inventory for the SOV founding release."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import financial_gate, history
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import LedgerError
from cryptogenesis.monetary_activity import financial_admission_inputs
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_storage import regular_fd

from . import production_release, repository_distribution, repository_financial_admission
from .founding_monetary_rehearsal import VerifyOnlyCrypto
from .repository_release_identity import LEGACY_IDENTITY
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


def verify(ledger, source, assets, admission, *, now, publication_policy_pin=None, repository_release_id=None,
           repository_release=None):
    """Bind the published software to the separate authenticated SOV founding decision."""
    identity = LEGACY_IDENTITY
    selected = {}
    if repository_release is not None:
        identity = repository_financial_admission.verify_release_scope(repository_release)
        if repository_release_id is not None and repository_release["id"] != repository_release_id:
            raise LedgerError("repository release ID differs from the independently retained immutable release")
        repository_release_id = repository_release["id"]
        selected = {"identity": identity}
    approval = read_json(admission / "activation-approval.json")
    policy, scope = financial_admission_inputs(ledger, admission, (), now)
    authorization = financial_gate.verify(ledger, policy, approval, at_unix=now, **scope,
                                          repository_release=repository_release,
                                          repository_policy_pin=publication_policy_pin)
    if authorization.founding_decisions is None or authorization.release_sha != source:
        raise LedgerError("the founding decisions must cover the exact publication source")
    path = scope["founding_package"] / financial_gate.FOUNDING_FILES["release_manifest"]
    approved = read_bounded(path, MAX_BYTES)
    commitment = financial_gate.document_commitment(approved)
    if commitment != approval["statement"]["founding_package"]["release_manifest"]:
        raise LedgerError("the release manifest changed after approval verification")
    inventory = loads(approved)
    schema = inventory.get("schema") if type(inventory) is dict else None
    if schema == repository_distribution.SCHEMA:
        if publication_policy_pin is None or repository_release_id is None:
            raise LedgerError("repository software requires its independently retained release ID and native admission policy")
        published_manifest = assets / repository_distribution.MANIFEST
        manifest_sha256 = sha256(approved).hexdigest()
        if read_bounded(published_manifest, MAX_BYTES) != approved:
            raise LedgerError("repository manifest differs from the signed founding release")
        repository_distribution.verify_directory(assets, source, inventory["tree"], manifest_sha256, **selected)
        with TemporaryDirectory() as temporary:
            receipt = repository_distribution.fetch_published(source, inventory["tree"], manifest_sha256,
                                                               repository_release_id, Path(temporary) / "release", **selected)
        if repository_release is not None:
            repository_financial_admission.verify_release_scope(repository_release, receipt)
        directory = scope["founding_package"]
        def read_approved(name):
            filename = (financial_gate.FOUNDING_FILES | financial_gate.FOUNDING_REPOSITORY_FILES)[name]
            raw = read_bounded(directory / filename, MAX_BYTES)
            if financial_gate.document_commitment(raw) != approval["statement"]["founding_package"][name]:
                raise LedgerError("native admission file differs from the signed founding record")
            return raw

        if loads(read_approved("repository_release_readback")) != receipt:
            raise LedgerError("public repository readback differs from the signed founding record")
        native_policy = loads(read_approved("repository_admission_policy"))
        native_approval = loads(read_approved("repository_admission"))
        accepted = read_approved("acceptance_record")
        repository_financial_admission.verify(receipt, accepted, native_policy, publication_policy_pin,
                                              native_approval, at_unix=now, backend=ledger.crypto, identity=identity)
        keys = {key for signer in native_policy["signers"].values() for key in signer.values()}
        history._check_capability_review_roles(ledger.genesis, keys)
        history._check_no_role_overlap(ledger.state, keys)
        if read_bounded(published_manifest, MAX_BYTES) != approved:
            raise LedgerError("repository manifest changed during verification")
        tag, count = identity.tag, len(inventory["files"])
    elif schema == production_release.MANIFEST:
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
    audited.add_argument("--repository-release-id", type=int, help="independently retained immutable release ID")
    audited.add_argument("--repository-release", type=Path, help="independently retained immutable successor release scope")
    args = parser.parse_args(argv)
    try:
        ledger = StandardNativeLedger(read_json(args.genesis), VerifyOnlyCrypto())
        if ledger.chain_id != args.chain_id:
            raise LedgerError("genesis differs from the independent chain identity")
        if args.command == "prepare":
            result = manifest(ledger, args.source, args.assets)
        else:
            repository_release = read_json(args.repository_release) if args.repository_release is not None else None
            if args.repository_release is not None and repository_release is None:
                raise LedgerError("the independently retained repository release must be an object")
            result = verify(ledger, args.source, args.assets, args.admission, now=int(time()),
                            publication_policy_pin=args.publication_policy_pin,
                            repository_release_id=args.repository_release_id, repository_release=repository_release)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")
    print(canonical(result).decode("utf-8"))


if __name__ == "__main__":
    main()
