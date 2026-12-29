"""Build the separately named TEST distribution entirely offline from clean Git."""
from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory, TemporaryFile

from build_authority import build, checked
from build_replay import OUTPUTS, PATCH, READER, HERE, REPO


def wheel(destination, *, stock=False):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=REPO).decode().strip()

    if git("status", "--porcelain") or version("setuptools") != "84.2.1":
        raise ValueError("requires a clean checkout and setuptools 84.2.1")
    commit = git("rev-parse", "HEAD")
    destination = destination.absolute()
    destination.mkdir(mode=0o700)
    env = dict(os.environ, SOURCE_DATE_EPOCH="1704067200", PYTHONHASHSEED="0",
               PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INDEX="1")
    with TemporaryDirectory() as tmp, TemporaryFile() as out:
        staging = Path(tmp)
        subprocess.run(["git", "--no-replace-objects", "archive", commit, "cryptogenesis",
                        "qualification", "sovereign_compute", "docs/WALLET-LICENCE.md",
                        "setup.py", "distribution/cryptogenesis", "README.md", "pyproject.toml"], cwd=REPO, stdout=out, check=True)
        out.seek(0)
        with tarfile.open(fileobj=out, mode="r:") as tar:
            tar.extractall(staging, filter="data")
        checked(staging/"qualification/native_archive.py", READER)
        if not stock:
            # Public repository documentation evolves independently of the
            # retained RC9 TEST product. Its wheel embeds README.md as package
            # metadata; preserve the exact metadata bytes from the qualified
            # predecessor, rather than changing the authenticated wheel digest.
            # This does not affect the ordinary/stock distribution.
            (staging / "README.md").write_bytes(checked(
                HERE / "README.rc9-metadata.txt",
                "0b089f05fbbb35732075b5ac86bd31a936928904fb775edec785afaee0ea17eb"))
            build(staging, installed=True)
            subprocess.run(["git", "apply", "--no-index", "-"], cwd=staging, check=True,
                           input=checked(HERE/"native/evolution.patch", PATCH))
            installed_outputs = {**OUTPUTS, "ledger.py": "11093af99b3102d2c76adba677e6bc472e4f9247a8d4f014172c0f84b8966bc2"}
            for name, pin in installed_outputs.items():
                checked(staging/"cryptogenesis"/name, pin)
            outbox = HERE.parent/"rc5_outbox_review"
            with (staging/"cryptogenesis/wallet_outbox.py").open("xb") as target:
                target.write(checked(outbox/"guard.py", "fe082bf6e4748e9e3528c7e07bf110271906dff27e70dc829a1f6aafc78cb095"))
            # The wheel preserves package-data modes. Keep the two patched web
            # assets private under either caller mask in this disposable archive.
            subprocess.run(["git", "apply", "--no-index", "-"], cwd=staging, check=True,
                           umask=0o077 if os.name == "posix" else -1,
                           input=checked(outbox/"wallet.patch", "d8ad7f7948130abf517c63859a23586e0c767e5ba5ef9842a85dec7b2f544a57"))
            project = staging/"pyproject.toml"
            original = 'name = "cryptogenesis-omega"\nversion = "3.3.3"'
            renamed = 'name = "cryptogenesis-omega-constitutional-test"\nversion = "8.8.8rc9"'
            body = project.read_text(encoding="utf-8")
            if body.count(original) != 1:
                raise ValueError("unexpected base distribution")
            project.write_text(body.replace(original, renamed), encoding="utf-8", newline="\n")
        # pip records generated file modes inside the wheel. Normalize only
        # this child, inside private temporary and destination directories.
        subprocess.run([sys.executable, "-I", "-m", "pip", "wheel", "--no-build-isolation",
                        "--no-cache-dir", "--no-index", "--no-deps", "-q", "-w", str(destination), "."],
                       cwd=staging, check=True, env=env, umask=0o022 if os.name == "posix" else -1)
    artifact, = destination.glob("*.whl")
    artifact.chmod(0o600)
    return dict(commit=commit, tree=git("rev-parse", commit+"^{tree}"),
                profile="ordinary" if stock else "constitutional-TEST-only", authority="NONE",
                file=artifact.name, bytes=artifact.stat().st_size,
                sha256=sha256(artifact.read_bytes()).hexdigest(), epoch=env["SOURCE_DATE_EPOCH"],
                python=sys.version, setuptools=version("setuptools"), pip=version("pip"))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--stock", action="store_true", help="retain ordinary v3 ledger rules")
    args = parser.parse_args()
    print(json.dumps(wheel(args.destination, stock=args.stock), sort_keys=True))
