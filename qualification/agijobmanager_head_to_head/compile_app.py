"""Build the exact preregistered application and mock token, retaining compiler output."""
import argparse
import copy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "freeze.json").read_bytes())
PROFILES = {
    "contracts/AGIJobManager.sol": "source_sha256",
    "contracts/test/MockERC20.sol": "mock_source_sha256",
    "foundry.toml": "foundry_config_sha256",
    "package-lock.json": "package_lock_sha256",
}


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--modules", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    release = PLAN["app"]
    identity = subprocess.check_output(["git", "-C", args.app, "rev-parse", "HEAD"], text=True).strip()
    if identity != release["commit"]:
        raise SystemExit("wrong application revision")
    if hash_file(args.compiler) != release["compiler"]["linux_amd64_sha256"]:
        raise SystemExit("compiler digest mismatch")
    for path, pin in PROFILES.items():
        if hash_file(args.app / path) != release[pin]:
            raise SystemExit(f"released input changed: {path}")
    dep = "@openzeppelin/contracts"
    installed = json.loads((args.modules / dep / "package.json").read_bytes())
    release_lock = json.loads((args.app / "package-lock.json").read_bytes())["packages"]
    local_lock = json.loads((args.modules.parent / "package-lock.json").read_bytes())["packages"]
    key = f"node_modules/{dep}"
    if installed["version"] != release_lock[key]["version"] or local_lock[key]["integrity"] != release_lock[key]["integrity"]:
        raise SystemExit("unexpected OpenZeppelin package version or digest")

    settings = copy.deepcopy(release["compiler"]["settings"])
    settings["outputSelection"] = {
        "*": {"*": ["abi", "metadata", "evm.bytecode.object", "evm.bytecode.linkReferences",
                    "evm.deployedBytecode.object", "evm.deployedBytecode.immutableReferences",
                    "evm.deployedBytecode.linkReferences"]}
    }
    request = {"language": "Solidity", "settings": settings,
               "sources": {name: {"content": (args.app / name).read_text()}
                           for name in tuple(PROFILES)[:2]}}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "standard-input.json").write_text(json.dumps(request, sort_keys=True) + "\n")
    started = time.monotonic()
    shell = [args.compiler.resolve(), "--standard-json", "--base-path", args.app.resolve(),
             "--include-path", args.modules.resolve()]
    result = subprocess.run(shell, input=json.dumps(request), text=True, capture_output=True, check=True, timeout=240)
    (args.output / "standard-output.json").write_text(result.stdout)
    compiled = json.loads(result.stdout)
    errors = [entry["formattedMessage"] for entry in compiled.get("errors", []) if entry["severity"] == "error"]
    if errors:
        raise SystemExit("\n".join(errors))
    artifact = compiled["contracts"]["contracts/AGIJobManager.sol"]["AGIJobManager"]
    summary = {
        "app": identity, "compiler_sha256": hash_file(args.compiler),
        "input_sha256": hash_file(args.output / "standard-input.json"),
        "output_sha256": hash_file(args.output / "standard-output.json"),
        "runtime_template_bytes": len(artifact["evm"]["deployedBytecode"]["object"]) // 2,
        "creation_template_bytes": len(artifact["evm"]["bytecode"]["object"]) // 2,
        "creation_link_refs": artifact["evm"]["bytecode"]["linkReferences"],
        "runtime_link_refs": artifact["evm"]["deployedBytecode"]["linkReferences"],
        "immutable_refs": artifact["evm"]["deployedBytecode"]["immutableReferences"],
        "wall_seconds": time.monotonic() - started,
    }
    (args.output / "build.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
