"""Inventory direct CHAINID uses in two pinned Solidity compilation units."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "agijobmanager_head_to_head" / "freeze.json"
MANAGER = "contracts/AGIJobManager.sol"
TIMELOCK = "@openzeppelin/contracts/governance/TimelockController.sol"


def exact_sha(raw):
    return sha256(raw).hexdigest()


def inventory(asts):
    matches = []

    def walk(value, path, contract=None, function=None, control=False):
        if isinstance(value, list):
            for node in value:
                walk(node, path, contract, function, control)
            return
        if not isinstance(value, dict):
            return
        kind = value.get("nodeType")
        if kind == "ContractDefinition":
            contract = value["name"]
        if kind == "FunctionDefinition" or kind == "ModifierDefinition":
            function = value.get("kind") or "modifier"
            if function == "function":
                function = value["name"]
        built_in = (kind == "MemberAccess" and value.get("memberName") == "chainid"
                    and value.get("expression", {}).get("name") == "block")
        assembly = kind == "YulFunctionCall" and str(value.get("functionName", {}).get("name", "")).lower() == "chainid"
        if built_in or assembly:
            matches.append({
                "path": path, "source_range": value["src"], "contract": contract, "function": function,
                "form": "assembly-chainid" if assembly else "block.chainid",
                "in_condition": control,
            })
        call_name = value.get("expression", {}).get("name") if kind == "FunctionCall" else None
        for key, child in value.items():
            condition = (kind in ("IfStatement", "Conditional", "WhileStatement", "DoWhileStatement", "ForStatement")
                         and key == "condition") or (call_name in ("require", "assert") and key == "arguments")
            walk(child, path, contract, function, control or condition)

    for name, ast in sorted(asts.items()):
        walk(ast, name)
    return matches


def probe(compiler, app, modules, name, config):
    source = app / name if name == MANAGER else modules / name
    original = source.read_bytes()
    settings = {**config, "outputSelection": {"*": {"": ["ast"]}}}
    document = {"language": "Solidity", "settings": settings, "sources": {name: {"content": original.decode("utf-8")}}}
    result = subprocess.run(
        [str(compiler.resolve()), "--standard-json", "--base-path", str(app.resolve()), "--include-path", str(modules.resolve())],
        input=json.dumps(document), capture_output=True, text=True, timeout=120, check=True,
    )
    output = json.loads(result.stdout)
    for error in output.get("errors", []):
        if error["severity"] == "error":
            raise ValueError(error["formattedMessage"])
    asts = {source_name: row["ast"] for source_name, row in output["sources"].items()}
    matches = inventory(asts)
    state = "DIRECT_CONSTRUCTOR_CONDITION" if any(
        row["function"] == "constructor" and row["in_condition"] for row in matches
    ) else "NO_DIRECT_CONSTRUCTOR_CONDITION_OBSERVED"
    return {"entry": name, "source_sha256": exact_sha(original), "source_units_read": len(asts),
            "result": state, "references": matches}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--modules", type=Path, required=True)
    args = parser.parse_args()
    release = json.loads(PLAN.read_bytes())["app"]
    identity = subprocess.check_output(["git", "-C", args.app, "rev-parse", "HEAD"], text=True).strip()
    if identity != release["commit"] or exact_sha((args.app / MANAGER).read_bytes()) != release["source_sha256"]:
        parser.error("wrong immutable application revision or source bytes")
    dep = args.modules / "@openzeppelin/contracts"
    installed = json.loads((dep / "package.json").read_bytes())
    lock = json.loads((args.modules.parent / "package-lock.json").read_bytes())["packages"]
    release_lock = json.loads((args.app / "package-lock.json").read_bytes())["packages"]
    key = "node_modules/@openzeppelin/contracts"
    if installed["version"] != release_lock[key]["version"] or lock[key]["integrity"] != release_lock[key]["integrity"]:
        parser.error("unexpected OpenZeppelin package revision or integrity")
    compiler_hash = exact_sha(args.compiler.read_bytes())
    if compiler_hash != release["compiler"]["linux_amd64_sha256"]:
        parser.error("wrong compiler")
    config = release["compiler"]["settings"]
    result = {
        "schema": "sovereign.chain-identity-ast-inventory/v1",
        "app_release": identity, "compiler_sha256": compiler_hash,
        "openzeppelin_release": installed["version"],
        "openzeppelin_lock_integrity": lock[key]["integrity"],
        "applications": [probe(args.compiler, args.app, args.modules, name, config) for name in (MANAGER, TIMELOCK)],
        "scope": ("Inventory of direct Solidity and inline assembly CHAINID references in emitted source units. "
                  "Indirect calls, constructor dependency closures, bytecode effects and portability are unqualified."),
    }
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
