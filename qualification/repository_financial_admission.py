"""Verify detached native admission for already published repository software."""

from datetime import datetime
from hashlib import sha256
import re

from cryptogenesis import codec, history
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, _integer, _object
from qualification import production_release as native
from qualification import repository_distribution
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


SCHEMA = "sovereign.repository-financial-admission.v1"
PURPOSE = "financial-genesis-software-admission"
DOMAIN = b"SOVEREIGN/repository-financial-admission/v1\x00"
APPROVAL_FILE = "repository-financial-admission.json"
_IDENTITY_FIELDS = {"repository", "tag", "source", "tree"}
RELEASE_SCOPE = _IDENTITY_FIELDS | {"id", "manifest_sha256"}
_READBACK_FIELDS = _IDENTITY_FIELDS | {
    "schema", "id", "published_at", "manifest_sha256", "asset_count", "scope",
    "attestation_verified", "immutable_release_verified", "financial_admission", "financial_activation",
}
_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def signing_message(statement):
    """Domain-separate admission from software publication and founding decisions."""
    return DOMAIN + codec.canonical(statement)


def release_scope(identity, source, tree, release_id, manifest_sha256):
    """Record the exact immutable software reference independently retained for a case."""
    _integer(release_id, 1, label="immutable release ID")
    native.delivery.checked(type(manifest_sha256) is str and native._SHA256.fullmatch(manifest_sha256),
                            "invalid independently retained repository manifest digest")
    return {**identity.document(source, tree), "id": release_id, "manifest_sha256": manifest_sha256}


def verify_release_scope(expected, readback=None):
    """Resolve a trusted release selection and, when supplied, match an authenticated readback."""
    _object(expected, RELEASE_SCOPE, "independently retained repository release")
    identity = RepositoryReleaseIdentity(expected["tag"])
    exact = release_scope(identity, expected["source"], expected["tree"], expected["id"], expected["manifest_sha256"])
    if readback is not None:
        _object(readback, label="verified repository software readback")
    native.delivery.checked(expected == exact and (readback is None or all(
        type(readback.get(key)) is type(value) and readback[key] == value for key, value in expected.items()
    )), "repository readback differs from the independently retained immutable release")
    return identity


def prepare(readback, acceptance_bytes, *, policy_pin, issued_at, valid_until, identity=LEGACY_IDENTITY):
    """Reconstruct what the native quorum signs from authenticated exact inputs."""
    readback = _object(readback, _READBACK_FIELDS, "verified repository software readback")
    native.delivery.checked(
        readback["schema"] == repository_distribution.RECEIPT
        and readback["scope"] == "software-distribution-only"
        and readback["repository"] == native.delivery.REPO
        and readback["tag"] == identity.tag
        and readback["attestation_verified"] is True
        and readback["immutable_release_verified"] is True
        and readback["financial_admission"] is False
        and readback["financial_activation"] is False
        and all(type(readback[key]) is str and native._GIT.fullmatch(readback[key]) for key in ("source", "tree"))
        and type(readback["manifest_sha256"]) is str and native._SHA256.fullmatch(readback["manifest_sha256"]),
        "admission requires an independently verified immutable repository software release",
    )
    release = identity.document(readback["source"], readback["tree"])
    release_id = _integer(readback["id"], 1, label="immutable release ID")
    _integer(readback["asset_count"], 1, label="immutable release asset count")
    published = readback["published_at"]
    native.delivery.checked(type(published) is str and _TIMESTAMP.fullmatch(published),
                            "invalid immutable repository publication timestamp")
    published_at_unix = int(datetime.fromisoformat(published.replace("Z", "+00:00")).timestamp())
    _integer(published_at_unix, 1, label="immutable release publication time")
    _integer(issued_at, published_at_unix + 1, label="admission issuance after publication")
    _integer(valid_until, issued_at + 1, label="repository admission expiry")
    history._commitment(policy_pin, "independently enrolled native admission policy")

    native.delivery.checked(type(acceptance_bytes) is bytes, "provide the exact software acceptance bytes")
    acceptance = _object(codec.loads(acceptance_bytes), _IDENTITY_FIELDS | {"schema", "evidence"},
                         "detached software acceptance record")
    native.delivery.checked(acceptance["schema"] == native.SOFTWARE_ACCEPTANCE
                            and all(acceptance[key] == value for key, value in release.items()),
                            "repository admission requires the exact independent software acceptance record")
    evidence = _object(acceptance["evidence"], native.SOFTWARE_REVIEW_EVIDENCE, "software acceptance evidence")
    for commitment in evidence.values():
        history._commitment(commitment, "independent software acceptance evidence commitment")
    return {
        **release, "schema": SCHEMA, "purpose": PURPOSE, "policy_pin": policy_pin,
        "release_id": release_id, "published_at": published, "manifest_sha256": readback["manifest_sha256"],
        "acceptance_sha256": sha256(acceptance_bytes).hexdigest(), "issued_at": issued_at, "valid_until": valid_until,
    }


def verify(readback, acceptance_bytes, policy, policy_pin, approval, *, at_unix, backend=None, identity=LEGACY_IDENTITY):
    """Verify the native admission at trusted live time or authenticated historical observation time.

    The caller must obtain the receipt from the public immutable release verifier.
    Archive replay uses the independently verified commissioning observation time.
    This verification supplies no Founder decisions or authority to activate SOV.
    """
    approval = _object(approval, {"statement", "signatures"}, "detached repository financial admission")
    statement = _object(approval["statement"], label="repository financial admission statement")
    expected = prepare(readback, acceptance_bytes, policy_pin=policy_pin, issued_at=statement.get("issued_at"),
                       valid_until=statement.get("valid_until"), identity=identity)
    native.delivery.checked(codec.canonical(statement) == codec.canonical(expected),
                            "admission differs from the exact immutable release and accepted software")
    window = statement["issued_at"], statement["valid_until"]
    _integer(at_unix, window[0], window[1] - 1, "repository admission verification time within its signed window")
    backend = backend if backend is not None else OpenSSLCrypto()
    signers, quorum = native._verify_policy(policy, policy_pin, backend)
    signatures = _object(approval["signatures"], label="repository financial admission signatures")
    native.delivery.checked(signatures.keys() <= signers.keys() and len(signatures) >= quorum,
                            "repository admission requires its enrolled native quorum")
    transcript = signing_message(statement)
    for name, entry in signatures.items():
        _object(entry, set(PQ_ONLY_ALGORITHMS), "repository financial admission signature bundle")
        native.delivery.checked(all(backend.verify(suite, signers[name][suite], proof, transcript)
                                    for suite, proof in entry.items()), "invalid native repository admission signature")
    return window
