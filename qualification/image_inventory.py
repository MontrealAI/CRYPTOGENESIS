"""Describe the installed contents of a rebuilt validator OCI image."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
import tarfile
from urllib.parse import quote


SODIUM_PACKAGE_VERSION = "1.0.18-1+deb13u1"
SODIUM_PACKAGE_SHA256 = "9ff9d97bb7ce3aee7f6e6ec3a785cdbe237454a7b9fd84728121bc4ef2bebebe"
SODIUM_BINARY_SHA256 = "85e2e494494f4f50c4b6d2b4ae90e885da1bfdefd52c4cc5767fd10abff62505"
SODIUM_URL = f"https://deb.debian.org/debian/pool/main/libs/libsodium/libsodium23_{SODIUM_PACKAGE_VERSION}_amd64.deb"
SODIUM_PATH = "/opt/node-runtime/libsodium.so.23.3.0"
REVISION_LABEL = "org.opencontainers.image.revision"
DPKG_FORMAT = r"${db:Status-Status}\t${Package}\t${Version}\t${Architecture}\n"
PROBE_SCRIPT = f"""
from hashlib import file_digest
import json
from pathlib import Path
import platform
import subprocess
import sys

def hash_file(path):
    with path.open('rb') as source:
        return file_digest(source, 'sha256').hexdigest()

