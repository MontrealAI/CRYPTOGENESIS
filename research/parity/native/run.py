"""Compare disposable TEST domains. Exit 3 means reproduced divergence, never launch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "genesis_test/constitutional_experiment"
WHEEL = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
PIN = {
    "X": ("86ae6e7dab4b96bc528326014244cbff83b748d9c8baac33816574449599c537",
          "e969e5ca641b51152d65b4f5cd0790abe50877af9850c37a9bb164fc3b2b2d15"),
    "Y": ("61f1754c6e2244d9c83cf30746b0dbc99d96c860b0cebf35df9ee69180b5f58f",
          "5d68af3fcab59df2734a28a58bd4a30009bde01ec704b14a21930b416e08a048"),
}
REVIEW = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def run(args):
    wheel = args.wheel.resolve(strict=True)
    python = args.runtime.resolve(strict=True) / "bin/python3"
    require(sha256(wheel.read_bytes()).hexdigest() == WHEEL, "wrong base wheel")
    with TemporaryDirectory() as directory:
        root = Path(directory)
        y = root / "stage"
        subprocess.run([sys.executable, "-IB", KIT / "serve/stage.py", KIT / "newnet", y],
                       cwd=root, check=True)
        for variant, base in [("X", KIT / "newnet"), ("Y", y)]:
            tree = root / variant
            built = subprocess.check_output([sys.executable, "-IB", base / "prepare.py", wheel, tree],
                                            cwd=root, text=True)
            require(built.strip() == "derived TEST core " + PIN[variant][0], "derived core mismatch")
            shutil.copytree(base, tree / "newnet", ignore=shutil.ignore_patterns("__pycache__"))
            for script in ("journey.py", "admission.py"):
                shutil.copyfile(HERE / script, tree / script)

        def one(variant):
            entry = ("import json,sys;sys.path.insert(0, '.');import journey;"
                     "print(json.dumps(journey.journey(sys.argv[1])))")
            return json.loads(subprocess.check_output([python, "-IB", "-c", entry, variant],
                                                       cwd=root / variant))

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            return compare(*pool.map(one, ("X", "X", "Y")))


def compare(x, other, y):
    rows = (x, other, y)
    require(len({r["genesis"] for r in rows}) == len(rows), "repeated origin")
    for field in ("key_fingerprints", "raw_root_pins"):
        values = [v for r in rows for v in r.pop(field)]
        require(len(values) == len(set(values)), "duplicate " + field)
    edition = sha256(b"sovereign/test/proposed-edition/v1\x00" + bytes.fromhex(REVIEW)).hexdigest()
    for row in rows:
        row.pop("genesis")
        require(row["wheel"] == WHEEL and row["edition"] == edition
                and PIN[row["variant"]][1] == row["build"], "runtime or edition mismatch")
    require(x == other and x["variant"] == "X" and y["variant"] == "Y", "sibling results differ")
    require(x["replayed"] == 20 and y["replayed"] == 13
            and len(x["normalized"]) == 21 and len(y["normalized"]) == 14
            and x["normalized"][:14] == y["normalized"], "different normalized state")
    require(x["retirement"] == 14 and y["retirement"] is None
            and x["closing_mode"] == "ordinary" and y["closing_mode"] == "founding",
            "unexpected mandate outcome")
    for key in ("balances_h13", "fees_h13", "reward_cursor", "fee_fraction", "evm", "wasm",
                "families", "payment_occurrences", "resubmissions"):
        require(x[key] == y[key], "mismatch in " + key)
    require(set(x["h14_proposals"]) == set(y["h14_proposals"])
            and len(x["h14_proposals"]) == 4
            and all(x["h14_proposals"][k] == "ADMITTED" and y["h14_proposals"][k] == "REFUSED"
                    for k in x["h14_proposals"]), "expected refusal boundary changed")
    common = set(x["refused"]) & set(y["refused"])
    require(len(common) == 12 and all(x["refused"][k] == y["refused"][k] for k in common),
            "different common refusal")
    return {
        "schema": "parity-derived-test-v1", "status": "HOLD", "financial_parity": "UNTESTED",
        "operational_authority": [], "input_review_sha256": REVIEW,
        "admission_source_sha256": sha256((HERE / "admission.py").read_bytes()).hexdigest(),
        "journey_source_sha256": sha256((HERE / "journey.py").read_bytes()).hexdigest(),
        "distinct_disposable_origins": 3, "distinct_keys_and_actual_roots": True,
        "identical_X_runs": 2, "X_Y_matched_heights": [0, 13],
        "X_Y_common_rejections": len(common),
        "differences": sorted(x["h14_proposals"]),
        "X": x, "Y": y,
    }


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1)
    print(json.dumps(run(parser.parse_args()), indent=2, sort_keys=True))
    sys.exit(3)
