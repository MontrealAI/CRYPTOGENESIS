"""Install an already authenticated Windows wallet package for the current user."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
from shutil import copyfile, copyfileobj
from subprocess import run
import sys
from tempfile import TemporaryDirectory


BUNDLE = Path(__file__).resolve().parent
sys.path.insert(0, str(BUNDLE / "wallet"))

from cryptogenesis import _winfile


def identity(source):
    manifest = json.loads((source / "install.json").read_bytes())
    if (type(manifest) is not dict or set(manifest) != {"schema", "source_commit", "files"}
            or manifest["schema"] != "cryptogenesis.wallet.windows-install.v1"
            or not re.fullmatch(r"[a-f0-9]{40}", manifest["source_commit"])
            or type(manifest["files"]) is not dict):
        raise ValueError("invalid Windows wallet installation manifest")
    return manifest


def install_to(source, target, manifest):
    for name, digest in manifest["files"].items():
        if (not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*", name)
                or os.path.isreserved(name) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise ValueError("invalid installation file entry")
        reader = _winfile.regular_fd(source / name)
        with os.fdopen(reader, "rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("installation file differs from the authenticated package manifest")
            if source != target:
                stream.seek(0)
                folder = target / name
                folder.parent.mkdir(parents=True, exist_ok=True)
                with folder.open("xb") as output:
                    copyfileobj(stream, output)
                    output.flush()
                    os.fsync(output.fileno())


def shortcut(destination):
    system = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    script = r"""
$ErrorActionPreference = 'Stop'
$directory = Join-Path ([Environment]::GetFolderPath('Programs')) 'SOVEREIGN Wallet'
[void](New-Item -ItemType Directory -Path $directory -Force)
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $directory 'SOVEREIGN Wallet.lnk'))
$link.TargetPath = Join-Path $env:SOVEREIGN_SHORTCUT_ROOT 'python\pythonw.exe'
$link.Arguments = '-IB "' + (Join-Path $env:SOVEREIGN_SHORTCUT_ROOT 'launch.py') + '" --launch'
$link.WorkingDirectory = $env:SOVEREIGN_SHORTCUT_ROOT
$link.Save()
"""
    run((str(system / "System32/WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile",
         "-NonInteractive", "-Command", script), check=True,
        env={**os.environ, "SOVEREIGN_SHORTCUT_ROOT": str(destination)})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path(os.environ["LOCALAPPDATA"]) / "SovereignWalletSoftware")
    parser.add_argument("--no-shortcut", action="store_true", help="install in an isolated qualification environment")
    args = parser.parse_args()
    try:
        manifest = identity(BUNDLE)
        root = _winfile.private_directory(args.destination)
        releases = _winfile.private_directory(root / "releases")
        target = releases / manifest["source_commit"]
        if target.exists():
            _winfile.private_directory(target, create=False)
            if identity(target) != manifest:
                raise ValueError("the retained installation identifies different bytes")
            install_to(target, target, manifest)
        else:
            with TemporaryDirectory(dir=releases, prefix="prepare-") as pending:
                staged = Path(pending) / "release"
                staged.mkdir(mode=0o700)
                install_to(BUNDLE, staged, manifest)
                copyfile(BUNDLE / "install.json", staged / "install.json")
                _winfile.publish(staged, target, replace=False)
        if not args.no_shortcut:
            shortcut(target)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(str(target))


if __name__ == "__main__":
    main()
