"""Offline owner propagation regression for the inactive 37-file TEST overlay.

Run with the reconstructed public overlay and the unmodified community_window.py
from d37e36e4130af21227073d7869d2114cdccaa4ed. No runtime, site or keys needed.
"""
import ast
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_candidate import CHANGES, need, read, sha
from check_build import EXPECTED

OWNER = "community_window.py"
PREVIOUS = "f778453fb71a98c86bbe7295e10a6eb6ea7d79f4c4bb7f15b42a0128cad7fc60"


def check(original, previous, temp):
    old = read(previous, PREVIOUS)
    current = read(HERE.parent / OWNER, CHANGES[OWNER])
    need(current != old)
    # Stage only the reviewed builder, manifest and eight inputs. No source edits.
    stage = temp / "service"
    for name in ("public-overlay.json", "renewal_review/build_candidate.py", *CHANGES):
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE.parent / name, target)

    def invoke(destination):
        return subprocess.run([sys.executable, "-ISB", str(stage / "renewal_review/build_candidate.py"),
                               str(original), str(destination)], capture_output=True, text=True, timeout=30)

    output = temp / "good"
    invoke(output).check_returncode()
    record = json.loads(read(output / "candidate.json", EXPECTED))
    need(record["live"] is False and record["signing"] is False)
    need(record["changes"][OWNER] == record["files"][OWNER] == sha(current))
    need(read(output / "overlay" / OWNER, sha(current)) == current)
    for name in ("browser_lab.py", "browser_restart_lab.py"):
        assignments = ast.parse((HERE / name).read_bytes()).body
        pins = [ast.literal_eval(n.value) for n in assignments if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "MANIFEST" for t in n.targets)]
        need(pins == [EXPECTED])
    need((HERE / "LIGHT-CHECKS.md").read_text(encoding="utf-8").count(EXPECTED) == 1)

    # Change exactly one staged input. The old owner must fail before any output.
    (stage / OWNER).write_bytes(old)
    rejected = temp / "stale"
    result = invoke(rejected)
    need(result.returncode != 0 and "inactive H5 build held" in result.stderr)
    need(not rejected.exists())
    print("PASS owner bytes and inactive consumer pins verified, stale owner refused", EXPECTED)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_checkpoint_build.py ORIGINAL_OVERLAY PREVIOUS_COMMUNITY_WINDOW")
    with tempfile.TemporaryDirectory() as directory:
        check(Path(sys.argv[1]).absolute(), Path(sys.argv[2]).absolute(), Path(directory))
