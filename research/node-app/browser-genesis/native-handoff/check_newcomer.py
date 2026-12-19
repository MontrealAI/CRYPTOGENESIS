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
check(len(rows) == 7 and len(result["refusals"]) >= 10, "unexpected evidence coverage")
old = {f"seat-{x}" for x in "abcd"}
new = {f"node-{x}" for x in "abcd"}
for i, row in enumerate(rows):
    expected_active = old if i == 0 else set(rows[i-1]["validators"])
    check(len(row["certificate"]) >= 3 and set(row["certificate"]) <= expected_active,
        "certificate outside authorized roster")
    check(len(row["ids"]) == 1, "unexpected transaction count")
    body = history["seals"][i]["native_block"]["body"]["transactions"][0]["body"]
    if 1 <= i <= 4:
        suffix = "abcd"[i-1]
        check(body["kind"] == "replace_validator" and
            body["payload"]["outgoing"] == f"seat-{suffix}" and
            body["payload"]["incoming"] == f"node-{suffix}", "unexpected succession transaction")
    elif i == 5:
        check(body["kind"]=="sponsor_account" and body["actor"]=="sponsor"
            and body["payload"]["account"]=="visitor" and body["payload"]["amount"]==100,
            "unexpected newcomer enrollment")
    else:
        check(body["kind"] == "transfer", "missing payment")
    check(row["fees"]==[9,0,0,0,0,14,9][i], "fee mismatch")
    check(row["validators"]==sorted((old-{f"seat-{x}" for x in "abcd"[:i]}) |
        {f"node-{x}" for x in "abcd"[:i]}),"wrong active roster")
    check(sum(b[0] for b in row["accounts"].values()) == 10_000, "supply changed")
first, last = rows[0], rows[-1]
check(set(first["certificate"]) <= old and set(last["certificate"]) <= new
      and set(last["validators"]) == new, "incomplete validator handoff")
check(last["accounts"]["alice"] == [89, 1] and last["accounts"]["bob"] == [107, 0]
      and last["accounts"]["fees"] == [32, 0], "incorrect payment accounting")
check(last["accounts"]["visitor"]==[86,1] and last["accounts"]["sponsor"]==[9685,1],"grant or spend mismatch")
check(first["accounts"]["alice"]==[84,1] and first["accounts"]["bob"]==[107,0],"first payment mismatch")
check(len({r["ids"][0] for r in rows})==7,"duplicate inclusion")
for field,row in (("first",first),("second",last)):
    check([record[field]["id"]]==row["ids"] and [record[field]["settlement"]]==row["settlements"],
          "receipt mismatch")
print(json.dumps(dict(chain=result["chain"], height=len(rows), tip=result["tip"],
    first_payment=first["ids"][0], last_payment=last["ids"][0], first_certificate=first["certificate"],
    last_certificate=last["certificate"], balances=last["accounts"], refusal_controls=len(result["refusals"]),
    sha256=a.sha256, scope="private-signer-free-native-replay"), sort_keys=True))
