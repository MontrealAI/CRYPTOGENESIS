"""Build the bilingual source distribution with the original public governed-four certificates."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_SHA256 = "5a087ec769f9acd5cc77248ab3b9fc886fb1565f5476a49f63fc72a2a395e2a3"
CAMPAIGN = "chains/governed-four/"
PUBLIC_FILES = ("genesis.json", "genesis-possession.json", "ledger.jsonl",
                *(f"seal-{height:03d}.json" for height in range(1, 20)))


def build(revision, evidence, output):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("supply the full independently retained source commit")
    obj = subprocess.check_output(["git", "-C", ROOT, "cat-file", "-t", revision], text=True).strip()
    if obj != "commit":
        raise ValueError("release object must be a Git commit")
    git = ["git", "--no-replace-objects", "-C", ROOT]
    tree = subprocess.check_output([*git, "rev-parse", revision + "^{tree}"], text=True).strip()
    src = subprocess.check_output([*git, "archive", "--format=zip", revision])
    with evidence.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != EVIDENCE_SHA256:
            raise ValueError("original EMERGENCE evidence digest mismatch")
        stream.seek(0)
        with ZipFile(stream) as original:
            extra = {"evidence/" + CAMPAIGN + name: original.read(CAMPAIGN + name) for name in PUBLIC_FILES}
    manifest = {
        "schema": "cryptogenesis.participant-release.v1", "source": revision,
        "source_tree": tree,
        "original_evidence_zip_sha256": EVIDENCE_SHA256, "included_campaign": CAMPAIGN.rstrip("/"),
    }
    extra["RELEASE.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    with ZipFile(BytesIO(src)) as source, tempfile.NamedTemporaryFile(dir=output.parent) as tmp:
        wanted = {"START-HERE.html", "participant/edition.js", "participant/edition.css", "participant/history.js"}
        if not wanted <= set(source.namelist()):
            raise ValueError("the source commit does not include the complete participant edition")
        if (set(extra) | {"SHA256SUMS"}) & set(source.namelist()):
            raise ValueError("bundle metadata or public certificate path collides with a tracked release file")
        with ZipFile(tmp, "w", compression=ZIP_STORED) as bundle:
            sums = []

            def add(name, data, mode):
                entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = mode << 16
                bundle.writestr(entry, data, compress_type=ZIP_STORED)
                sums.append(f"{sha256(data).hexdigest()}  {name}\n")

            for entry in sorted(source.infolist(), key=lambda item: item.filename):
                if not entry.is_dir():
                    add(entry.filename, source.read(entry), (entry.external_attr >> 16) or 0o100644)
            for name, data in sorted(extra.items()):
                add(name, data, 0o100644)
            add("SHA256SUMS", "".join(sums).encode("ascii"), 0o100644)
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, output)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--evidence", required=True, type=Path, help="original EMERGENCE evidence ZIP")
    parser.add_argument("--output", required=True, type=Path, help="new destination ZIP")
    args = parser.parse_args()
    try:
        build(args.source, args.evidence, args.output)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"participant release stopped: {exc}\n")
    print(args.output)


if __name__ == "__main__":
    main()
