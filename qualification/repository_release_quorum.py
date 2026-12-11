"""Prepare and check the detached release quorum for successor software distribution."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import codec
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.research_storage import read_bounded
from qualification import production_release as release, production_staging
from qualification.repository_distribution import MANIFEST, SUMS
from qualification.repository_release_identity import RepositoryReleaseIdentity


SCHEMA = "sovereign.repository-software-publication.v1"
RECEIPT = "sovereign.repository-software-publication-quorum.v1"


def expected(statement_directory, source, tree, manifest_sha256, *, identity):
    release.delivery.checked(not identity.legacy, "select a successor software release")
    manifest = read_bounded(statement_directory / MANIFEST, codec.MAX_BYTES)
    checksums = read_bounded(statement_directory / SUMS, codec.MAX_BYTES)
    release.delivery.checked(sha256(manifest).hexdigest() == manifest_sha256,
                             "quorum requires the approved software manifest digest")
    return {
        **identity.manifest_identity(source, tree),
        "schema": SCHEMA,
        "purpose": "software-publication",
        "manifest_sha256": manifest_sha256,
        "checksums_sha256": sha256(checksums).hexdigest(),
    }


def verify(raw, statement, pin, *, backend=None):
    bundle = release._object(codec.loads(raw), {"policy", "approval"}, "repository release quorum evidence")
    if backend is None:
        backend = OpenSSLCrypto()
    window = release._verify_approval(bundle["policy"], pin, bundle["approval"], statement, backend)
    release._require_current(window)
    receipt = {
        **statement,
        "schema": RECEIPT,
        "policy_pin": pin,
        "approval_sha256": sha256(raw).hexdigest(),
        "issued_at": window[0],
        "valid_until": window[1],
        "financial_activation": False,
    }
    return window, receipt


def read_approved(url, origin, digest):
    with TemporaryDirectory(prefix="sovereign-release-quorum-") as work:
        approval = Path(work) / "quorum.json"
        production_staging._download(url, origin, digest, approval, max_bytes=codec.MAX_BYTES)
        return read_bounded(approval, codec.MAX_BYTES)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--release-tag", required=True, type=RepositoryReleaseIdentity)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--issued-at", required=True, type=int)
    parser.add_argument("--valid-until", required=True, type=int)
    args = parser.parse_args()
    fields = expected(args.directory, args.source, args.tree, args.manifest_sha256, identity=args.release_tag)
    statement = {**fields, "issued_at": args.issued_at, "valid_until": args.valid_until}
    release._require_current(release._window(statement))
    print(codec.canonical(statement).decode("ascii"))


if __name__ == "__main__":
    main()
