"""Reproduce the isolated native TEST observer and optional evolution exercise."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import tarfile
from tempfile import TemporaryFile

from build_authority import build, checked

STOCK = "f7cd5edd2b927041df41a9d539f809f12424e3ea"
PATCH = "cb2c6e9e3e271e7a2324dcb12c71087d46ecd96c493d6a9214be374e07cde6f2"
READER = "c3c2fbad9d1d9719f1091cac8b3272d7f917f51895783d6a36460c31c4ad2f3d"
OUTPUTS = {
    "constitutional_test.py": "9163a1855015388fbc93fefefd8578fa74f3c892f506774a75fce4fd0d74ee15",
    "founder_authority.py": "f2fd2a4881f1531c1193be5b68c563e4b5e9927f6a3c576c99617e2e8c4dd242",
    "ledger.py": "aab13541a879e71c44d9c22bb785544bae8d549f1e2a3f29c65599ce20a8f1ea",
}
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def construct(destination):
    destination = destination.absolute()
    destination.mkdir(mode=0o700)
    # Use original Git objects for the baseline. Only the new reader comes from this checkout.
    with TemporaryFile() as archive:
        subprocess.run(["git", "--no-replace-objects", "archive", STOCK, "cryptogenesis",
                        "qualification", "sovereign_compute", "docs/dynasty-charter.md"],
                       cwd=REPO, stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive, mode="r:") as tar:
            tar.extractall(destination, filter="data")
    build(destination)
    patch = checked(HERE/"native/evolution.patch", PATCH)
    subprocess.run(["git", "apply", "--no-index", "-"], input=patch, cwd=destination, check=True)
    for name, pin in OUTPUTS.items():
        checked(destination/"cryptogenesis"/name, pin)
    reader = destination/"qualification/native_archive.py"
    with reader.open("xb") as out:
        out.write(checked(REPO/"qualification/native_archive.py", READER))
    files = {p.relative_to(destination).as_posix(): sha256(p.read_bytes()).hexdigest()
             for p in sorted(destination.rglob("*")) if p.is_file()}
    manifest = json.dumps(dict(stock=STOCK, files=files, authorization="NONE"),
                          sort_keys=True, separators=(",", ":")).encode()+b"\n"
    with (destination/"manifest.json").open("xb") as out:
        out.write(manifest)
    return sha256(manifest).hexdigest()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -B build_replay.py NEW_DIRECTORY")
    print(construct(Path(sys.argv[1])))
