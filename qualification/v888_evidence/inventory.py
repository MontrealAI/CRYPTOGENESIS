"""Offline evidence inventory. Never grants authorization or accesses the network."""
import hashlib
import json
from pathlib import Path
import re
import sys

GATES = {
    "constitution": "allocation conservation authority succession",
    "resilience": "migration downgrade incident replay",
    "operations": "custody renewal replacement shutdown",
    "node": "bootstrap finality partition archive",
    "wallet": "english french recovery duplicates",
    "settlement": "native independent isolation continuity",
    "productivity": "baseline outcome cost rights replication",
}
REQUIRED = {group + "." + case for group, cases in GATES.items() for case in cases.split()}
NETWORK = "SOVEREIGN Ω v8.8.8 — CONSTITUTIONAL TESTNET"

def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj

def require(ok):
    if not ok:
        raise ValueError("invalid evidence inventory")

def pin(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) and value != "0"*64

def inspect(folder, expected, *, check_row=None):
    require(pin(expected))
    path = folder / "inventory.json"
    require(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected)
    data = json.loads(raw, object_pairs_hook=unique)
    require(type(data) is dict and set(data) == {"network", "genesis", "build", "records"})
    require(data["network"] == NETWORK and pin(data["genesis"]) and pin(data["build"]))
    records = data["records"]
    require(type(records) is dict and records.keys() <= REQUIRED)
    seen = set()
    for gate, digest in records.items():
        require(pin(digest) and digest not in seen)
        seen.add(digest)
        p = folder / (gate + ".json")
        require(p.is_file() and not p.is_symlink())
        body = p.read_bytes()
        require(hashlib.sha256(body).hexdigest() == digest)
        row = json.loads(body, object_pairs_hook=unique)
        require(type(row) is dict and row.get("gate") == gate)
        require(all(row.get(k) == data[k] for k in ("network", "genesis", "build")))
        require(row.get("environment") == "live-test" and row.get("result") == "pass")
        require(pin(row.get("artifact")) and pin(row.get("review")))
        require(row["artifact"] != row["review"])
        if check_row is not None:
            check_row(row)
    return {"missing": sorted(REQUIRED - records.keys()), "authorization": "NONE",
            "scope": "inventory only"}

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: inventory.py DIRECTORY INDEPENDENT_INVENTORY_SHA256")
    try:
        result = inspect(Path(sys.argv[1]), sys.argv[2])
    except (ValueError, OSError, RecursionError):
        sys.exit("HOLD | invalid inventory")
    print(json.dumps(result, ensure_ascii=False))
    sys.exit(2 if result["missing"] else 0)
