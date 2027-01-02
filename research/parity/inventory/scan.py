"""Read a committed Git tree and its packaged text without executing the artifacts."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE = "e7dff542e8914a838584ff612ef77c0d77f77ae0"
KITS = "docs/test-y/downloads/"
WHEEL = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
PAIRED = {
    KITS + "SOVEREIGN-NODE-RC9-531461ada348-TEST.zip": "faf81c4c45c502b249cbf57caf16f9ac77868c518bd2a54c83164b62922ccfd2",
    KITS + "SOVEREIGN-WALLET-RC9-531461ada348-TEST.zip": "2a9a83f9c25857b370888cd69c380bc118fee48c14c2395fd32ace73afdfa23c",
}
GROUPS = {
    "test": "test testnet valueless disposable rehearsal experimental sandbox testchain light",
    "production": "sov financial production mainnet realmoney",
    "stand_in": "mock mocks monkeypatch fixture fixtures fake stub simulated simulate simulation synthetic demo",
    "alternate": "interpreter trialledger implementation runtime replace patch patched override fork selector profile",
    "limit": "max maximum min minimum cap caps capacity limit limits ceiling bounded fixed quota hardcoded",
    "authority": "mandate mandates governor governors founder reviewer reviewers custodian custody ratification "
                 "appointment revocation eligibility quorum delegation delegate escrow recovery",
    "operations": "fence fencing cloned signer signerlock flock sqlite sqlite3 outbox retry resubmit replay",
}
LABEL = {word.encode(): group for group, words in GROUPS.items() for word in words.split()}
SEP = bytes.maketrans(bytes(range(256)), bytes(i if 97 <= i <= 122 or 48 <= i <= 57 else 32 for i in range(256)))
# Select additional structural candidates where no explicit environment name occurs.
NUMERIC = re.compile(rb"(?:[!<>=]=?|\bin\s+[(\[])\s*[0-9][0-9_]*\b")
CONTROL = re.compile(rb"\b(?:if|elif|while|unless|case|match|assert|require|guard)\b|[<>=!]=|[<>]")
ALT = re.compile(rb"class\s+\w+\s*\([^)]*Ledger\b|\b(?:replace|monkeypatch|apply_patch)\s*\(")


def sha(data):
    return sha256(data).hexdigest()


def git(*args):
    return ["git", "--no-replace-objects", "-C", str(REPO), *args]


def blobs(commit):
    listing = subprocess.check_output(git("ls-tree", "-rz", commit))
    with subprocess.Popen(git("cat-file", "--batch"), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for row in listing.split(b"\0")[:-1]:
            meta, path = row.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if kind != b"blob" or mode not in (b"100644", b"100755"):
                raise ValueError(f"unsupported tree entry {path!r}")
            proc.stdin.write(oid + b"\n")
            proc.stdin.flush()
            got, kind, size = proc.stdout.readline().split()
            data = proc.stdout.read(int(size))
            if got != oid or kind != b"blob" or len(data) != int(size) or proc.stdout.read(1) != b"\n":
                raise ValueError("incomplete or inconsistent Git object")
            yield path.decode("utf-8"), data
        proc.stdin.close()
        if proc.wait():
            raise ValueError("Git object read failed")


def signals(data):
    """One candidate per line per category. No excerpt, signature or key is copied."""
    out = {}
    for line_no, row in enumerate(data.split(b"\n"), 1):
        if not row:
            continue
        tags = {LABEL[w] for w in row.lower().translate(SEP).split() if w in LABEL}
        if CONTROL.search(row):
            if NUMERIC.search(row):
                tags.add("number_in_condition")
            if tags.intersection(("test", "production", "stand_in")):
                tags.add("mode_in_condition")
        if ALT.search(row):
            tags.add("override_site")
        for tag in tags:
            out.setdefault(tag, []).append(line_no)
    return out


def check_findings(findings, texts):
    ids = set()
    fields = {"id", "area", "grade", "en", "fr", "effect_en", "effect_fr", "sources"}
    for f in findings:
        if (set(f) != fields or not all(f.values()) or f["grade"] not in {"HOLD", "ISOLATION"}
                or f["id"] in ids):
            raise ValueError("invalid finding")
        ids.add(f["id"])
        for ref in f["sources"]:
            lines = texts[ref["path"]]
            n = ref["line"]
            if (type(n) is not int or not 1 <= n <= len(lines)
                    or not ref["anchor"] or ref["anchor"] not in lines[n - 1]):
                raise ValueError(f"{f['id']} requires renewed review at {ref['path']}:{n}")
    if not ids:
        raise ValueError("no reviewed findings")


class Inventory:
    def __init__(self, findings):
        self.references = {s["path"] for f in findings for s in f["sources"]}
        self.texts = {}
        self.files = {}
        self.excluded = {}
        self.candidates = {}
        self.cache = {}
        self.counts = Counter()
        self.remaining = 512 * 1024**2
        self.kits = {}
        self.wheels = {}
        self.register = None

    def record(self, path, data, depth=0):
        if path in self.files or depth > 6:
            raise ValueError("duplicate path or excessive nesting")
        if depth:
            self.remaining -= len(data)
            if self.remaining < 0:
                raise ValueError("archive expansion budget exceeded")
        digest = sha(data)
        rec = self.files[path] = {"bytes": len(data), "sha256": digest}
        if path.startswith(KITS):
            top = path.split("!", 1)[0]
            if not depth:
                self.kits[top] = {"sha256": digest}
            elif path.endswith(("/SOURCE", "/TREE")):
                self.kits[top][path.split("/")[-1].lower()] = data.decode().strip()
            elif path.endswith(".whl"):
                if "wheel" in self.kits[top]:
                    raise ValueError("ambiguous RC9 component")
                self.kits[top]["wheel"] = digest
                self.wheels[path + "!"] = {}
            elif path.endswith("/constitution-parity-register.json"):
                raw = json.loads(data)
                self.register = {k: raw[k] for k in ("clause_count", "schedule_count", "accepted_full_clauses")}
                self.register["sha256"] = digest
            elif ".whl!" in path:
                prefix, name = path.split(".whl!", 1)
                if name.startswith(("cryptogenesis/", "sovereign_compute/")):
                    self.wheels[prefix + ".whl!"][name] = digest
        if path.lower().endswith((".zip", ".whl")):
            rec["kind"] = "zip"
            with zipfile.ZipFile(BytesIO(data)) as z:
                for member in z.infolist():
                    if member.is_dir():
                        continue
                    if member.file_size > min(self.remaining, 64 * 1024**2):
                        raise ValueError("oversize archive member")
                    self.record(path + "!" + member.filename, z.read(member), depth + 1)
            return
        if path.lower().endswith(".gz"):
            rec["kind"] = "gzip"
            with gzip.GzipFile(fileobj=BytesIO(data)) as stream:
                payload = stream.read(min(self.remaining, 64 * 1024**2) + 1)
            if len(payload) > 64 * 1024**2:
                raise ValueError("oversize gzip payload")
            self.record(path + "!" + path.rsplit("!", 1)[-1].rsplit("/", 1)[-1][:-3], payload, depth + 1)
            return
        try:
            body = data.decode("utf-8")
        except UnicodeDecodeError:
            body = None
        if body is None or "\0" in body:
            self.excluded[path] = rec["kind"] = "binary_or_non_utf8"
            return
        if path in self.references:
            self.texts[path] = body.split("\n")
        rec["kind"] = "text"
        rec["lines"] = data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
        if digest not in self.cache:
            self.cache[digest] = signals(data)
        matches = self.cache[digest]
        if matches:
            self.candidates[path] = matches
            self.counts.update({key: len(nums) for key, nums in matches.items()})

    def packages(self):
        if ({p: v["sha256"] for p, v in self.kits.items()} != PAIRED or len(self.wheels) != 2
                or not self.register or self.register["sha256"] != self.files[
                    "research/genesis_test/constitutional_testnet/constitution-parity-register.json"]["sha256"]
                or {k.get("wheel") for k in self.kits.values()} != {WHEEL}):
            raise ValueError("RC9 kit set changed")
        left, right = self.wheels.values()
        if not left or left != right:
            raise ValueError("RC9 runtime mismatch")
        stock = {k: v["sha256"] for k, v in self.files.items()
                 if k.startswith(("cryptogenesis/", "sovereign_compute/"))}
        diffs = {k: {"wheel": left.get(k), "tree": stock.get(k)} for k in left.keys() | stock.keys()
                 if left.get(k) != stock.get(k)}
        return {"kits": self.kits, "embedded_register": self.register,
                "runtime_roots": ["cryptogenesis", "sovereign_compute"],
                "wheel_files": len(left), "tree_files": len(stock), "differences": diffs}


def scan(revision):
    commit = subprocess.check_output(git("rev-parse", "--verify", "--end-of-options",
                                         revision + "^{commit}")).decode().strip()
    findings = json.loads((HERE / "findings.json").read_text(encoding="utf-8"))
    inv = Inventory(findings)
    tracked = 0
    for path, raw in blobs(commit):
        tracked += 1
        inv.record(path, raw)
    pins = json.loads((HERE / "pins.json").read_text(encoding="utf-8"))
    if set(pins) != inv.references:
        raise ValueError("incomplete source pins")
    for path, pin in pins.items():
        if inv.files[path]["sha256"] != pin:
            raise ValueError(f"{path} changed. Renew its reviewed classifications.")
    check_findings(findings, inv.texts)
    kinds = Counter(rec["kind"] for rec in inv.files.values())
    summary = {"tracked_blobs": tracked, "archive_members": len(inv.files) - tracked,
               "file_kinds": dict(kinds), "candidate_paths": len(inv.candidates),
               "line_counts_by_signal": dict(inv.counts),
               "reviewed": dict(Counter(f["grade"] for f in findings))}
    return {"schema": "sovereign.parity.inventory.v1", "revision": commit, "summary": summary,
            "scope": "Committed blobs and ZIP, wheel and gzip text. Candidate lines overlap and are unadjudicated. "
                     "Binary content is hashed only. No release qualification or activation.",
            "findings": findings, "packages": inv.packages(), "files": inv.files,
            "candidates": inv.candidates, "excluded": inv.excluded, "status": "HOLD"}


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--revision", default=BASE)
    args.add_argument("--output", type=Path, required=True)
    cfg = args.parse_args()
    result = scan(cfg.revision)
    cfg.output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], sort_keys=True))
