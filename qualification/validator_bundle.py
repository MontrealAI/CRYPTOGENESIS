"""Stage a portable Linux native validator from the pinned desktop runtime inputs."""

from argparse import ArgumentParser
import json
from pathlib import Path
import re
from subprocess import check_output
from tempfile import TemporaryDirectory

from qualification.wallet_desktop import _add_runtime, _extract_zip, _pins, _sha256
from scripts.stellar_domain_source_profile import profile


def stage(repository, source, wheel, cache, native, output):
    if not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("select the exact validator source commit")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".sovereign-validator-", dir=output.parent) as temporary:
        bundle = Path(temporary) / "bundle"
        licenses = bundle / "licenses"
        licenses.mkdir(parents=True)
        _add_runtime("linux-amd64", bundle, bundle / "native", cache, native, licenses)
        _extract_zip(wheel, bundle / "protocol")
        installed = profile(repository, source, wheel=wheel, installed_root=bundle / "protocol")
        for relative, name in (("deploy/wallet-desktop-launcher.sh", "sovereign-validator"),
                               ("deploy/validator-bundle-launch.py", "launch.py"),
                               ("docs/SOVEREIGN-VALIDATOR-PORTABLE.md", "README.md")):
            value = check_output(["git", "-C", str(repository), "show", f"{source}:{relative}"])
            (bundle / name).write_bytes(value)
        (bundle / "sovereign-validator").chmod(0o755)
        metadata = {
            "source": source, "tree": installed["tree"], "protocol_files_sha256": installed["files_sha256"],
            "wheel_sha256": _sha256(wheel), "target": "linux-amd64", "runtime_inputs": _pins("linux-amd64"),
            "libraries": {p.name: _sha256(p) for p in sorted((bundle / "native").iterdir())},
        }
        (bundle / "validator-bundle.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
        bundle.rename(output)
    return metadata


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    for argument in ("wheel", "cache", "native", "output"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    print(json.dumps(stage(repository, args.source, args.wheel, args.cache, args.native, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
