"""Compare the frozen documentation to an exact prospective merge; grant no authority."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess


CANONICAL = "c4b9bc20eb512938558f92bdaea3064f256c12fe"
FROZEN = "f6c79bd38550122237c141825bae89f77d2e5c03"
SHA = re.compile(r"[0-9a-f]{40}\Z")
DIRECTORIES = ("docs/", "explorer/", "examples/", "portable/",
               "qualification/validation_intelligence/studio/",
               "qualification/discovery_transcendence/studio/")
EXTENSIONS = {".md", ".rst", ".adoc", ".txt", ".html", ".htm", ".css",
              ".pdf", ".docx", ".pptx", ".odt"}
GENERATORS = frozenset({
    "scripts/public_gateway.py", "scripts/public_edition.py",
    "scripts/stage_public_explorer.py", "scripts/verify_worldwide_docs.py",
    "scripts/verify_explorer_snapshot.py", "scripts/verify_published_explorer.py",
    "scripts/worldwide_source_links.py", "scripts/build_operator_field_guide.py",
    "scripts/qualify_worldwide_kit.py", "scripts/verify_operator_release.py",
    "qualification/stellar_genesis/model.py", "qualification/stellar_genesis/verify_model.py",
    "qualification/tokenogenesis/studio.py", "qualification/tokenogenesis/productive_cli.py",
})


def frozen_path(path):
    name = PurePosixPath(path)
    return (path.startswith(DIRECTORIES) or name.suffix.lower() in EXTENSIONS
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


def review(root, *, candidate, base, head, canonical=CANONICAL, frozen=FROZEN):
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
    return {"schema": "sovereign.frozen-specification-review.v1",
            "scope": "Git documentation paths, static site inputs and named generators; not a semantic review of every application string",
            "canonical_pre_integration": origin, "pre_freeze_snapshot": freeze,
            "prospective_merge": merge, "base": base, "head": head,
            "path_counts": {"canonical": len(old), "frozen": len(retained), "candidate": len(current)},
            "pre_freeze_differences_requiring_disposition": earlier,
            "post_freeze_drift": drift, "post_freeze_zero_drift": not drift,
            "independent_baseline_accepted": False, "independent_review_accepted": False,
            "merge_authorized": False, "publication_authorized": False,
            "financial_activation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    result = review(args.repo, candidate=args.candidate, base=args.base, head=args.head)
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["post_freeze_zero_drift"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
