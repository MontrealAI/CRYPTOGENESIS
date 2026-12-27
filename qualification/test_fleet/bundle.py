"""Build or check a deterministic, non-signing TEST console from a pinned signed commit."""

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

PREFIX = "qualification/test_fleet"
FILES = (".dockerignore", "Dockerfile", "README.md", "app.css", "app.js", "bundle.py",
         "compose.yaml", "fleet.py", "index.html", "operator_service.py", "pair.py",
         "restore_drill.py", "test_bundle.py", "test_console.mjs", "test_operator.py", "test_preview.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args],
                          check=True, capture_output=True).stdout


def verify(source, signer):
    require(re.fullmatch("[0-9a-f]{40}", source), "full Git commit required")
    require(re.fullmatch("[0-9A-F]{40}|[0-9A-F]{64}", signer), "full GPG fingerprint required")
    require(git("cat-file", "-t", source) == b"commit\n", "expected a direct commit")
    gpg = shutil.which("gpg")
    require(gpg, "GnuPG is required")
    result = subprocess.run([
        "git", "--no-replace-objects", "-c", "gpg.format=openpgp",
        "-c", f"gpg.program={gpg}", "-c", f"gpg.openpgp.program={gpg}",
        "verify-commit", "--raw", source,
    ], check=True, capture_output=True)
    records = [line.split() for line in result.stderr.splitlines() if line.startswith(b"[GNUPG:] ")]
    found = [row[2] for row in records if len(row) > 2 and row[1] == b"VALIDSIG"]
    forbidden = {b"EXPKEYSIG", b"EXPSIG", b"REVKEYSIG", b"ERRSIG", b"BADSIG", b"KEYREVOKED"}
    require(found == [signer.encode()] and not any(row[1] in forbidden for row in records),
            "source signature differs from the approved signer")


def package(source, signer):
    verify(source, signer)
    files = {}
    for name in FILES:
        path = f"{PREFIX}/{name}"
        record = git("ls-tree", "--full-tree", source, "--", path)
        require(re.fullmatch(rb"100644 blob [a-f0-9]{40}\t" + re.escape(path.encode()) + b"\n",
                             record), f"missing or non-regular source: {name}")
        files[name] = git("cat-file", "blob", f"{source}:{path}")
    proof = dict(schema="sovereign.test-console.v1", source=source, signer=signer,
                 tree=git("rev-parse", f"{source}^{{tree}}").strip().decode("ascii"),
                 sha256={name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
                 public_admission=False, signing=False, financial_activation=False)
    files["source.json"] = (json.dumps(proof, sort_keys=True, indent=2) + "\n").encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            entry.mode = 0o644
            archive.addfile(entry, io.BytesIO(data))
    return files, buf.getvalue()


def materialize(directory, files, archive):
    require(not directory.is_symlink(), "refusing a symlinked output")
    # Reuse an installation only when every packaged byte is identical. Never overwrite state.
    install = not directory.exists()
    if install:
        directory.mkdir(mode=0o700)
    for name, data in {**files, "TEST-console.tar": archive}.items():
        path = directory / name
        if install:
            with path.open("xb") as stream:
                stream.write(data)
        require(path.is_file() and not path.is_symlink() and path.read_bytes() == data,
                f"retained package mismatch: {name}")
    require(not (directory / "Dockerfile.dockerignore").exists(), "unexpected Docker override")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--signer", required=True, help="independently approved OpenPGP signing fingerprint")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", action="store_true", help="start only the two locked local consoles")
    parser.add_argument("--fr", action="store_true")
    options = parser.parse_args()
    files, archive = package(options.source, options.signer.upper())
    materialize(options.output, files, archive)
    print("TEST-console.tar SHA256", hashlib.sha256(archive).hexdigest(), flush=True)
    if options.start:
        subprocess.run([sys.executable, "-ISB", "fleet.py", "start", *(["--fr"] if options.fr else [])],
                       cwd=options.output, check=True)


if __name__ == "__main__":
    main()
