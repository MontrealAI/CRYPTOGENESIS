"""Authorize an exact local OCI image layout with a certified account policy."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import tarfile
import tempfile
import zlib

from .codec import canonical
from .crypto import OpenSSLCrypto, SUPPORTED_ALGORITHMS
from .custody import load_pinned_history
from .ledger import Ledger, block_message, envelope, make_genesis, make_policy, tx_message
from .wallet import load_wallet, new_keys, read_json, save_wallet, write_json

INDEX = "application/vnd.oci.image.index.v1+json"
MANIFEST = "application/vnd.oci.image.manifest.v1+json"
CONFIG = "application/vnd.oci.image.config.v1+json"
LAYER = "application/vnd.oci.image.layer.v1.tar"
LAYER_TYPES = frozenset((LAYER, LAYER + "+gzip"))
APPROVAL = "cryptogenesis.oci-image-approval.v1"
FRAGMENT = "cryptogenesis.oci-image-approval-fragment.v1"
RECEIPT = "cryptogenesis.oci-image-verification.v1"
MAX_METADATA = 2 * 1024 * 1024
MAX_LAYER = 512 * 1024 * 1024
MAX_IMAGE = 2 * 1024 * 1024 * 1024
MAX_LAYERS = 128
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}")
PLATFORM = re.compile(r"[a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*){1,2}")


class ApprovalError(ValueError):
    """A local OCI artifact or its separate approval does not match operator intent."""


def _exact(value, fields, label):
    if type(value) is not dict or set(value) != fields:
        raise ApprovalError(f"invalid {label} fields")
    return value


def _match(pattern, value, label):
    if type(value) is not str or not pattern.fullmatch(value):
        raise ApprovalError(f"invalid {label}")
    return value


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ApprovalError("duplicate OCI metadata field")
        result[key] = value
    return result


def _object(raw):
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        raise ApprovalError("invalid OCI JSON metadata") from None
    if type(value) is not dict:
        raise ApprovalError("OCI metadata must be an object")
    return value


@contextmanager
def _directory(path, parent=None):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(path, flags, dir_fd=parent)
    try:
        yield descriptor
    finally:
        os.close(descriptor)


@contextmanager
def _file(name, parent, maximum):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(name, flags, dir_fd=parent)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 <= info.st_size <= maximum:
            raise ApprovalError("OCI input must be a bounded regular file")
        yield stream


def _metadata(name, parent):
    with _file(name, parent, MAX_METADATA) as stream:
        raw = stream.read(MAX_METADATA + 1)
    if len(raw) > MAX_METADATA:
        raise ApprovalError("OCI metadata exceeds the byte limit")
    return _object(raw)


def _descriptor(value, media_types, maximum):
    if type(value) is not dict or not {"digest", "mediaType", "size"} <= set(value):
        raise ApprovalError("OCI descriptor lacks digest, media type, or size")
    if {"urls", "data", "artifactType"} & set(value):
        raise ApprovalError("OCI approval requires local image blobs")
    name = _match(DIGEST, value["digest"], "OCI SHA-256 digest")
    media_type, size = value["mediaType"], value["size"]
    if type(media_type) is not str or media_type not in media_types or type(size) is not int or not 0 <= size <= maximum:
        raise ApprovalError("OCI descriptor media type or byte count is outside the image profile")
    return name, size


def _blob(parent, description, *, metadata=False):
    digest, size = description
    sha = hashlib.sha256()
    data = [] if metadata else None
    remaining = size
    with _file(digest.split(":")[1], parent, size) as stream:
        while remaining:
            chunk = stream.read(min(remaining, 1024 * 1024))
            if not chunk:
                raise ApprovalError("OCI blob is shorter than its descriptor")
            sha.update(chunk)
            remaining -= len(chunk)
            if data is not None:
                data.append(chunk)
        if stream.read(1) or digest != f"sha256:{sha.hexdigest()}":
            raise ApprovalError("local OCI blob does not match its descriptor")
    return _object(b"".join(data)) if data is not None else None


class _CompressedBlob:
    def __init__(self, stream, count):
        self.stream = stream
        self.remaining = count
        self.digest = hashlib.sha256()

    def read(self, length):
        # Permit one extra stored byte so an appended tail cannot be ignored.
        chunk = self.stream.read(min(length, self.remaining + 1))
        self.remaining -= len(chunk)
        if self.remaining < 0:
            raise ApprovalError("compressed OCI layer exceeds its descriptor size")
        self.digest.update(chunk)
        return chunk


def _gzip_layer(parent, description, diff_id, budget):
    digest, size = description
    expanded, raw = 0, hashlib.sha256()
    try:
        with _file(digest.split(":")[1], parent, size) as stream:
            stored = _CompressedBlob(stream, size)
            with gzip.GzipFile(fileobj=stored) as archive:
                for chunk in iter(lambda: archive.read(1024 * 1024), b""):
                    expanded += len(chunk)
                    if expanded > budget:
                        raise ApprovalError("expanded OCI layer exceeds the byte limit")
                    raw.update(chunk)
    except (EOFError, gzip.BadGzipFile, zlib.error) as exc:
        raise ApprovalError("invalid gzip OCI layer") from exc
    if stored.remaining or digest != f"sha256:{stored.digest.hexdigest()}" or diff_id != f"sha256:{raw.hexdigest()}":
        raise ApprovalError("compressed OCI layer does not match its descriptor and rootfs diff ID")
    return expanded


def image_layout(layout, manifest_digest, platform):
    """Verify one selected OCI manifest and every referenced local blob."""
    _match(DIGEST, manifest_digest, "expected OCI manifest digest")
    _match(PLATFORM, platform, "expected OCI platform")
    if len(platform) > 128:
        raise ApprovalError("expected OCI platform is too long")
    with _directory(layout) as root:
        header = _metadata("oci-layout", root)
        index = _metadata("index.json", root)
        if header.get("imageLayoutVersion") != "1.0.0":
            raise ApprovalError("OCI Image Layout 1.0 is required")
        if (type(index.get("schemaVersion")) is not int or index["schemaVersion"] != 2
                or index.get("mediaType", INDEX) != INDEX or type(index.get("manifests")) is not list):
            raise ApprovalError("invalid OCI image index")
        choices = [item for item in index["manifests"]
                   if type(item) is dict and item.get("digest") == manifest_digest]
        if len(choices) != 1:
            raise ApprovalError("expected manifest must occur exactly once in the local OCI index")
        item = choices[0]
        manifest = _descriptor(item, (MANIFEST,), MAX_METADATA)
        with _directory("blobs", root) as blobs, _directory("sha256", blobs) as storage:
            metadata = _blob(storage, manifest, metadata=True)
            if (type(metadata.get("schemaVersion")) is not int or metadata["schemaVersion"] != 2
                    or metadata.get("mediaType", MANIFEST) != MANIFEST
                    or set(metadata) & {"subject", "artifactType"}):
                raise ApprovalError("expected a deployable OCI image manifest")
            config = _descriptor(metadata.get("config"), (CONFIG,), MAX_METADATA)
            layers = metadata.get("layers")
            if type(layers) is not list or len(layers) > MAX_LAYERS:
                raise ApprovalError("invalid OCI layer count")
            layer_data = [_descriptor(layer, LAYER_TYPES, MAX_LAYER) for layer in layers]
            total = manifest[1] + config[1] + sum(size for _, size in layer_data)
            if total > MAX_IMAGE:
                raise ApprovalError("OCI image exceeds the verification budget")
            configuration = _blob(storage, config, metadata=True)
            names = tuple(configuration.get(field) for field in ("os", "architecture", "variant"))
            if type(names[0]) is not str or type(names[1]) is not str or any(
                value is not None and type(value) is not str for value in names
            ):
                raise ApprovalError("invalid OCI config platform")
            config_platform = "/".join(value for value in names if value is not None)
            if config_platform != platform:
                raise ApprovalError("OCI config platform does not match deployment target")
            if "platform" in item:
                referenced = item["platform"]
                if type(referenced) is not dict or tuple(referenced.get(field) for field in (
                    "os", "architecture", "variant",
                )) != names:
                    raise ApprovalError("OCI index platform disagrees with its config")
            rootfs = configuration.get("rootfs")
            if (type(rootfs) is not dict or rootfs.get("type") != "layers"
                    or type(rootfs.get("diff_ids")) is not list or len(rootfs["diff_ids"]) != len(layer_data)):
                raise ApprovalError("OCI config does not describe the selected layers")
            expanded_total = 0
            for index, layer in enumerate(layer_data):
                diff_id = _match(DIGEST, rootfs["diff_ids"][index], "rootfs diff ID")
                budget = min(MAX_LAYER, MAX_IMAGE - expanded_total)
                if layers[index]["mediaType"] == LAYER:
                    if diff_id != layer[0] or layer[1] > budget:
                        raise ApprovalError("uncompressed OCI layer does not match its rootfs diff ID or limit")
                    _blob(storage, layer)
                    expanded_total += layer[1]
                else:
                    expanded_total += _gzip_layer(storage, layer, diff_id, budget)
    return {"manifest_digest": manifest_digest, "configuration_digest": config[0],
            "layers": [identifier for identifier, _ in layer_data],
            "platform": platform, "verified_bytes": total}


def approval_body(ledger, artifact, project, environment, approver):
    for name, value in (("project", project), ("environment", environment), ("approver", approver)):
        _match(LABEL, value, name)
    snapshot = ledger.state
    account = snapshot["accounts"].get(approver)
    if account is None:
        raise ApprovalError("approver is absent from the pinned ledger")
    return {"schema": APPROVAL, "artifact": artifact, "project": project, "environment": environment,
            "approver": approver, "chain_id": ledger.chain_id, "history_tip": ledger.tip,
            "height": ledger.height, "epoch": snapshot["epoch"], "policy_version": account["policy"]["version"]}


def approval_message(body):
    return b"CRYPTOGENESIS/oci-deployment-approval/v1\x00" + canonical(body)


def _authorization(ledger, body, algorithm):
    policy = ledger.state["accounts"][body["approver"]]["policy"]
    if type(algorithm) is not str or algorithm not in policy["keys"] or algorithm not in ledger.active_algorithms:
        raise ApprovalError("key is not active under the pinned approver policy")
    return policy["keys"][algorithm]


def sign(ledger, expected, intent, algorithm, wallet):
    if canonical(intent) != canonical(expected):
        raise ApprovalError("intent differs from the independently selected deployment")
    public_key = _authorization(ledger, expected, algorithm)
    key = load_wallet(wallet, ledger.crypto, only_algorithm=algorithm)[algorithm]
    if key.public_key != public_key:
        raise ApprovalError("wallet does not match the pinned approver key")
    return {"schema": FRAGMENT, "body": expected, "algorithm": algorithm,
            "signature": ledger.crypto.sign(key, approval_message(expected))}


def combine(ledger, expected, fragments):
    if not 1 <= len(fragments) <= len(SUPPORTED_ALGORITHMS):
        raise ApprovalError("invalid number of approval fragments")
    signatures = {}
    for item in fragments:
        _exact(item, {"schema", "body", "algorithm", "signature"}, "approval fragment")
        if item["schema"] != FRAGMENT or canonical(item["body"]) != canonical(expected):
            raise ApprovalError("approval fragment is for a different deployment")
        algorithm = item["algorithm"]
        if type(algorithm) is not str or algorithm in signatures:
            raise ApprovalError("invalid or repeated approval algorithm")
        _authorization(ledger, expected, algorithm)
        signatures[algorithm] = item["signature"]
    result = {"body": expected, "signatures": signatures}
    verify(ledger, expected, result)
    return result


def verify(ledger, expected, approval):
    _exact(approval, {"body", "signatures"}, "approval")
    if canonical(approval["body"]) != canonical(expected) or type(approval["signatures"]) is not dict:
        raise ApprovalError("approval differs from the selected image, environment, or trust anchor")
    for algorithm in approval["signatures"]:
        _authorization(ledger, expected, algorithm)
    ledger.authorize_account_statement(expected["approver"], approval["signatures"], approval_message(expected))
    return {"schema": RECEIPT, "verified": True, "approval": expected}


def _fixture(path, *, compressed=False):
    def blob(value):
        data = value if type(value) is bytes else canonical(value)
        identifier = hashlib.sha256(data).hexdigest()
        directory = path / "blobs" / "sha256"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / identifier).write_bytes(data)
        return {"digest": f"sha256:{identifier}", "size": len(data)}

    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        sample = b"CRYPTOGENESIS OCI custody reference\n"
        file = tarfile.TarInfo("message.txt")
        file.size, file.mode = len(sample), 0o444
        archive.addfile(file, io.BytesIO(sample))
    raw = stream.getvalue()
    layer = {**blob(gzip.compress(raw, mtime=0) if compressed else raw),
             "mediaType": LAYER + "+gzip" if compressed else LAYER}
    configuration = {"architecture": "amd64", "os": "linux", "config": {},
                     "rootfs": {"type": "layers", "diff_ids": [f"sha256:{hashlib.sha256(raw).hexdigest()}"]}}
    manifest = {**blob({"schemaVersion": 2, "mediaType": MANIFEST,
                        "config": {**blob(configuration), "mediaType": CONFIG}, "layers": [layer]}),
                "mediaType": MANIFEST, "platform": {"os": "linux", "architecture": "amd64"}}
    write_json(path / "oci-layout", {"imageLayoutVersion": "1.0.0"})
    write_json(path / "index.json", {"schemaVersion": 2, "mediaType": INDEX, "manifests": [manifest]})
    return manifest["digest"]


def exercise():
    """Exercise the approval consumer over an OCI image built from real blob bytes."""
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-oci-") as work:
        root = Path(work)
        image = root / "image"
        image_digest = _fixture(image)
        artifact = image_layout(image, image_digest, "linux/amd64")
        crypto = OpenSSLCrypto()
        keys = new_keys(crypto)
        validators = {name: new_keys(crypto) for name in ("v1", "v2", "v3", "v4")}
        ledger = Ledger(make_genesis(
            {"deploy": {"policy": make_policy(keys.values()), "balance": 0}},
            {name: make_policy(wallet.values()) for name, wallet in validators.items()},
            survivor_only_retirement=True,
        ), crypto)
        expected = approval_body(ledger, artifact, "montrealai/cryptogenesis", "valueless-testnet", "deploy")
        wallets = {}
        for algorithm, key in keys.items():
            wallet = root / f"{algorithm}.wallet.json"
            save_wallet(wallet, {algorithm: key})
            wallets[algorithm] = wallet
        fragments = [sign(ledger, expected, expected, algorithm, wallets[algorithm])
                     for algorithm in ("ed25519", "ml-dsa-65")]
        approval = combine(ledger, expected, fragments)
        receipt = verify(ledger, expected, approval)

        def rejected(operation, args):
            try:
                operation(*args)
            except (ValueError, OSError):
                return True
            return False

        foreign = approval_body(ledger, artifact, "montrealai/cryptogenesis", "different-network", "deploy")
        unauthorized = {**approval, "signatures": {"ed25519": fragments[0]["signature"]}}
        one_refused = rejected(verify, (ledger, expected, unauthorized))
        environment_refused = rejected(verify, (ledger, foreign, approval))
        wrong_platform_refused = rejected(image_layout, (image, image_digest, "linux/arm64"))
        survivors = ("ml-dsa-65", "slh-dsa-sha2-128f")
        retirement = ledger.transaction("retire_family", "governance", {"family": "elliptic-curve"})

        def quorum(message):
            return {identity: {name: crypto.sign(keys[name], message) for name in survivors}
                    for identity, keys in list(validators.items())[:ledger.quorum]}

        block = ledger.prepare_block([envelope(retirement, approvals=quorum(tx_message(retirement)))])
        ledger.commit({"body": block, "certificate": quorum(block_message(block))})
        refreshed = approval_body(ledger, artifact, "montrealai/cryptogenesis", "valueless-testnet", "deploy")
        stale_refused = rejected(verify, (ledger, refreshed, approval))
        renewed = combine(ledger, refreshed, [sign(ledger, refreshed, refreshed, name, wallets[name])
                                             for name in survivors])
        survivor_receipt = verify(ledger, refreshed, renewed)
        layer = image / "blobs" / "sha256" / artifact["layers"][0].split(":")[1]
        contents = layer.read_bytes()
        layer.write_bytes(contents[:-1] + bytes([contents[-1] ^ 1]))
        changed_layer_refused = rejected(image_layout, (image, image_digest, "linux/amd64"))
        checks = {"two_families_approved": receipt["verified"], "one_family_refused": one_refused,
                  "wrong_environment_refused": environment_refused, "wrong_platform_refused": wrong_platform_refused,
                  "stale_approval_refused_after_retirement": stale_refused,
                  "surviving_families_approve_exact_image": survivor_receipt["verified"],
                  "changed_layer_bytes_refused": changed_layer_refused}
        return {"status": "passed" if all(checks.values()) else "failed", "image": artifact,
                "certified_tip": ledger.tip, "approval_epoch": ledger.state["epoch"], "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    exercise_parser = commands.add_parser("exercise")
    exercise_parser.add_argument("--output", type=Path)
    for action in ("prepare", "sign", "combine", "verify"):
        command = commands.add_parser(action)
        command.add_argument("--layout", type=Path, required=True)
        command.add_argument("--manifest", required=True)
        command.add_argument("--platform", required=True)
        command.add_argument("--project", required=True)
        command.add_argument("--environment", required=True)
        command.add_argument("--approver", required=True)
        command.add_argument("--archive", type=Path, required=True)
        command.add_argument("--expected-chain-id", required=True)
        command.add_argument("--expected-tip", required=True)
        command.add_argument("--output", type=Path)
        if action == "sign":
            command.add_argument("--intent", type=Path, required=True)
            command.add_argument("--wallet", type=Path, required=True)
            command.add_argument("--algorithm", choices=tuple(SUPPORTED_ALGORITHMS), required=True)
        elif action == "combine":
            command.add_argument("--fragment", type=Path, action="append", required=True)
        elif action == "verify":
            command.add_argument("--approval", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "exercise":
            result = exercise()
        else:
            ledger = load_pinned_history(args.archive, args.expected_chain_id, args.expected_tip)
            artifact = image_layout(args.layout, args.manifest, args.platform)
            expected = approval_body(ledger, artifact, args.project, args.environment, args.approver)
            if args.action == "prepare":
                result = expected
            elif args.action == "sign":
                result = sign(ledger, expected, read_json(args.intent), args.algorithm, args.wallet)
            elif args.action == "combine":
                if len(args.fragment) > len(SUPPORTED_ALGORITHMS):
                    raise ApprovalError("too many approval fragments")
                result = combine(ledger, expected, [read_json(path) for path in args.fragment])
            else:
                result = verify(ledger, expected, read_json(args.approval))
        if args.output is None:
            print(json.dumps(result, indent=2, sort_keys=True))
        else:
            write_json(args.output, result)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"OCI approval refused: {exc}\n")
    return 1 if result.get("status") == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
