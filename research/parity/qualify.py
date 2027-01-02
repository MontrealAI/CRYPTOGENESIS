"""Offline #429 evidence run. 3 = measured HOLD. Errors are not evidence."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "e7dff542e8914a838584ff612ef77c0d77f77ae0"
REVIEW = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"
INVENTORY = "12f1f5030fdf9f678c6df702c8b2f3253551bf2174d848cfd0dad2df52944d42"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def rows(path, delimiter=","):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def crosswalk(m, areas):
    ids = {}
    for line in (HERE / "cases.txt").read_text().splitlines():
        prefix, *columns = line.split()
        for i, topic in enumerate(columns, 1):
            key = f"{prefix}{i:02}"
            require(key not in ids and topic in areas, "invalid case mapping")
            ids[key] = topic
    require(m["pins"]["package"] == REVIEW and len(ids) == 120 and
            set(ids) == {v["case_id"] for v in m["cases"]}, "edition or case drift")
    result = []
    for collection, key, title, size in (("clauses", "clause", "title", 205), ("schedules", "id", "title", 30),
                                         ("cases", "case_id", "subject", 120)):
        records = m[collection]
        require(len(records) == len({x[key] for x in records}) == size, "register length")
        for row in records:
            require(row["disposition"] == "HOLD", "unexpected formal decision")
            refs = row["resolved_cases"] if key == "clause" else row["references"] if key == "id" else [row[key]]
            domains = sorted({ids[case] for case in refs}) or ["text"]
            result.append(dict(kind=collection, id=row[key], title=row[title], formal="HOLD",
                               cases=refs, areas=domains, required=row.get("minimum_demonstration", ""),
                               findings=sorted({f for d in domains for f in areas[d]["findings"]})))
    return result


def verify(matched, native, history):
    for r in (matched, history):
        require(r["permissions"] == [] and r["retry"] is False, "unexpected permission")
    require(matched["financial_release"] == "HOLD" and matched["comparison"] == "PASS"
            and len(matched["profiles"]) == 3 and matched["height"] == 13, "ordinary scope")
    r = matched["steps"]
    require(len(r) == len({v["case"] for v in r}) == 43 and
            Counter(v["result"] for v in r) == {"ACCEPT": 1, "REJECT": 26, "FINAL": 13,
              "PREVIEW_ACCEPTED_R311_HOLD": 1, "FOUND_ONCE": 1, "UNRESOLVED_NO_RETRY": 1}, "ordinary outcomes")
    require([x["height"] for x in r if x["result"] == "FINAL"] == list(range(1, 14)), "certificate gap")
    require(all(sum(x["balances"].values()) == 10**18 for x in r), "supply")
    require(r[-1]["balances"]["fees"] == 49 and sum(r[-1]["balances"]["pay-"+str(i)] for i in range(4)) == 23
            and r[-1]["mandates"]["treasury"] == 200 and r[-1]["fee_fraction"] == 9976, "fee split")
    require(Counter(matched["draft"].values()) == {"COMPONENT_ONLY": 4, "REFUSE": 29}, "draft evidence")
    require(native["financial_parity"] == "UNTESTED" and native["operational_authority"] == []
            and native["input_review_sha256"] == REVIEW and native["status"] == "HOLD"
            and native["X"]["normalized"][:14] == native["Y"]["normalized"]
            and native["X"]["retirement"] == 14 and native["Y"]["retirement"] is None
            and len(native["differences"]) == 4, "derived profile evidence")
    for proposal in native["differences"]:
        require(native["X"]["h14_proposals"][proposal] == "ADMITTED" and
                native["Y"]["h14_proposals"][proposal] == "REFUSED", "lost adverse finding")
    require(history["verified_height"] == 15 and history["rejected_kinds"] == 37
            and history["reason"] == "NO_ADMITTED_TRANSITION" and history["status"] == "HOLD"
            and history["freshness"] == "UNKNOWN" and len(history["payments"]) == 5
            and history["missing"] == "UNRESOLVED" and history["repeated_read"] == "FINALIZED_IN_PREFIX"
            and history["mandate"]["budget_atoms"] == 0 and history["transition_sha256"] ==
            sha(ROOT/"docs/test-y/transition.json"), "public evidence drift")
    require(matched == read(HERE/"evidence/matched.json") and native == read(HERE/"native/result.json")
            and history == read(HERE/"evidence/checkpoint.json"), "reproduction differs from retained observations")


def build(out):
    private = out/"r311"
    inv, m = read(out/"inventory.json"), read(private/"matrix.json")
    require(sha(out/"inventory.json") == INVENTORY and inv["revision"] == BASE
            and inv["findings"] == read(HERE/"inventory/findings.json"), "inventory mismatch")
    matched, native, history = [read(out/name) for name in ("matched.json", "derived.json", "checkpoint.json")]
    verify(matched, native, history)
    audit, replay = read(private/"audit.json"), read(private/"replay.json")["observation"]
    timeline = rows(private/"timeline.csv")
    require(replay == read(private/"run.json")["observation"]["result"] and replay["tip"] == audit["tip"]
            and replay["height"] == len(timeline) == audit["certificates"] == 67
            and audit["verified"] == {"ml-dsa-65": 580, "slh-dsa-sha2-128f": 580}
            and sum(replay["balances"].values()) == 300 and timeline[7]["action"] == "constitute"
            and [x["mode"] for x in timeline] == ["B"]*7 + ["G"]*60, "detached review replay")
    areas = {}
    for row in rows(HERE/"areas.tsv", "\t"):
        row["findings"] = row["findings"].split()
        row["status"] = "PASS" if row["id"] == "activation" else "HOLD"
        areas[row["id"]] = row
    require(len(areas) == 16 and {i for a in areas.values() for i in a["findings"]} ==
            {i["id"] for i in inv["findings"]}, "missing dimension")
    records = crosswalk(m, areas)
    report = dict(schema="sovereign.parity.review.v1", status="HOLD", authority=[], retry=False,
                  adopted=False, reviewed_release=None, source=BASE, review=REVIEW, inventory=INVENTORY,
                  summary=inv["summary"], packages=inv["packages"], areas=list(areas.values()),
                  findings=inv["findings"], scope="Offline engineering, unsigned R3.11", register=records,
                  historical=history, ordinary=matched, derived=native,
                  separate_review=dict(verified=audit["verified"], certificates=67, transition=8,
                                       total=300, balances=replay["balances"]))
    write(out/"matrix.json", report)
    with (out/"crosswalk.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        for row in records:
            writer.writerow({k: ", ".join(v) if type(v) is list else v for k,v in row.items()})
    return report


def run(args):
    require(sha(args.archive) == REVIEW, "expected the unchanged R3.11 ZIP")
    # Only a matching source tree may be paired with the fixed inventory.
    paths = ["cryptogenesis", "sovereign_compute", "qualification", "scripts", "docs/test-y",
             "research/genesis_test", "research/r2_restoration", "research/restoration_trial"]
    subprocess.run(["git", "--no-replace-objects", "diff", "--exit-code", BASE, "--", *paths], cwd=ROOT, check=True)
    extra = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", *paths], cwd=ROOT)
    require(not extra, "unexpected local sources")
    out = args.out
    require(not out.is_relative_to(ROOT), "keep private evidence outside Git")
    out.mkdir(mode=0o700)
    py = sys.executable
    commands = [
        ("scan.log", 0, [py, "-IB", HERE/"inventory/scan.py", "--output", out/"inventory.json"]),
        ("matched.json", 0, [py, "-IB", HERE/"matched.py", args.wheel, args.stock]),
        ("checkpoint.json", 3, [py, "-IB", HERE/"checkpoint.py", "--runtime", args.runtime, "--wheel", args.wheel]),
        ("derived.json", 3, [py, "-IB", HERE/"native/run.py", "--runtime", args.runtime, "--wheel", args.wheel]),
        ("governance.log", 0, ["sh", ROOT/"research/restoration_trial/offline311.sh", args.wheel,
                               args.archive, out/"r311"])]
    def execute(job):
        target, expected, cmd = job
        with (out/target).open("xb") as f:
            result = subprocess.run(cmd, cwd=ROOT, stdout=f)
        require(result.returncode == expected, "unexpected exit from " + target)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as jobs:
        list(jobs.map(execute, commands[::-1]))
    return build(out)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "runtime", "wheel", "stock", "out"):
        p.add_argument("--"+name, type=lambda s: Path(s).resolve(), required=True)
    result = run(p.parse_args())
    print("HOLD | 205 clauses, 30 schedules, 120 cases | 4 divergent proposals | no authority")
    raise SystemExit(3)
