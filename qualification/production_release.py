"""Verify and publish the exact approved SOVEREIGN Ω v1.0.0 public software package."""

from argparse import ArgumentParser
from hashlib import sha256
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from time import time
from zipfile import ZipFile

from cryptogenesis import codec, history
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from cryptogenesis.research_storage import read_bounded
from qualification import testnet_prerelease as delivery


TAG = "sovereign-v1.0.0"
TITLE = "SOVEREIGN Ω v1.0.0 — THE BIRTH OF A SOVEREIGN ECONOMY"
ARTIFACT = "sovereign-v1.0.0-public-delivery"
MANIFEST = "sovereign.production-release-manifest.v1"
ACCEPTANCE = "sovereign.production-release-acceptance.v1"
POLICY = "sovereign.production-publication-policy.v1"
APPROVAL = "sovereign.production-software-publication.v1"
DOMAIN = b"SOVEREIGN/production-software-publication/v1\x00"
CONTROL = frozenset({"release-manifest.json", "acceptance-record.json", "publication-policy.json",
                     "publication-approval.json", "qualified-main-runs.json"})
REVIEW_EVIDENCE = frozenset({"software-integrity", "historical-continuity", "security", "custody", "wallet",
                             "sovereign-access", "consensus", "autonomous-recovery", "disaster-recovery",
                             "succession", "economics", "monetary-constitution", "legal", "genesis-control",
                             "genesis", "operator-topology"})
REQUIRED_PRODUCTS = frozenset({"source", "validator", "wallet", "verifier"})
PRODUCTS = REQUIRED_PRODUCTS | {"documentation", "provenance", "sdk"}
_SHA256 = re.compile(r"[a-f0-9]{64}")
_GIT = re.compile(r"[a-f0-9]{40}")
_ASSET = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,179}")


def policy_pin(policy):
    return codec.digest(POLICY, policy)


def signing_message(statement):
    return DOMAIN + codec.canonical(statement)


