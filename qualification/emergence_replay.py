"""Check the identities, axiom output and two kernel receipts of a full lattice replay."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from qualification.frontier_math_scope import AXIOMS, CONFIGS, UPSTREAM, git


def read_config(repository, part):
    return json.loads(git(repository, "cat-file", "blob", f"{UPSTREAM}:lattices/comparator-{part}.json"))


def inventory(repository):
    result = {}
    for part, (_, count) in CONFIGS.items():
        config = read_config(repository, part)
        names = config["theorem_names"]
        if len(names) != count or len(set(names)) != count:
            raise ValueError(f"invalid {part} selection")
        result[part] = names
    if len({name for names in result.values() for name in names}) != 385:
        raise ValueError("overlapping or incomplete configuration coverage")
    return result


def check_build(log):
    for line in log.read_text().splitlines():
        if re.search(r"declaration uses [`'‘]sorry[`'’]", line) and not re.search(
            r"(?:^|[ /])Challenge(?:/[^ :]*)?\.lean:", line
        ):
            raise ValueError(f"placeholder outside reviewed challenge modules: {line}")


def check_axioms(repository, log):
    expected = {name for names in inventory(repository).values() for name in names}
    records = {}
    text = log.read_text().strip()
    pattern = re.compile(
        r"'([^'\s]+)' (?:depends on axioms:\s*\[([^\]]*)\]|does not depend on any axioms)"
    )
    index = 0
    for match in pattern.finditer(text):
        if text[index:match.start()].strip():
            raise ValueError("unexpected text among Lean axiom reports")
        name = match[1]
        axioms = [item.strip() for item in (match[2] or "").split(",") if item.strip()]
        if name in records or not set(axioms) <= AXIOMS:
            raise ValueError(f"duplicate theorem or unexpected axiom at {name}")
        records[name] = axioms
        index = match.end()
    if text[index:].strip() or set(records) != expected:
        raise ValueError(f"axiom output differs from the 385 named targets ({len(records)} parsed)")
    return records


def check_kernels(repository, part, directory):
    config = read_config(repository, part)
    checked = json.loads((directory / f"comparator-{part}.json").read_text())
    if checked != config or checked.get("enable_nanoda") is not True or set(checked["permitted_axioms"]) != AXIOMS:
        raise ValueError("executed comparator configuration differs from the reviewed configuration")
    data = (directory / f"comparator-{part}.log").read_bytes()
    messages = data.decode().splitlines()
    required = ["nanoda kernel accepts the solution", "Lean default kernel accepts the solution", "Your solution is okay!"]
    if any(messages.count(message) != 1 for message in required):
        raise ValueError("missing or duplicate compiler/checker acceptance receipts")
    if [messages.index(message) for message in required] != sorted(messages.index(message) for message in required):
        raise ValueError("checker acceptance messages do not follow the pinned comparator sequence")
    return {"part": part, "selected": len(config["theorem_names"]), "messages": required,
            "comparator_log_sha256": sha256(data).hexdigest()}


def main():
    parser = ArgumentParser(description=__doc__)
    ops = parser.add_subparsers(dest="op", required=True)
    ops.add_parser("inventory").add_argument("repository", type=Path)
    ops.add_parser("build").add_argument("log", type=Path)
    axioms = ops.add_parser("axioms")
    axioms.add_argument("repository", type=Path)
    axioms.add_argument("log", type=Path)
    kernels = ops.add_parser("kernels")
    kernels.add_argument("repository", type=Path)
    kernels.add_argument("part", choices=CONFIGS)
    kernels.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.op == "inventory":
        result = inventory(args.repository)
    elif args.op == "build":
        check_build(args.log)
        return
    elif args.op == "axioms":
        result = check_axioms(args.repository, args.log)
    else:
        result = check_kernels(args.repository, args.part, args.directory)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
