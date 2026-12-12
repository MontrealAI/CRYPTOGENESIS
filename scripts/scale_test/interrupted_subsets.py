"""Read public data after a hard stop. Always return zero qualification credit.

Run only after the process group has exited. The destination must be fresh.
The original archive and its failed readback remain untouched.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from subset_evidence import canonical, digest, export, profile, proofs, require
from subset_replay import StandardNativeLedger, checkpoint, replay, verify_certified, wallet
from cryptogenesis import native_committee_handoff as election


def recover(native, pool, target, capacity, segment_size):
    require(not target.exists() and not native.is_symlink() and not pool.is_symlink()
            and not (native/"report.json").exists() and not any(p.is_symlink() for p in native.rglob("*")),
            "only an unlinked, stopped TEST prefix may be read")
    require(pool.name == "certified-public-pages" and not target.resolve().is_relative_to(native.resolve())
            and not target.resolve().is_relative_to(pool.resolve()), "separate output and public pool required")
    require(type(capacity) is int and capacity > 0 and type(segment_size) is int and segment_size > 0,
            "invalid registered geometry")
    chain = StandardNativeLedger(wallet.read_json(native/"genesis.json"))
    require(chain.committee_test and chain.genesis["native_asset"]["symbol"] == "TEST",
            "expected committee TEST")
    require(not (native/"public-retention.json").exists(), "use the existing original audit")
    samples = native/"local-runtime-samples.jsonl"
    rows = []
    with samples.open() as f:
        for h, line in enumerate(f, 1):
            sample = json.loads(line)
            seal = proofs.load(native/"seals"/f"{h:08d}", "seal", proofs.anchor(chain))["seal"]
            chain = verify_certified(chain, seal)
            require(chain.height == h == sample["height"] and chain.tip == sample["tip"],
                    "sample and certified history disagree")
            rows.append(dict(height=h, checkpoint=checkpoint(chain),
                             election_epoch=chain._state[election.FIELD]["selection_epoch"]))
    require(rows and sorted(p.name for p in (native/"seals").iterdir()) ==
            [f"{h:08d}" for h in range(1, len(rows)+1)], "unbound or missing seal")
    audit = profile.measure(pool, chain.chain_id, rows, capacity)
    target.mkdir(mode=0o700)
    for name in ("genesis.json", samples.name):
        shutil.copyfile(native/name, target/name)
    shutil.copytree(native/"seals", target/"seals")
    with (target/"public-retention.json").open("xb") as dst:
        dst.write(canonical(dict(audit, campaign_body_completed=False)))
    pin = export(pool, target, segment_size)
    result = replay(target, pin, partial=True)
    require(result["complete"] is False and result["qualification_credit"] is False
            and result["checkpoint"] == checkpoint(chain), "wrong interrupted result")
    return dict(result, derived_after_stop=True, samples_sha256=digest(samples),
                retention_sha256=digest(target/"public-retention.json"))


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__, "use isolated installed interpreter")
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("native", "pool", "target"):
        p.add_argument(field, type=Path)
    p.add_argument("--capacity", required=True, type=int)
    p.add_argument("--segment-size", default=64<<20, type=int)
    args = p.parse_args()
    print(json.dumps(recover(**vars(args)), sort_keys=True, indent=2))
