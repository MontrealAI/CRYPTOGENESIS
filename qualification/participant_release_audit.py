"""Verify a participant ZIP against independently pinned Git objects and the original evidence."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
from zipfile import BadZipFile, ZIP_STORED, ZipFile


def audit(revision, evidence, evidence_digest, package, repository):
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or not re.fullmatch(r"[0-9a-f]{64}", evidence_digest):
        raise ValueError("supply the full independently retained Git commit and original evidence SHA-256")

    def git(*arguments):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", repository, *arguments])

    if git("cat-file", "-t", revision).strip() != b"commit":
        raise ValueError("reviewed object must be a commit")
    tree = {}
    for record in git("ls-tree", "-rlz", revision).split(b"\0"):
        if record:
            header, path = record.split(b"\t", 1)
            mode, kind, oid, size = header.split()
            if kind != b"blob":
                raise ValueError("nested repositories require separate source qualification")
            tree[path.decode("utf-8")] = (int(mode, 8), oid.decode("ascii"), int(size))

    campaign = "chains/governed-four/"
    seals = [f"seal-{height:03d}.json" for height in range(1, 20)]
    copies = {"evidence/" + campaign + name: campaign + name
              for name in ("genesis.json", "genesis-possession.json", "ledger.jsonl", *seals)}
    receipt = {"schema": "cryptogenesis.participant-release.v1", "source": revision,
               "source_tree": git("rev-parse", revision + "^{tree}").decode("ascii").strip(),
               "original_evidence_zip_sha256": evidence_digest, "included_campaign": campaign.rstrip("/")}
    with evidence.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != evidence_digest:
            raise ValueError("original evidence differs from independent SHA-256")
        stream.seek(0)
        with ZipFile(stream) as original, ZipFile(package) as released:
            names = released.namelist()
            expected = set(tree) | set(copies) | {"RELEASE.json", "SHA256SUMS"}
            if len(names) != len(expected) or set(names) != expected:
                raise ValueError("participant ZIP has missing, extra or repeated entries")
            sums = {}

            def check(name, data, mode):
                member = released.getinfo(name)
                if (member.compress_type != ZIP_STORED or member.file_size != len(data) or member.external_attr >> 16 != mode
                        or released.read(member) != data):
                    raise ValueError(f"participant ZIP differs from authoritative bytes or mode: {name}")
                sums[name] = sha256(data).hexdigest()

            for name, (mode, oid, size) in sorted(tree.items()):
                if released.getinfo(name).file_size != size:
                    raise ValueError(f"tracked source size differs: {name}")
                check(name, git("cat-file", "blob", oid), mode)
            for name, original_name in sorted(copies.items()):
                check(name, original.read(original_name), 0o100644)
            check("RELEASE.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode(), 0o100644)
            # Validate the package's manifest after checking every payload against its external authority.
            manifest = released.getinfo("SHA256SUMS")
            lines = {f"{digest}  {name}\n".encode("utf-8") for name, digest in sums.items()}
            if (manifest.compress_type != ZIP_STORED or manifest.file_size != sum(map(len, lines))
                    or manifest.external_attr >> 16 != 0o100644):
                raise ValueError("invalid participant manifest length or mode")
            actual = released.read(manifest).splitlines(keepends=True)
            if len(actual) != len(lines) or set(actual) != lines:
                raise ValueError("participant manifest disagrees with independent source and evidence")
    with package.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return {"source": revision, "original_evidence_sha256": evidence_digest, "package_sha256": digest,
            "git_blobs_checked": len(tree), "original_evidence_members_checked": len(copies),
            "manifest_entries_checked": len(sums)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="independently retained exact commit")
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--evidence-sha256", required=True, help="independently retained original ZIP digest")
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = audit(args.source, args.evidence, args.evidence_sha256, args.package, args.repository)
    except (ValueError, OSError, BadZipFile, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"independent participant verification stopped: {exc}\n")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
