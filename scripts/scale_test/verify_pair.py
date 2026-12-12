"""Producer-side interlock. Full independent verification follows artifact download."""
import argparse
import gzip
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from receipt_bridge import cap, profile, read, require, retention


def check(name):
    stage = Path("scale-public") / name
    public = stage / "native"
    from qualification import committee_evidence
    report = committee_evidence.read(public / "report.json",
                                     stdout_sha256=read(stage / "profile-summary.json")["campaign_stdout_sha256"])
    require(report["scope"] == committee_evidence.LIVE and
            read(public / "genesis.json")["name"] == "Isolated rotating committee native TEST",
            "offline fixtures cannot qualify")
    source, tree = subprocess.check_output(["git", "show", "-s", "--format=%H %T", "HEAD"], text=True).split()
    require((report["source"], report["tree"]) == (source, tree)
            and report["peer_instances"] == 100 and read(stage / "stage-plan.json") == cap.PLAN,
            "source or window mismatch")
    row = read(public / "verified-local-stage.json")
    tip, _ = cap._trial(row)
    retention(read(public / "public-retention.json"), row["duty_audit"])
    with TemporaryDirectory() as base:
        samples = Path(base) / "samples"
        with gzip.open(stage / "profile-samples.jsonl.gz") as compressed, samples.open("xb") as output:
            shutil.copyfileobj(compressed, output)
        profile(samples, read(stage / "profile-summary.json"))
    return tip


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("first-100", "repeat-100"))
    args = parser.parse_args()
    first = check("first-100")
    if args.stage == "repeat-100":
        require(first != check(args.stage), "duplicate trial")
