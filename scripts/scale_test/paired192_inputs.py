"""Frozen inputs for #184 (7657402867). Generates no signatures or performance scores."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import argparse
import csv
import io
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sustained_audit as audit
import sustained_compare as crosscheck
from sustained_192 import S, b, require

s = audit.s
HERE = Path(__file__).resolve().parent
ROOT = HERE / "receipts" / "sustained192"
REPEATS = ("J", "K", "L")
SEEDS = tuple("sustained192-same-" + letter for letter in REPEATS)
ORDER = tuple((r, (r + j) % 3) for r in range(3) for j in range(3))
IDLE = 30 * S
NAMES = tuple(f"v{i:03d}" for i in range(192))
PINS = {
    **s.BASE_PINS,
    "sustained_192.py": crosscheck.PROGRAM,
    "sustained_audit.py": "b2d005618f3ebd8eb502bb21bf0fcb2eb040039df1f1ad3871339d23e16554f8",
    "sustained_compare.py": "c513a5d50ce05f49abd0b362d5a17d5ccc4ad62f43a3947fd15251be87574f3b",
    "busy_report.py": "df4c6a77d5298bae4b3b5d27e696046d3db65e76efe82007b5d7b9b0f6e9ca6b",
    "pool_report.py": "bd8f3122e6c74fd5991ce45e4998f2b90102c8a6b74c2526386a4056482cb4df",
}


def roles(profile, slot):
    """Membership is a partition of one roster. Never derive signing keys from a role."""
    require((profile.pools, profile.members) in s.CASES and 0 <= slot < profile.pools, "bad slot")
    return NAMES[slot * profile.members:(slot + 1) * profile.members]


def roster():
    return [(name, s.h.c.codec.digest("committee-rehearsal-operator", name)) for name in NAMES]


@contextmanager
def paired(cpu):
    """Use only inside the dedicated single-history worker or its offline auditor."""
    require(type(cpu) is int and cpu >= 0, "invalid processor")
    require(all(b.digest(HERE / k) == digest for k, digest in PINS.items()), "harness drift")
    with (patch.object(s, "SEEDS", SEEDS), patch.object(s, "position", lambda rep, arm: cpu),
          patch.object(b.Screen, "roles", roles)):
        yield


def schedule():
    """The CPU number is bound to the reservation later. These hashes are host independent."""
    histories, common = [], {}
    with paired(0):
        for rep, arm in ORDER:
            n, m = s.CASES[arm]
            profile = b.Screen(n, m, 160)
            groups = [profile.roles(slot) for slot in range(n)]
            require(sum(groups, ()) == NAMES, "wrong roster")
            plan = s.declaration(rep, arm)
            for cell in range(len(s.CELLS)):
                for warm in (False, True):
                    trace, span = s.trace(n, rep, cell, warm)
                    pattern = [(kind, due) for kind, slot, due in trace]
                    key = (rep, cell, warm)
                    require(common.setdefault(key, pattern) == pattern, "different paired inputs")
                    require(len(pattern) == (12 if warm else 200 if cell in (0, 3) else 400), "trace size")
                    require(plan["cells"][cell]["warm" if warm else "measured"] == b.pin(trace), "input hash")
            histories.append(dict(seed=plan["seed"], draw=plan["draw"], arm=arm, pools=n, members=m,
                                  groups=b.pin(groups), cells=plan["cells"]))
    return dict(scope="unscored input commitments only", registration=7657402867, program=PINS,
                source=b.BASE, wheel=b.WHEEL, provider=b.PROVIDER, roster=b.pin(roster()),
                cases=s.CASES, measured_ns=sum(c["span_ns"] for h in histories for c in h["cells"]),
                idle_ns_each=IDLE, min_saving_percent=5, limits=s.LIMITS, histories=histories)


def sizing():
    """Use the pinned prior receipts only to size an allocation. Never rank their layouts here."""
    path = ROOT / "isolated" / "histories.csv"
    require(b.digest(path) == "32cf5afbe36241051a4568f40b793bb1d888c8eab3351beb177e156b8b5eaf0b",
            "unrecognized capacity evidence")
    rows = list(csv.DictReader(io.StringIO(path.read_text())))
    elapsed = [round(float(x["wall"]) * 10**6) for x in rows]
    total = sum(elapsed) + len(rows) * IDLE // 1000
    high = 3 * sum(max(t for t, row in zip(elapsed, rows) if row["layout"] == name)
                   for name in crosscheck.LAYOUTS) + len(rows) * IDLE // 1000
    return dict(scope="planning estimates only", measured_histories_us=sum(elapsed),
                prior_plus_idle_us=total, excess_over_six_hours_us=total - 21600 * 10**6,
                three_times_each_slowest_plus_idle_us=high,
                largest_prior_public_history_bytes=max(int(x["history"]) for x in rows))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("wheel", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    b.verify_install(args.wheel, Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    doc = schedule()
    args.destination.mkdir()
    for name, obj in (("schedule", doc), ("sizing", sizing())):
        path = args.destination / f"{name}.json"
        s.write(path, obj)
        print(b.digest(path), path.name)


if __name__ == "__main__":
    main()
