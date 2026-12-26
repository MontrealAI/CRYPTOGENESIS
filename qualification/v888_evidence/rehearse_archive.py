"""Offline regression using ONLY the disposable 1/4/7 archive from #354.

No supplied pin is trusted for field use here. The TEST script infers one
from the fixture by design. The separate native_window CLI never does this.
"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from inventory import require
from native_window import replay


def refuse(check):
    try:
        check()
    except ValueError:
        return
    raise AssertionError("missing refusal")


def exercise(root):
    state = root / "retained"
    archive = root / "height-7.jsonl"
    files = sorted((state/"evidence").glob("*.json"))
    require(len(files) == 3)
    checkpoints = sorted([json.loads(p.read_bytes())["checkpoint"]["statement"]
                          for p in files], key=lambda s: s["height"])
    require([c["height"] for c in checkpoints] == [1, 4, 7])
    require([c["issued_at"] for c in checkpoints] == [980, 990, 1000])
    origin = checkpoints[0]["policy_digest"]
    a, b, c = [cp["block_id"] for cp in checkpoints]
    spans = [dict(begin=980, end=1000, from_height=1, to_height=4, from_tip=a, to_tip=b, renewals=1),
             dict(begin=1000, end=1001, from_height=4, to_height=7, from_tip=b, to_tip=c, renewals=1)]
    result = replay(state, archive, origin, spans, 1002)
    require(result["rehearsal"] is True and result["native_renewals"] == 2
            and result["policy_transitions"] == 2 and result["retained_checkpoints"] == 3
            and len(result["validators"]) == 4 and len(result["witnesses"]) == 3
            and len(result["changes"]["witnesses"]) == 2)
    refuse(lambda: replay(state, archive, "0"*96+":"+"1"*96, spans, 1002))
    wrong = [dict(spans[0], to_tip=c), dict(spans[1], from_tip=c)]
    refuse(lambda: replay(state, archive, origin, wrong, 1002))
    expired = [spans[0], dict(spans[1], end=1061)]
    refuse(lambda: replay(state, archive, origin, expired, 1062))
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        short = scratch / "short.jsonl"
        short.write_bytes(b"".join(archive.read_bytes().splitlines(True)[:-1]))
        refuse(lambda: replay(state, short, origin, spans, 1002))
        # Copy only the three public checkpoint records and their public trust snapshot.
        copy = scratch/"retained"
        copy.mkdir(mode=0o700)
        (copy/"evidence").mkdir(mode=0o700)
        for p in [state/"trust.json", *files[1:]]:
            target = copy/p.relative_to(state)
            target.write_bytes(p.read_bytes())
            target.chmod(0o600)
        refuse(lambda: replay(copy, archive, origin, spans, 1002))
    print(json.dumps(dict(scope="synthetic checkpoint regression only", replay=True,
                          refusals=5, live_hours=0, authorization="NONE", live_qualification="HOLD")))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: rehearse_archive.py DISPOSABLE_FIXTURE_DIRECTORY")
    exercise(Path(sys.argv[1]))
