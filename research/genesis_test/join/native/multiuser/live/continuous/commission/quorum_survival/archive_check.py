"""Optional #219 compatibility test on the public output of this rehearsal."""
import json
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from exercise import cid, raw
from port import digest


def main(folder):
    if not __debug__:
        raise RuntimeError("enable assertions")
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eternal"))
    from archive import Archive, PARTS, at, profile_of

    doc = json.loads((folder / "history.json").read_bytes())
    report = json.loads((folder / "result.json").read_bytes())
    profile = profile_of(doc)
    assert report["profile"] == profile
    obj = at(doc, 1)
    first = dict(schema="join-native-history-1", profile=cid(raw(profile)),
                 **{k: [cid(raw(obj[k]))] for k in PARTS})
    cp = obj["checkpoints"]
    pins = dict(chain=profile["chain"], pin=profile["pin"], height=1,
                tip=cp["statement"]["block_id"], head=digest(cp), cid=cid(raw(first)))
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "replica.sqlite"
        with closing(Archive(db, profile, pins, None, budget=64 << 20)) as writer:
            for h in range(1, 35):
                writer.append(raw(at(doc, h)))
            floor = writer.floor()
            assert writer.chain.tip == report["rows"][-1]["tip"]
        with closing(Archive(db, profile, pins, floor, budget=64 << 20)) as reader:
            for h, row in enumerate(report["rows"], 31):
                assert reader.lookup(row["id"]) == (h, raw(at(doc, h)))
            print("PASS cold lookup of original payment and both successors", reader.link)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
