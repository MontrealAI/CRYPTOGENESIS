"""Prepare the verified exact-source public artifact consumed by the production publisher."""

from argparse import ArgumentParser
from hashlib import sha256
from hmac import compare_digest
import os
from pathlib import Path
import re
from shutil import disk_usage
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from cryptogenesis.wallet_update import _mirror, _response
from qualification import production_release as release


_SHA256 = re.compile(r"[a-f0-9]{64}")
_GIT = re.compile(r"[a-f0-9]{40}")


def _download(url, origin, digest, target, *, max_bytes=None):
    checked = release.delivery.checked
    enrolled = _mirror(origin)
    approved = urlsplit(enrolled)
    checked(approved.path == "/", "enroll a public HTTPS staging origin")
    endpoint = urlsplit(url)
    checked(url.isascii() and not any(ord(char) <= 32 or ord(char) == 127 for char in url)
            and endpoint.scheme == "https" and endpoint.netloc == approved.netloc
            and endpoint.path.startswith("/") and endpoint.path != "/"
            and not endpoint.query and not endpoint.fragment and not endpoint.username,
            "staging archive must use the independently enrolled public HTTPS origin")
    checked(type(digest) is str and _SHA256.fullmatch(digest), "provide the approved staging archive SHA-256")
    actual = sha256()
    remaining = disk_usage(target.parent).free
    received = 0
    with _response(url, {approved.netloc}) as response, target.open("xb") as output:
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            received += len(chunk)
            checked(max_bytes is None or received <= max_bytes, "staging download exceeds its size limit")
            remaining -= len(chunk)
            checked(remaining > 0, "insufficient disk space for the staging download")
            actual.update(chunk)
            output.write(chunk)
    checked(compare_digest(actual.hexdigest(), digest), "staging archive differs from its approved SHA-256")


def stage(url, origin, digest, approved_source, policy_pin, output):
    """Produce a fresh, verified stage without mutating a release or source ref."""
    checked = release.delivery.checked
    checked(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and _GIT.fullmatch(approved_source),
            "production staging requires explicit dispatch with an approved source")
    source = release.delivery.canonical_release_source(release.TAG, approved_source)
    tree = release.delivery.git("rev-parse", source + "^{tree}")
    runs = release.delivery.gate(source)
    checked(not output.exists() and not output.is_symlink(), "production staging requires a fresh output directory")
    with TemporaryDirectory(dir=output.parent) as work:
        archive, candidate = Path(work) / "delivery.zip", Path(work) / "verified"
        _download(url, origin, digest, archive)
        release.unpack_delivery(archive, candidate)
        window = release.verify(candidate, source, tree, policy_pin, expected_runs=runs)
        release._require_current(window)
        candidate.rename(output)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--archive-url", required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--approved-source", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    stage(args.archive_url, os.environ.get("SOVEREIGN_PUBLIC_STAGING_ORIGIN", ""), args.archive_sha256,
          args.approved_source, os.environ.get("SOVEREIGN_PUBLICATION_POLICY_PIN", ""), args.output)


if __name__ == "__main__":
    main()
