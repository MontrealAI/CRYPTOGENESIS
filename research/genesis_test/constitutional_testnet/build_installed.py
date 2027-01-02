"""Reproduce the frozen RC9 TEST/stock artifacts from their exact Git source."""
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

# Independently verified canonical integration #423, run 52475524652.
# The installed RC9 distribution is historical, never a build of the current
# research successor. Preserve its complete archived source, not individual
# old files substituted into a newer package.
RC9_SOURCE = "57f4ff29c9b96f35ace6738464b591ad2e8c3b7c"
RC9_TREE = "d9d35a888a9ab0ca470a92eee74c771f6d75c256"
WHEEL_PINS = {
    False: "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa",
    True: "aaf5fb15362e7c1ef7ff0a4637cb7581a7639e736319f8e0d83846794ca1484c",
}


def wheel(destination, *, stock=False):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=REPO).decode().strip()

    if git("status", "--porcelain") or version("setuptools") != "84.2.1":
        raise ValueError("requires a clean checkout and setuptools 84.2.1")
    checkout = git("rev-parse", "HEAD")
    # Do not fetch during the builder. An offline caller must retain the
    # specific historical commit and tree independently before invocation.
    commit = RC9_SOURCE
    if git("rev-parse", commit + "^{commit}") != commit or git("rev-parse", commit + "^{tree}") != RC9_TREE:
        raise ValueError("frozen RC9 source/tree mismatch")
    print(f"RC9 source {commit}; invoking checkout {checkout} (not qualified by RC9)", file=sys.stderr)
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
        # Repository documentation evolves independently of the two retained
        # offline RC9 qualification artifacts. Both variants embed README.md
        # as wheel metadata, including the unmodified stock comparison.
        # Preserve the exact qualified metadata bytes for this builder only.
        (staging / "README.md").write_bytes(checked(
            HERE / "README.rc9-metadata.txt",
            "0b089f05fbbb35732075b5ac86bd31a936928904fb775edec785afaee0ea17eb"))
        if not stock:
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
    wheel_hash = sha256(artifact.read_bytes()).hexdigest()
    if wheel_hash != WHEEL_PINS[stock]:
        raise ValueError("rebuilt RC9 wheel differs from the immutable qualification pin")
    return dict(commit=commit, tree=RC9_TREE,
                profile="ordinary" if stock else "constitutional-TEST-only", authority="NONE",
                file=artifact.name, bytes=artifact.stat().st_size,
                sha256=wheel_hash, epoch=env["SOURCE_DATE_EPOCH"],
                python=sys.version, setuptools=version("setuptools"), pip=version("pip"))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--stock", action="store_true", help="retain ordinary v3 ledger rules")
    args = parser.parse_args()
    print(json.dumps(wheel(args.destination, stock=args.stock), sort_keys=True))
