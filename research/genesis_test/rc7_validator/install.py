"""Install the independently verified Linux TEST zipapp into a new private directory."""
import argparse
from hashlib import sha256, file_digest
import shutil
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

WHEEL = "cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl"


def need(value, reason):
    if not value:
        raise ValueError("HOLD · " + reason)


def install():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--qualify", action="store_true", help="run the disposable five-peer handover after install")
    args = parser.parse_args()
    os.umask(0o077)
    target = args.destination
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize,
         "python3 -ISB PACKAGE.pyz DESTINATION")
    need(os.geteuid() and sys.version_info[:2] == (3, 12) and sys.implementation.name == "cpython"
         and os.uname().sysname == "Linux" and os.uname().machine == "x86_64", "use non-root Linux x86-64 CPython 3.12")
    need(target.is_absolute() and target.resolve() == target and not os.path.lexists(target)
         and target.parent.is_dir(), "fresh absolute destination")
    with ZipFile(sys.argv[0]) as kit, TemporaryDirectory(dir=target.parent) as scratch:
        root = Path(scratch)
        manifest = json.loads(kit.read("inputs.json"))
        need(sorted(kit.namelist()) == sorted([*manifest, "inputs.json"]), "unexpected content")
        inventory = {}

        def write(name, data):
            path = root / name
            need(path.resolve().is_relative_to(root) and path.resolve() == path, "path")
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(data)
            inventory[name] = sha256(data).hexdigest()

        for name, digest in manifest.items():
            data = kit.read(name)
            need(sha256(data).hexdigest() == digest, name)
            if name == WHEEL:
                need(digest == "7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b", "TEST wheel")
                with ZipFile(BytesIO(data)) as wheel:
                    for member in wheel.namelist():
                        write("runtime/" + member, wheel.read(member))
            elif name == "kubo.tar.gz":
                need(digest == "94b3199660350530438be8bebf51e1e995d0bfae57184294c2f35b9a128378ca", "Kubo release")
                with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as release:
                    for member in ("ipfs", "LICENSE", "LICENSE-MIT", "LICENSE-APACHE"):
                        label = member if member == "ipfs" else "kubo-" + member
                        with release.extractfile("kubo/" + member) as src, (root / label).open("xb") as out:
                            shutil.copyfileobj(src, out, 1 << 20)
                        with (root / label).open("rb") as src:
                            inventory[label] = file_digest(src, "sha256").hexdigest()
                need(inventory["ipfs"] == "1cdd3f5b915bdef2682aae49a14a15ee042c758d57b4d291758f269888c37941",
                     "Kubo executable")
                (root/"ipfs").chmod(0o700)
            elif name != "__main__.py":
                write(name, data)
        write("inputs.json", kit.read("inputs.json"))
        (root/"inventory.json").write_text(json.dumps(inventory, sort_keys=True))
        target.mkdir(mode=0o700)
        root.rename(target)
        # The validated destination and interpreter must survive removal of the installer.
    command = [sys.executable, "-ISB", target/"node.py"]
    subprocess.run([*command, "doctor"], timeout=60, check=True)
    if args.qualify:
        subprocess.run([*command, "qualify"], timeout=720, check=True)


if __name__ == "__main__":
    install()