python = Path(sys.executable).resolve(strict=True)
assert python.is_relative_to('/usr/local/bin') and platform.python_implementation() == 'CPython'
assert Path('/app/cryptogenesis/__init__.py').is_file()
debian = platform.freedesktop_os_release()
assert debian['ID'] == 'debian' and debian['VERSION_ID'] == '13'
packages = subprocess.run(
    ['/usr/bin/dpkg-query', '-W', '-f=' + {DPKG_FORMAT!r}],
    check=True, capture_output=True, text=True,
).stdout
print(json.dumps({{
    'dpkg': packages, 'python_version': platform.python_version(),
    'python_path': str(python), 'python_sha256': hash_file(python),
    'libsodium_sha256': hash_file(Path({SODIUM_PATH!r})),
}}))
"""


def bare_sha256(value):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("use an immutable sha256 Docker image ID or OCI descriptor")
    return value[7:]


def manifest_record(layout, name):
    member = layout.getmember(name)
    if not member.isfile() or not 0 < member.size <= 4 * 1024**2:
        raise ValueError("invalid OCI manifest member")
    with layout.extractfile(member) as source:
        return source.read()


def descriptor_record(layout, descriptor):
    digest = bare_sha256(descriptor["digest"])
    document = manifest_record(layout, f"blobs/sha256/{digest}")
    if len(document) != descriptor["size"] or sha256(document).hexdigest() != digest:
        raise ValueError("OCI descriptor does not match its manifest blob")
    return json.loads(document)


def archive_origin(path, image, revision):
    with path.open("rb") as source:
        archive_sha256 = file_digest(source, "sha256").hexdigest()
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r:gz") as layout:
            index = json.loads(manifest_record(layout, "index.json"))
            if index["schemaVersion"] != 2 or len(index["manifests"]) != 1:
                raise ValueError("expected one manifest in the rebuilt validator OCI archive")
            descriptor = index["manifests"][0]
            manifest = descriptor_record(layout, descriptor)
            config = descriptor_record(layout, manifest["config"])
    if (manifest["config"]["digest"] != image or config["os"] != "linux"
            or config["architecture"] != "amd64"
            or config["config"]["Labels"].get(REVISION_LABEL) != revision):
        raise ValueError("loaded image ID, linux/amd64 platform or revision differs from the rebuilt OCI archive")
    return archive_sha256, descriptor["digest"]


def debian_purl(name, version, architecture):
    return f"pkg:deb/debian/{name}@{quote(version, safe='')}?arch={architecture}&distro=debian-13"


def dpkg_components(database):
    components = []
    seen = set()
    for line in sorted(database.splitlines()):
        status, name, version, architecture = line.split("\t")
        if status != "installed":
            continue
        if (not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", name)
                or not re.fullmatch(r"[0-9A-Za-z.+:~\-]+", version)
                or not re.fullmatch(r"[a-z0-9-]+", architecture)
                or (name, architecture) in seen):
            raise ValueError("malformed or duplicate installed Debian package record")
        seen.add((name, architecture))
        entry = debian_purl(name, version, architecture)
        components.append({
            "type": "library", "name": name, "version": version, "purl": entry, "bom-ref": entry,
            "properties": [{"name": "cryptogenesis:source", "value": "dpkg-query installed status"}],
        })
    if not components:
        raise ValueError("image has no installed Debian package records")
    return components


def binary_hash(value):
    return [{"alg": "SHA-256", "content": bare_sha256(f"sha256:{value}")}]


def inventory(image, revision, archive_hash, manifest_digest, observed):
    python_path = observed["python_path"]
    python_version = observed["python_version"]
    if not re.fullmatch(r"/usr/local/bin/python[0-9.]+", python_path) or not re.fullmatch(r"\d+\.\d+\.\d+", python_version):
        raise ValueError("unexpected CPython installation identity")
    if observed["libsodium_sha256"] != SODIUM_BINARY_SHA256:
        raise ValueError("installed libsodium file differs from the pinned Debian payload")
    components = dpkg_components(observed["dpkg"])
    components.extend((
        {"type": "platform", "name": "CPython", "version": python_version,
         "bom-ref": "runtime:cpython-local", "purl": f"pkg:generic/cpython@{python_version}",
         "hashes": binary_hash(observed["python_sha256"]),
         "properties": [{"name": "cryptogenesis:binary-path", "value": python_path}]},
        {"type": "library", "name": "libsodium23", "version": SODIUM_PACKAGE_VERSION,
         "bom-ref": "runtime:external-libsodium", "purl": debian_purl("libsodium23", SODIUM_PACKAGE_VERSION, "amd64"),
         "hashes": binary_hash(observed["libsodium_sha256"]),
         "externalReferences": [{"type": "distribution", "url": SODIUM_URL,
                                 "hashes": binary_hash(SODIUM_PACKAGE_SHA256)}],
         "properties": [{"name": "cryptogenesis:binary-path", "value": SODIUM_PATH},
                        {"name": "cryptogenesis:source", "value": "Pinned Debian payload unpacked outside dpkg"}]},
        {"type": "application", "name": "CRYPTOGENESIS SOVEREIGN validator", "version": revision,
         "bom-ref": f"source:{revision}",
         "externalReferences": [{"type": "vcs", "url": f"https://github.com/MontrealAI/CRYPTOGENESIS/tree/{revision}"}],
         "properties": [{"name": "cryptogenesis:installed-path", "value": "/app/cryptogenesis"}]},
    ))
    return {
        "$schema": "https://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {
            "component": {"type": "container", "name": "CRYPTOGENESIS SOVEREIGN validator image",
                          "version": image, "bom-ref": image, "hashes": binary_hash(archive_hash)},
            "properties": [
                {"name": "cryptogenesis:archive-sha256", "value": archive_hash},
                {"name": "cryptogenesis:oci-manifest-digest", "value": manifest_digest},
                {"name": "cryptogenesis:source-commit", "value": revision},
                {"name": "cryptogenesis:inventory-scope",
                 "value": "Installed Debian packages and explicitly added runtime components in one linux/amd64 validator image"},
            ],
        },
        "components": components,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, help="local Docker image config ID (sha256:...)")
    parser.add_argument("--archive", required=True, type=Path, help="rebuilt OCI tar.gz")
    parser.add_argument("--revision", required=True, help="expected Git commit SHA-1")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        bare_sha256(args.image)
        if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
            raise ValueError("provide the full lowercase Git revision SHA-1")
        archive_hash, manifest_digest = archive_origin(args.archive, args.image, args.revision)
        probe = subprocess.run([
            "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
            "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=10001:10001",
            "--entrypoint=/usr/local/bin/python3", args.image, "-I", "-c", PROBE_SCRIPT,
        ], check=True, capture_output=True, text=True, timeout=60)
        report = inventory(args.image, args.revision, archive_hash, manifest_digest, json.loads(probe.stdout))
        with args.output.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, indent=2, sort_keys=True)
            destination.write("\n")
    except subprocess.CalledProcessError as exc:
        parser.exit(2, f"Validator image inventory probe exited {exc.returncode}: {exc.stderr.strip()[-2000:]}\n")
    except (KeyError, ValueError, OSError, tarfile.TarError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f"Validator image inventory: {exc}\n")


if __name__ == "__main__":
    main()
