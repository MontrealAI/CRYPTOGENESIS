"""Create a commit-derived GENESIS source bundle and its SHA-256 digest."""

import gzip
from hashlib import sha256
from pathlib import Path
from subprocess import check_output


def git(*arguments):
    return check_output(("git", *arguments))


def main():
    if git("status", "--porcelain"):
        raise SystemExit("Build the source release from a clean commit checkout.")
    head = git("rev-parse", "HEAD").decode("ascii").strip()
    output = Path("dist")
    output.mkdir(exist_ok=True)
    archive = output / f"CRYPTOGENESIS-GENESIS-{head[:12]}.tar.gz"
    content = git("archive", "--format=tar", "--prefix=CRYPTOGENESIS-GENESIS/", head)
    with archive.open("wb") as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", compresslevel=9, mtime=0) as artifact:
            artifact.write(content)
    bundle = archive.read_bytes()
    archive.with_suffix(".gz.sha256").write_text(f"{sha256(bundle).hexdigest()}  {archive.name}\n")
    print(archive)


if __name__ == "__main__":
    main()
