"""Compare the frozen documentation to an exact prospective merge; grant no authority."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import subprocess


CANONICAL = "c4b9bc20eb512938558f92bdaea3064f256c12fe"
FROZEN = "f6c79bd38550122237c141825bae89f77d2e5c03"
SHA = re.compile(r"[0-9a-f]{40}\Z")
DIRECTORIES = ("docs/", "explorer/", "examples/", "portable/",
               "evidence/", "tests/fixtures/historical/", "qualification/stellar_genesis/",
               "qualification/validation_intelligence/studio/",
               "qualification/discovery_transcendence/studio/")
EXTENSIONS = {".md", ".rst", ".adoc", ".txt", ".html", ".htm", ".css",
              ".pdf", ".docx", ".pptx", ".odt", ".markdown", ".ipynb"}
GENERATORS = frozenset({
    "scripts/public_gateway.py", "scripts/public_edition.py",
    "scripts/stage_public_explorer.py", "scripts/verify_worldwide_docs.py",
    "scripts/verify_explorer_snapshot.py", "scripts/verify_published_explorer.py",
    "scripts/worldwide_source_links.py", "scripts/build_operator_field_guide.py",
    "scripts/qualify_worldwide_kit.py", "scripts/verify_operator_release.py",
    "scripts/build_worldwide_docs.py", "wallet-adapters/browser/relay.mjs",
    "qualification/stellar_genesis/model.py", "qualification/stellar_genesis/verify_model.py",
    "qualification/tokenogenesis/studio.py", "qualification/tokenogenesis/productive_cli.py",
})
RECEIPTS = {
    "browser-bound-test.json": "c33837016905a843e019977c255bf2a5006ec470",
    "browser-portable-test.json": "a87b7145c0bc0a817a90b10faf62c43b570ca673",
    "dynamic-roster-local.json": "84618c30b7bc767f1696e15a846544b28177e1fe",
    "legacy-workstation-guard.json": "63747b8ca319689037cdf06cf79719b381923865",
    "original-domain-refusal.json": "c2dbf4522af1cc1036e85ac977c35bf56cf8af83",
    "scale25-adverse-prefix-keyless.json": "745ac40d9b512b82fba56d300cd9c1176d4ce027",
    "scale25-keyless.json": "67a5237485a238ef00eaba9d7692661e4f838ebc",
    "scale25-mtls-test.json": "e22979b5d637555a452942c2619a2c9866758825",
    "scale49-keyless.json": "8ba49601f23a732eae766f6a7073fe2b8552db5a",
    "scale49-test.json": "f8ea415c06f5415cacb27de68bd8fdb010dc42ae",
    "v1-compatibility.json": "64fa7a84f4d99272c3fe14e197bcdd5dff02c0a7",
}
EXCEPTIONS = {f"docs/evidence/genesis-transcendence/{name}": obj for name, obj in RECEIPTS.items()}
# The verifier retrieves the codec already pinned by the archived guide.
EXCEPTIONS["scripts/verify_worldwide_docs.py"] = "182a86cb4535c52fd322a302915a529d6d44596d"


def frozen_path(path):
    name = PurePosixPath(path)
    return (path.startswith(DIRECTORIES) or name.suffix.lower() in EXTENSIONS
            or "examples" in name.parts
            or name.name.lower().split(".", 1)[0] in {"readme", "changelog", "security", "contributing"}
            or path in GENERATORS)


class Git:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def run(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args])

    def commit(self, sha):
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ValueError("an exact full Git commit is required")
        if self.run("cat-file", "-t", sha).strip() != b"commit":
            raise ValueError("expected a Git commit")
        header = self.run("cat-file", "commit", sha).split(b"\n\n", 1)[0].splitlines()
        tree = next(line[5:].decode("ascii") for line in header if line.startswith(b"tree "))
        parents = [line[7:].decode("ascii") for line in header if line.startswith(b"parent ")]
        return {"commit": sha, "tree": tree, "parents": parents}

    def inventory(self, sha):
        result = {}
        for row in self.run("ls-tree", "-r", "-z", "--full-tree", sha).split(b"\0"):
            if not row:
                continue
            meta, name = row.split(b"\t", 1)
            path = name.decode("utf-8", "surrogateescape")
            if frozen_path(path):
                mode, kind, blob = meta.decode("ascii").split(" ")
                result[path] = {"mode": mode, "kind": kind, "object": blob}
        return result


def difference(old, new):
    return [{"path": path, "change": "added" if path not in old else "deleted" if path not in new else "modified",
             "baseline": old.get(path), "candidate": new.get(path)}
            for path in sorted(set(old) | set(new)) if old.get(path) != new.get(path)]


def rendered_inventory(directory):
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError("use a regular, freshly staged site directory")
    result = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            raise ValueError("staged site contains a link or special input")
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = sha256(path.read_bytes()).hexdigest()
    if not result:
        raise ValueError("staged site directory is empty")
    return result


def rendered_comparison(before, after):
    original, prospective = rendered_inventory(before), rendered_inventory(after)

    def commitment(inventory):
        return sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    changes = difference(original, prospective)
    return {"baseline_files": len(original), "candidate_files": len(prospective), "changes": changes,
            "baseline_sha256": commitment(original), "candidate_sha256": commitment(prospective),
            "zero_drift": not changes}


def review(root, *, candidate, base, head, canonical=CANONICAL, frozen=FROZEN, before=None, after=None):
    git = Git(root)
    origin, freeze, merge = (git.commit(value) for value in (canonical, frozen, candidate))
    for value in (base, head):
        if not isinstance(value, str) or not SHA.fullmatch(value):
            raise ValueError("exact prospective merge parents are required")
    if merge["parents"] != [base, head]:
        raise ValueError("candidate is not the prospective merge of the selected base and head")
    old, retained, current = (git.inventory(value) for value in (canonical, frozen, candidate))
    if not old or not retained:
        raise ValueError("the specification inventories cannot be empty")
    earlier = difference(old, retained)
    drift = difference(retained, current)
    exceptions = EXCEPTIONS if canonical == CANONICAL else {}
    expected = dict(old)
    for path, blob in exceptions.items():
        expected[path] = {"mode": "100644", "kind": "blob", "object": blob}
    canonical_drift = difference(expected, current)
    rendered = rendered_comparison(before, after) if before is not None and after is not None else None
    return {"schema": "sovereign.frozen-specification-review.v1",
            "scope": "Tracked documentation, examples, public inputs and generated Explorer paths and bytes",
            "canonical_pre_integration": origin, "pre_freeze_snapshot": freeze,
            "prospective_merge": merge, "base": base, "head": head,
            "path_counts": {"canonical": len(old), "frozen": len(retained), "candidate": len(current)},
            "pre_freeze_differences_requiring_disposition": earlier,
            "post_freeze_drift": drift, "post_freeze_zero_drift": not drift,
            "preserved_qualification_and_verifier_inputs": exceptions,
            "canonical_drift": canonical_drift, "tracked_specification_zero_drift": not canonical_drift,
            "rendered_site": rendered, "zero_drift": not canonical_drift and rendered is not None and rendered["zero_drift"],
            "independent_baseline_accepted": False, "independent_review_accepted": False,
            "merge_authorized": False, "publication_authorized": False,
            "financial_activation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    args = parser.parse_args()
    result = review(args.repo, candidate=args.candidate, base=args.base, head=args.head, before=args.before, after=args.after)
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["zero_drift"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
