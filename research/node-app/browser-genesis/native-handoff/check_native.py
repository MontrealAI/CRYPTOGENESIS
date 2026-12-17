"""Signer-free native replay of the exact public BROWSER GENESIS test archive."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

p = argparse.ArgumentParser()
p.add_argument("archive", type=Path)
p.add_argument("--source", type=Path, default=Path.cwd())
p.add_argument("--sha256", required=True, help="Independently retained original archive hash")
p.add_argument("--chain", required=True, help="Independently retained disposable chain identifier")
a = p.parse_args()
base = a.source.resolve(strict=True)
sys.path[:0] = [str(base / "research/genesis_test/join/native/web"), str(base)]
from port import replay


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


check(a.archive.stat().st_size < 16 * 1024 * 1024, "archive limit")
raw = a.archive.read_bytes()
check(hashlib.sha256(raw).hexdigest() == a.sha256, "archive digest mismatch")
record = json.loads(raw)
history = record["history"]
check(history["chain"] == a.chain, "wrong chain")
result = replay(history, True)
check(result == record["replayed"], "native replay differs from browser")
rows = result["rows"]
switched = record["scope"] == "private-single-host-wss-relay-loss"
offset = int(switched)
check(len(rows) == 7 + offset and len(result["refusals"]) >= 10, "unexpected evidence coverage")
if switched:
    wss = record["wss"]
    check(wss["interrupted_workers"] == 2 and wss["same_admission_all_four"] is True
          and wss["all-browser"] > 0 and wss["browser-after-relay-loss"] > 0, "WSS failover evidence incomplete")
old = {f"seat-{x}" for x in "abcd"}
new = {f"node-{x}" for x in "abcd"}
for i, row in enumerate(rows):
    expected_active = old if i == 0 else set(rows[i-1]["validators"])
    check(len(row["certificate"]) >= 3 and set(row["certificate"]) <= expected_active,
        "certificate outside authorized roster")
    check(len(row["ids"]) == 1, "unexpected transaction count")
    body = history["seals"][i]["native_block"]["body"]["transactions"][0]["body"]
    if 1 + offset <= i <= 4 + offset:
        suffix = "abcd"[i-1-offset]
        check(body["kind"] == "replace_validator" and
            body["payload"]["outgoing"] == f"seat-{suffix}" and
            body["payload"]["incoming"] == f"node-{suffix}", "unexpected succession transaction")
    else:
        check(body["kind"] == "transfer", "missing payment")
    check(sum(b[0] for b in row["accounts"].values()) == 10_000, "supply changed")
first, last = rows[0], rows[-1]
floor = record["restart"]
check(floor == {"certified_floor": rows[5+offset]["receipt"]["block_hash"], "fresh_processes": 4,
    "duplicate_custody_refused": True, "stale_floor_refused": True},
    "missing process-restart observations")
check(set(rows[5+offset]["certificate"]) <= new and set(rows[5+offset]["validators"]) == new
    and last["receipt"]["block_hash"] != floor["certified_floor"],
    "replacement quorum did not advance the certified tip")
check(set(first["certificate"]) <= old and set(last["certificate"]) <= new
      and set(last["validators"]) == new, "incomplete validator handoff")
check([last["accounts"][n] for n in ("alice","bob","fees")] ==
      ([[79,2],[85,2],[36,0]] if switched else [[78,2],[95,1],[27,0]]), "incorrect payment accounting")
print(json.dumps(dict(chain=result["chain"], height=len(rows), tip=result["tip"],
    first_payment=first["ids"][0], before_restart_payment=rows[5+offset]["ids"][0], last_payment=last["ids"][0], restart_observations=floor, first_certificate=first["certificate"],
    last_certificate=last["certificate"], balances=last["accounts"], refusal_controls=len(result["refusals"]),
    after_replacement_payment=(rows[1]["ids"][0] if switched else None),
    wss=record.get("wss"), sha256=a.sha256, scope="private-signer-free-native-replay"), sort_keys=True))
