"""Read public fixture proofs only. No custody material or network necessary."""

import json
import sys
from pathlib import Path

import port as p
from exercise import cid, raw

if not __debug__:
    raise RuntimeError("Assertions required")
folder = Path(sys.argv[1])
doc = json.loads((folder / "history.json").read_bytes())
summary = json.loads((folder / "result.json").read_bytes())
for k, v in summary["profile"].items():
    assert doc[k] == v
out = p.replay(doc, False)
assert len(out["rows"]) == 34
ids = [t for r in out["rows"] for t in r["ids"]]
assert len(ids) == len(set(ids)) == 34
assert len(summary["rows"]) == len(summary["submits"]) == 4
for i, (expected, log) in enumerate(zip(summary["rows"], summary["submits"]), 30):
    row = out["rows"][i]
    assert row["ids"] == [expected["id"]] == [log[2]]
    assert expected["height"] == i + 1 == log[1]
    assert log[0] == (8891 if i < 32 else 8892)
    assert expected["tip"] == doc["checkpoints"][i]["statement"]["block_id"]
    assert (
        expected["balance"]
        == row["accounts"]["visitor"][0]
        == [100, 84, 70, 60][i - 30]
    )
    assert expected["votes"] == len(row["certificate"]) >= 3
    assert expected["cid"] == cid(
        raw(
            dict(
                seal=doc["seals"][i],
                cp=doc["checkpoints"][i],
                receipt=doc["receipts"][i][0],
            )
        )
    )
    print(
        i + 1,
        row["ids"][0],
        row["accounts"]["visitor"],
        row["fees"],
        len(row["certificate"]),
    )
assert out["tip"] == summary["rows"][-1]["tip"]
assert sum(v[0] for v in out["rows"][-1]["accounts"].values()) == 10000
print("PASS 34 unique transactions. Total 10000 TEST. Tip", out["tip"])
prefix = dict(doc, **{k: doc[k][:31] for k in ("seals", "receipts", "checkpoints")})
chain, anchor, _ = p.replay(prefix, False, recover=True)
seal = doc["seals"][31]
cp = doc["checkpoints"][31]
advanced = p.verify_certified(chain, seal)
neg = p.refuse_cases(chain, seal, advanced, doc, cp)
assert len(neg) == 12
print("height 32 refusals", json.dumps(neg, sort_keys=True))

for i in (32, 33):
    seal = doc["seals"][i]
    assert sorted(seal["native_block"]["certificate"]) == ["seat-a", "seat-b", "seat-c"]
    assert "seat-d" not in seal["precommits"]["signatures"]
    assert "seat-d" not in seal["prevotes"]["signatures"]
    assert summary["rows"][i - 30]["base"] == "https://localhost:8892"
    assert (
        seal["native_block"]["body"]["transactions"][0]["body"]["payload"]["amount"]
        == [5, 1][i - 32]
    )
assert (
    doc["seals"][31]["native_block"]["body"]["transactions"][0]["body"]["payload"][
        "amount"
    ]
    == 7
)
assert out["rows"][33]["accounts"]["visitor"] == [60, 3]
print(
    "PASS no seat-d votes at 33 or 34; inspect external records separately for physical outages"
)
