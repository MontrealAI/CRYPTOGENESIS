"""Generate a non-authorizing historical-reader source review from two Git commits.

This program reads committed blobs. It does not modify or execute the readers,
install a profile, bless a history, or grant any software/financial authority.
"""
from argparse import ArgumentParser
import ast
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import subprocess


DOMAIN_READER = "qualification/stellar_domain_reader.py"
STATE_READER = "qualification/stellar_state_wave_source.py"
DOMAIN_WRITER = "qualification/stellar_domain_campaign.py"
STATE_WRITER = "qualification/native_account_expansion.py"
STATE_WAVES = "qualification/stellar_state_waves.py"
HISTORICAL_EVIDENCE = (
    "docs/evidence/stellar-domain-escrow/",
    "docs/evidence/stellar-state-waves/",
    "docs/evidence/stellar-ordinary-integration/",
)
PACKAGE_ROOTS = ("cryptogenesis/", "qualification/", "sovereign_compute/")
DOMAIN_EXTRAS = (
    "READER_EXTRA_FILES", "RESOURCE_REPLAY_EXTRA_FILES", "TEMPORAL_REPLAY_EXTRA_FILES",
    "DIRECT_TIMED_REPLAY_EXTRA_FILES", "AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES",
    "WALLET_HANDOFF_CODEC", "COMPENSATION_SOURCE", "PAYMENT_WALLET_EXTRA_FILES",
    "DESKTOP_WALLET_EXTRA_FILES", "WIDE_WALLET_EXTRA_FILES", "DYNASTY_REPLAY_EXTRA_FILES",
    "BROWSER_SUBMISSION_SOURCE", "BROWSER_ACCESS_SOURCE", "REPOSITORY_ADMISSION_REPLAY_FILES",
)
DOMAIN_RESEARCH_EXTRAS = (
    "EXPANDED_TEST_REPLAY_EXTRA_FILES", "FEDERATION_REPLAY_EXTRA_FILES", "TRANSCENDENCE_REPLAY_EXTRA_FILES",
    "TRANSCENDENCE_DELIVERY_FILES", "TRANSCENDENCE_CONTINUITY_FILES", "TRANSCENDENCE_COMMITTEE_FILES",
    "TRANSCENDENCE_MANAGED_FILES", "TRANSCENDENCE_RUNTIME_FILES", "SUCCESSOR_QUALIFICATION_REPLAY_FILES",
    "SUCCESSOR_ROSTER_REPLAY_FILES", "SUCCESSION_REPLAY_FILES", "ATOMIC_REPLAY_FILES",
)
STATE_EXTRAS = ("FOUNDER_READER_FILES", "REPOSITORY_ADMISSION_READER_FILES")
STATE_RESEARCH_EXTRAS = (
    "FEDERATION_READER_FILES", "TRANSCENDENCE_STATE_READER_FILES", "TRANSCENDENCE_DELIVERY_STATE_FILES",
    "TRANSCENDENCE_CONTINUITY_STATE_FILES", "TRANSCENDENCE_COMMITTEE_STATE_FILES", "TRANSCENDENCE_MANAGED_STATE_FILES",
    "TRANSCENDENCE_RUNTIME_STATE_FILES", "SUCCESSOR_QUALIFICATION_READER_FILES",
    "SUCCESSOR_ROSTER_READER_FILES", "SUCCESSION_READER_FILES", "ATOMIC_READER_FILES",
)
STATE_CONTINUITY_EXTRAS = (
    "qualification/native_history.py", "cryptogenesis/reserve_mandates.py",
    "cryptogenesis/founder_continuity.py", "cryptogenesis/pre_genesis_continuity.py",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def source_path(value):
    if not isinstance(value, str) or not value or "\\" in value or "\0" in value:
        raise ValueError("invalid source path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or str(path) != value or not value.startswith(PACKAGE_ROOTS):
        raise ValueError("source path is outside the reviewed package inventory")
    return value


class Git:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()

    def run(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args])

    def commit(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
            raise ValueError("select an exact full Git commit")
        if self.run("cat-file", "-t", value).strip() != b"commit":
            raise ValueError("selected object is not a commit")
        return value

    def tree(self, commit):
        entries = {}
        for row in self.run("ls-tree", "-r", "-z", commit).split(b"\0"):
            if not row:
                continue
            meta, raw_path = row.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split(" ")
            entries[raw_path.decode("utf-8")] = {"mode": mode, "kind": kind, "blob": oid}
        return entries

    def blob(self, tree, path):
        entry = tree.get(source_path(path))
        if entry is None or entry["kind"] != "blob" or entry["mode"] not in ("100644", "100755"):
            raise ValueError(f"missing or non-regular reviewed blob: {path}")
        return self.run("cat-file", "blob", entry["blob"])


class Declarations:
    """Read only literal strings, tuples, names and tuple concatenations; never import source."""
    def __init__(self, data, class_name=None):
        body = ast.parse(data).body
        if class_name:
            classes = [n for n in body if isinstance(n, ast.ClassDef) and n.name == class_name]
            if len(classes) != 1:
                raise ValueError(f"missing unique class {class_name}")
            body = classes[0].body
        self.values = {}
        for node in body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.values.setdefault(target.id, []).append(node.value)

    def get(self, name, seen=()):
        values = self.values.get(name, [])
        if len(values) != 1 or name in seen:
            raise ValueError(f"missing, duplicate or recursive inventory declaration: {name}")
        return self.evaluate(values[0], seen + (name,))

    def evaluate(self, node, seen):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Tuple):
            values = tuple(self.evaluate(n, seen) for n in node.elts)
            if not all(isinstance(v, str) for v in values):
                raise ValueError("inventory tuple must contain strings")
            return values
        if isinstance(node, ast.Name):
            return self.get(node.id, seen)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            a, b = self.evaluate(node.left, seen), self.evaluate(node.right, seen)
            if isinstance(a, tuple) and isinstance(b, tuple):
                return a + b
        raise ValueError("inventory must be literal or an explicit tuple concatenation")

    def paths(self, *names, optional=()):
        result = []
        for name in names + tuple(n for n in optional if n in self.values):
            value = self.get(name)
            result.extend((value,) if isinstance(value, str) else value)
        return tuple(source_path(p) for p in result)


def inspect(git, commit, tree):
    def decl(path, class_name=None):
        return Declarations(git.blob(tree, path), class_name)
    domain, state = decl(DOMAIN_READER), decl(STATE_READER)
    d0 = decl(DOMAIN_WRITER).paths("FILES")
    s0 = decl(STATE_WRITER).paths("REVIEWED") + decl(STATE_WAVES, "Waves").paths("reviewed")
    for names in (d0, s0):
        if len(names) != len(set(names)) or not names:
            raise ValueError("historical producer inventory must be nonempty and unique")
    groups = {
        "domain_producer_selector": d0,
        "domain_wallet_selector": d0 + domain.paths("READER_EXTRA_FILES"),
        "domain_review_union": d0 + domain.paths(*DOMAIN_EXTRAS, optional=DOMAIN_RESEARCH_EXTRAS),
        "state_producer_selector": s0,
        "state_review_union": s0 + state.paths(*STATE_EXTRAS, optional=STATE_RESEARCH_EXTRAS) + STATE_CONTINUITY_EXTRAS,
    }
    cache = {}
    manifests = {}
    for label, names in groups.items():
        files = {}
        for path in sorted(set(names)):
            if path not in cache:
                cache[path] = sha256(git.blob(tree, path)).hexdigest()
            files[path] = cache[path]
        manifests[label] = {"files": files, "files_sha256": digest(files)}
    pins = {name: {key: d.get(key) for key in ("HISTORICAL_PRODUCER", "HISTORICAL_FILES")}
            for name, d in (("domain", domain), ("state", state))}
    return {"commit": commit, "tree": git.run("rev-parse", commit + "^{tree}").decode().strip(),
            "historical_producer_pins": pins, "inventories": manifests}


def review(repo, base, candidate):
    git = Git(repo)
    base, candidate = git.commit(base), git.commit(candidate)
    git.run("merge-base", "--is-ancestor", base, candidate)
    a, b = git.tree(base), git.tree(candidate)
    old, new = inspect(git, base, a), inspect(git, candidate, b)
    paths = sorted(p for p in set(a) | set(b) if a.get(p) != b.get(p))
    historical = [p for p in paths if p.startswith(HISTORICAL_EVIDENCE)]
    inventories = {}
    union = set()
    for label in old["inventories"]:
        x, y = old["inventories"][label], new["inventories"][label]
        names = set(x["files"]) | set(y["files"])
        union.update(names)
        inventories[label] = {"base_sha256": x["files_sha256"], "candidate_sha256": y["files_sha256"],
                              "changed_files": sorted(p for p in names if x["files"].get(p) != y["files"].get(p))}
    preserved = not historical and old["historical_producer_pins"] == new["historical_producer_pins"]
    return {"schema": "sovereign.genesis-successor-reader-review.v1", "scope": "source-only; declared inventories, not a proof of transitive completeness",
            "reviewed_base": old, "candidate": new, "inventory_differences": inventories,
            "changed_package_paths": [{"path": p, "base": a.get(p), "candidate": b.get(p)} for p in paths if p.startswith(PACKAGE_ROOTS)],
            "changed_package_paths_outside_declared_inventories": [p for p in paths if p.startswith(PACKAGE_ROOTS) and p not in union],
            "changed_historical_evidence": historical, "original_producer_inputs_preserved": preserved,
            "candidate_profile_enrolled": False, "historical_replay_verified": False,
            "independent_review_accepted": False, "production_authorized": False, "settlement_authorized": False}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--candidate", required=True)
    args = p.parse_args()
    result = review(args.repo, args.base, args.candidate)
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["original_producer_inputs_preserved"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
