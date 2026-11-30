"""Package the exact committed source tree as a reproducible local artifact."""

import gzip
import hashlib
from pathlib import Path
import subprocess


def git(*args):
    return subprocess.check_output(("git", *args))


def main():
    if git("status", "--porcelain"):
        raise SystemExit("Commit or move workspace modifications before building the release artifact.")
    sha = git("rev-parse", "HEAD").decode().strip()
    folder = Path(".genesis/release")
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / f"CRYPTOGENESIS-GENESIS-{sha[:12]}.tar.gz"
    content = git("archive", "--format=tar", "--prefix=CRYPTOGENESIS-GENESIS/", sha)
    with archive.open("wb") as out:
        with gzip.GzipFile(fileobj=out, filename="", mtime=0) as zipped:
            zipped.write(content)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    manifest = archive.with_name(archive.name + ".sha256")
    manifest.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    print(f"Commit {sha}\n{archive}\n{manifest}")


if __name__ == "__main__":
    main()
