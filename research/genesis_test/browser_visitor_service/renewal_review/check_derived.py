"""Check the inactive H5 candidate, five derived builds and their consumers offline."""
import ast
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

FINAL = "8ffbc06c55926a323ce24bb74bbd9e77bf3c8a1fcbbc10d0f0235cf420df31cd"
WORKFLOWS = ("browser-restart-review", "expiry-reentry", "grant-match", "native-restore",
             "peer-receipts", "preflight-lock", "public-host-recovery", "replay-display")


def require(ok, label):
    if not ok:
        raise ValueError(f"inactive LIGHT dependency mismatch in {label}")


def check_workflows(root, expected):
    # Verify the actual build and checksum commands together, including both host jobs.
    build = 'python -ISB renewal_review/build_candidate.py "$work/original" "$work/build"'
    verify = f"echo '{expected}  build/candidate.json' | sha256sum -c -"
    for name in WORKFLOWS:
        path = root / ".github/workflows" / f"light-{name}.yml"
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
        count = 2 if name == "public-host-recovery" else 1
        starts = [i for i, line in enumerate(lines) if line == build]
        require(len(starts) == count and sum("build/candidate.json" in s for s in lines) == count
                and all(lines[i+1:i+3] == ['cd "$work"', verify] for i in starts), path)


def check_consumers(base, expected, *paths):
    for name in paths:
        path = base / name
        raw = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            pins = [n.value for n in ast.walk(ast.parse(raw)) if isinstance(n, ast.Constant)
                    and isinstance(n.value, str) and re.fullmatch("[0-9a-f]{64}", n.value)]
        else:
            pins = re.findall(r"`([0-9a-f]{64})`", raw)
        require(pins == [expected], name)


def check(root, source, work):
    base = root / "research/genesis_test"
    sys.path.insert(0, str(base / "light_replay_display"))
    import build_display
    import build_peer
    import build_lock
    import compose
    import assemble
    from build_candidate import names, read, sha
    from check_build import EXPECTED

    def verify(folder, record, previous=None, changed=None):
        pins = record["files"]
        require(record["signing"] is False and record["live"] is False, folder)
        require(len(pins) == 37 and names(folder) == set(pins), folder)
        for name, digest in pins.items():
            read(folder / name, digest)
        if previous is not None:
            require(pins.keys() == previous.keys() and
                    {n for n in pins if pins[n] != previous[n]} == {changed}, folder)
        return pins

    check_workflows(root, EXPECTED)
    original = verify(source / "overlay", json.loads(read(source / "candidate.json", EXPECTED)))
    require(assemble.BASE == EXPECTED, "grant input")
    grant = work / "grant"
    digest = assemble.assemble(source, grant)
    record = dict(base=EXPECTED, live=False, signing=False,
                  files={n: sha((grant / n).read_bytes()) for n in names(grant)})
    require(sha(json.dumps(record, sort_keys=True).encode()) == digest == compose.PARENT, "grant")
    previous = verify(grant, record, original, "community_window.py")
    check_consumers(base, digest, "light_grant_match/README.md", "light_grant_match/qualify.py",
                    "light_native_restore/restore.py")

    # The display builder recursively builds each parent in its own directory.
    display = work / "display"
    display.mkdir(mode=0o700)
    require(build_display.build(source, display) == FINAL, "display")
    peer = display / "parent"
    lock = peer / "parent"
    for folder, manifest, pin in ((lock / "parent", "inactive.json", build_lock.PARENT),
                                  (lock, "review.json", build_peer.PARENT),
                                  (peer, "review.json", build_display.PARENT),
                                  (display, "review.json", FINAL)):
        record = json.loads(read(folder / manifest, pin))
        require(record["parent"] == digest, manifest)
        previous = verify(folder / "overlay", record, previous, "community_public_render.py")
        digest = pin
    check_consumers(base, build_display.PARENT, "light_peer_receipts/README.md",
                    "light_peer_receipts/exercise.py", "light_replay_display/README.md")
    print("PASS nine workflow checks, five inactive 37-file builds and their consumers", FINAL)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_derived.py REPOSITORY_ROOT ASSEMBLED_CANDIDATE")
    with TemporaryDirectory() as temp:
        check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).absolute(), Path(temp).resolve())
