"""Create a commit-derived source bundle, runtime inventory, and checksums."""

import ctypes
import gzip
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import sqlite3
from subprocess import check_output
import tomllib

from .crypto import _sodium


def git(*arguments):
    return check_output(("git", *arguments))


def runtime_inventory(head):
    sodium = _sodium().sodium_version_string
    sodium.argtypes = []
    sodium.restype = ctypes.c_char_p
    versions = {
        "CPython": platform.python_version(),
        "OpenSSL CLI": check_output(("openssl", "version"), text=True).strip(),
        "libsodium": sodium().decode("ascii"),
        "SQLite": sqlite3.sqlite_version,
        "Git": git("--version").decode("ascii").strip(),
    }
    packages = []
    if shutil.which("dpkg-query"):
        columns = "${db:Status-Abbrev}\t${binary:Package}\t${Version}\t${Architecture}\n"
        output = check_output(("dpkg-query", "-W", "-f=" + columns), text=True)
        for entry in sorted(output.splitlines()):
            status, package, version, architecture = entry.split("\t")
            if status.startswith("ii"):
                packages.append({"package": package, "version": version, "architecture": architecture})
    return {
        "source_commit": head, "platform": platform.platform(),
        "direct_dependencies": versions, "installed_debian_packages": packages,
    }


def bom(head, name, version, inventory):
    components = [
        {"type": "library" if label in {"SQLite", "libsodium"} else "application",
         "name": label, "version": item, "bom-ref": f"runtime:{index}"}
        for index, (label, item) in enumerate(inventory["direct_dependencies"].items())
    ]
    return {
        "$schema": "https://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {
            "component": {"type": "application", "name": name, "version": version, "bom-ref": head},
            "properties": [
                {"name": "cryptogenesis:source-commit", "value": head},
                {"name": "cryptogenesis:inventory-scope", "value": "Direct runtime and qualification tools from the build host"},
            ],
        },
        "components": components,
        "dependencies": [{"ref": head, "dependsOn": [item["bom-ref"] for item in components]}],
    }


def write_report(path, document):
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main():
    if git("status", "--porcelain"):
        raise SystemExit("Build the source release from a clean commit checkout.")
    head = git("rev-parse", "HEAD").decode("ascii").strip()
    output = Path("dist")
    output.mkdir(exist_ok=True)
    archive = output / f"CRYPTOGENESIS-SOVEREIGN-{head[:12]}.tar.gz"
    content = git("archive", "--format=tar", "--prefix=CRYPTOGENESIS-SOVEREIGN/", head)
    with archive.open("wb") as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", compresslevel=9, mtime=0) as artifact:
            artifact.write(content)
    stem = f"CRYPTOGENESIS-SOVEREIGN-{head[:12]}"
    inventory = runtime_inventory(head)
    lock_path = output / f"{stem}.runtime-lock.json"
    bom_path = output / f"{stem}.bom.json"
    write_report(lock_path, inventory)
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    write_report(bom_path, bom(head, project["name"], project["version"], inventory))
    checksums = "".join(f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                        for path in (archive, lock_path, bom_path))
    (output / f"{stem}.sha256").write_text(checksums, encoding="ascii")
    print(archive)
    print(lock_path)
    print(bom_path)


if __name__ == "__main__":
    main()