def _verify_approval(policy, pin, approval, expected, backend):
    _object(policy, {"schema", "threshold", "signers"}, "production publication policy")
    history._commitment(pin, "independently trusted production publication policy")
    delivery.checked(policy["schema"] == POLICY and compare_digest(policy_pin(policy), pin),
                     "production publication policy differs from the enrolled pin")
    signers = _object(policy["signers"], label="publication signers")
    delivery.checked(3 <= len(signers) <= 7, "publication requires three to seven release authorities")
    quorum = _integer(policy["threshold"], len(signers) * 2 // 3 + 1, len(signers), "publication quorum")
    keys = set()
    for name, entry in signers.items():
        _identifier(name, "production release authority")
        _object(entry, set(PQ_ONLY_ALGORITHMS), "production release signer keys")
        for algorithm, public in entry.items():
            delivery.checked(backend.validate_public_key(algorithm, public) and public not in keys,
                             "production authorities require disjoint valid keys")
            keys.add(public)
    _object(approval, {"statement", "signatures"}, "publication approval")
    statement = _object(approval["statement"], expected.keys() | {"issued_at", "valid_until"}, "publication statement")
    delivery.checked(all(statement[field] == value for field, value in expected.items()),
                     "publication approval differs from the exact software and accepted evidence")
    issued = _integer(statement["issued_at"], label="publication issuance")
    expires = _integer(statement["valid_until"], issued + 1, label="publication expiry")
    signatures = _object(approval["signatures"], label="publication signatures")
    delivery.checked(signatures.keys() <= signers.keys() and len(signatures) >= quorum,
                     "publication needs its enrolled release quorum")
    message = signing_message(statement)
    for name, entry in signatures.items():
        _object(entry, set(PQ_ONLY_ALGORITHMS), "publication signature bundle")
        delivery.checked(all(backend.verify(algorithm, signers[name][algorithm], proof, message)
                             for algorithm, proof in entry.items()), "invalid native production publication signature")
    return issued, expires


def verify(directory, source, tree, pin, *, expected_runs=None, backend=None):
    """Check the independently authorized package without executing an asset or granting activation."""
    delivery.checked(_GIT.fullmatch(source) and _GIT.fullmatch(tree), "exact production Git source and tree are required")
    control = {name: read_bounded(directory / name, codec.MAX_BYTES) for name in CONTROL}
    identity = {"repository": delivery.REPO, "tag": TAG, "source": source, "tree": tree}
    manifest = _object(codec.loads(control["release-manifest.json"]),
                       identity.keys() | {"schema", "files"}, "production release manifest")
    delivery.checked(manifest["schema"] == MANIFEST and all(manifest[field] == value for field, value in identity.items()),
                     "production manifest differs from the selected source and tree")
    acceptance = _object(codec.loads(control["acceptance-record.json"]),
                         identity.keys() | {"schema", "evidence"}, "production acceptance record")
    delivery.checked(acceptance["schema"] == ACCEPTANCE and all(acceptance[field] == value for field, value in identity.items()),
                     "production acceptance differs from the selected source and tree")
    evidence = _object(acceptance["evidence"], REVIEW_EVIDENCE, "production acceptance evidence")
    for receipt in evidence.values():
        history._commitment(receipt, "independent production review evidence commitment")
    runs = codec.loads(control["qualified-main-runs.json"])
    delivery.checked(type(runs) is dict and runs.keys() == delivery.JOBS.keys()
                     and (expected_runs is None or runs == expected_runs),
                     "production package lacks the exact canonical main qualification matrix")
    expected = {**identity, "schema": APPROVAL, "purpose": "software-publication",
                "manifest_sha256": sha256(control["release-manifest.json"]).hexdigest(),
                "acceptance_sha256": sha256(control["acceptance-record.json"]).hexdigest(),
                "main_qualification_sha256": sha256(control["qualified-main-runs.json"]).hexdigest()}
    window = _verify_approval(codec.loads(control["publication-policy.json"]), pin,
                              codec.loads(control["publication-approval.json"]), expected,
                              backend if backend is not None else OpenSSLCrypto())
    files = _object(manifest["files"], label="production public software assets")
    delivery.checked(all(_ASSET.fullmatch(name) and name not in CONTROL for name in files)
                     and len({name.casefold() for name in files.keys() | CONTROL}) == len(files) + len(CONTROL)
                     and {path.name for path in directory.iterdir()} == files.keys() | CONTROL,
                     "unexpected, missing or ambiguous production release files")
    products = set()
    for name, asset in files.items():
        _object(asset, {"product", "bytes", "sha256"}, "production asset")
        size = _integer(asset["bytes"], 1, delivery.MAX_ASSET, "production asset size")
        path = directory / name
        delivery.checked(type(asset["product"]) is str and asset["product"] in PRODUCTS
                         and type(asset["sha256"]) is str and _SHA256.fullmatch(asset["sha256"])
                         and path.is_file() and not path.is_symlink() and path.stat().st_size == size
                         and compare_digest(delivery.checksum(path), asset["sha256"]),
                         f"production asset differs from its signed inventory: {name}")
        products.add(asset["product"])
    delivery.checked(REQUIRED_PRODUCTS <= products, "production source, validator, wallet and verifier are required")
    return window


def _receive(artifact_id, digest, source, output):
    delivery.positive_id(artifact_id)
    delivery.checked(_SHA256.fullmatch(digest), "provide the retained SHA-256 of the staging artifact")
    artifact = delivery.api(f"actions/artifacts/{artifact_id}")
    run_id = delivery.positive_id(artifact["workflow_run"]["id"])
    run = delivery.api(f"actions/runs/{run_id}")
    delivery.checked(artifact["id"] == artifact_id and artifact["name"] == ARTIFACT and artifact["expired"] is False
                     and artifact["workflow_run"]["head_sha"] == source and artifact["digest"] == "sha256:" + digest
                     and run["id"] == run_id and run["head_sha"] == source and run["status"] == "completed"
                     and run["conclusion"] == "success"
                     and all(run[field]["full_name"] == delivery.REPO for field in ("head_repository", "repository")),
                     "staging artifact does not match a successful exact-source canonical repository run")
    with TemporaryDirectory(dir=output.parent) as staging:
        archive = Path(staging) / "delivery.zip"
        with archive.open("xb") as file:
            delivery.gh("api", f"repos/{delivery.REPO}/actions/artifacts/{artifact_id}/zip", stdout=file)
        delivery.checked(archive.stat().st_size == artifact["size_in_bytes"]
                         and compare_digest(delivery.checksum(archive), digest), "staging download differs from its pin")
        with ZipFile(archive) as package:
            entries = package.infolist()
            names = {entry.filename.casefold() for entry in entries}
            delivery.checked(len(names) == len(entries) and CONTROL <= {entry.filename for entry in entries}
                             and all(_ASSET.fullmatch(entry.filename) and 0 < entry.file_size <= delivery.MAX_ASSET
                                     for entry in entries), "invalid production staging archive inventory")
            output.mkdir()
            for entry in entries:
                with package.open(entry) as source_file, (output / entry.filename).open("xb") as target:
                    copyfileobj(source_file, target)


def publish(artifact_id, artifact_digest, approved_source, policy_pin_value, selected_id):
    delivery.checked(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and _GIT.fullmatch(approved_source),
                     "production publication requires explicit dispatch with an approved source")
    source = delivery.canonical_release_source(TAG, approved_source)
    tree = delivery.git("rev-parse", source + "^{tree}")
    runs = delivery.gate(source)
    with TemporaryDirectory() as temporary:
        output = Path(temporary) / "assets"
        _receive(artifact_id, artifact_digest, source, output)
        issued, expires = verify(output, source, tree, policy_pin_value, expected_runs=runs)
        _integer(int(time()), issued, expires - 1, "publication approval is outside its validity window")

        def recheck_source():
            current = delivery.canonical_release_source(TAG, approved_source)
            delivery.checked(delivery.gate(source) == runs and issued <= int(time()) < expires,
                             "production approval expired or its exact qualification changed before promotion")
            return current

        notes = (f"**SOVEREIGN Ω v1.0.0 · Founding software**\n\nReviewed source `{source}` and tree `{tree}`. "
                 "Verify the exact release manifest and publication quorum using an independently enrolled policy. "
                 "Constitutional adoption, financial activation and network commissioning have their own recorded decisions.\n\n"
                 f"**SOVEREIGN Ω v1.0.0 · Logiciel fondateur**\n\nRévision examinée `{source}` et arbre `{tree}`. "
                 "Vérifiez le manifeste et le quorum de publication avec une politique obtenue de manière indépendante. "
                 "L’adoption constitutionnelle, l’activation financière et la mise en service font l’objet de décisions distinctes.")
        return delivery.publish_verified_files({path.name: path for path in output.iterdir()}, source, selected_id,
                                               tag=TAG, title=TITLE, notes=notes, prerelease=False,
                                               recheck_source=recheck_source)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("verify")
    check.add_argument("directory", type=Path)
    check.add_argument("--tree", required=True)
    check.add_argument("--policy-pin", required=True)
    promote = commands.add_parser("publish")
    promote.add_argument("--artifact-id", type=int, required=True)
    promote.add_argument("--artifact-sha256", required=True)
    promote.add_argument("--release-id", type=int)
    for command in (check, promote):
        command.add_argument("--approved-source", required=True)
    args = parser.parse_args()
    if args.command == "verify":
        issued, valid_until = verify(args.directory, args.approved_source, args.tree, args.policy_pin)
        print(json.dumps({"source": args.approved_source, "tree": args.tree, "tag": TAG,
                          "publication_issued_at": issued, "publication_valid_until": valid_until,
                          "scope": "software-publication", "package_verified": True}))
    else:
        publish(args.artifact_id, args.artifact_sha256, args.approved_source,
                os.environ.get("SOVEREIGN_PUBLICATION_POLICY_PIN", ""), args.release_id)


if __name__ == "__main__":
    main()
