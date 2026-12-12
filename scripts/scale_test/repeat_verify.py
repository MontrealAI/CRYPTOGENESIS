"""Recompute #184 TEST comparisons. Optionally replay every public native block.

Trust the inventory SHA-256 from the docket. Use the matching isolated installed
wheel and provider. Never provide a signer or extract non-public files.
"""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import file_digest
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cryptogenesis import ledger
from qualification.validation_transcendence import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import repeat_cost as trial
from repeat_cost import base, b, S

OLD = HERE/"receipts"/"linked-jobs"
ROOT = HERE/"receipts"/"job-repeats"
ORIGINAL = "1db15aa81f45b25802d29da70bd45b6c031875f85237867f9d923cd54370d559"
HISTORIC = {"old-1d7d537":"cost", "old-baf876c":"bound"}


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def unpack(path, directory, *, histories=False):
    pattern = (r"(geneses\.json|order\.json|[01]-[1-9][0-9]{0,2}\.z)" if histories
               else r"(control|extended[12]|short|bound|old-[a-f0-9]{7})/[a-z0-9-]+\.json")
    with ZipFile(path) as archive:
        items = archive.infolist()
        require(0 < len(items) <= 600 and sum(x.file_size for x in items) < 140*1024**2,
                "wrong archive size")
        for x in items:
            require(re.fullmatch(pattern, x.filename) and x.file_size < 16*1024**2, "unexpected member")
            loc = directory/x.filename
            loc.parent.mkdir(exist_ok=True)
            with loc.open("xb") as out:
                out.write(archive.read(x))


def signed(path, arm):
    """Replay from an empty ledger with both signature suites and no signer inputs."""
    ref = arm["history"]
    require(path.name == ref["name"] and path.stat().st_size == ref["bytes"] and
            sha(path) == ref["sha256"], "incorrect TEST archive")
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        unpack(path, root, histories=True)
        require(len(list(root.iterdir())) == len(read(root/"order.json"))+2, "unexpected public object")
        # Use the sequential original index as an additional implementation check.
        genesis = read(root/"geneses.json")
        index = trial.busy.Index(root, genesis)
        rows = []
        for i, h in read(root/"order.json"):
            require(type(i) is type(h) is int and i in (0, 1) and 0 < h <= 268, "invalid slot or height")
            index.update(i,h)
            chain = index.history._sources[i]
            if 27 < h < arm["replay"]["checkpoints"][i]["height"]:
                obj = root/f"{i}-{h}.z"
                block, *_ = trial.read_item(root, (i,h))
                actions = [x["body"]["payload"] for x in block["body"]["transactions"]]
                require(len(actions) == arm["width"] and len({x["action"] for x in actions}) == 1,
                        "different workload")
                rows.append([i,h,chain.tip,sha(obj),actions[0]["action"],[x["input"]["job"] for x in actions]])
        chains = [index.history._sources[i] for i in (0,1)]
        payouts = set()
        for i, chain in enumerate(chains):
            for wave in range(base.WAVES):
                for k, terms, inputs in trial.tasks(i, wave):
                    name = terms["job"]
                    job = chain._state["compute"]["jobs"][name]
                    delivery = dict(job=name, spec=terms["spec"],
                                    evidence=trial.codec.digest("sort-answer-v1", sorted(inputs)))
                    require(name not in payouts and job["sponsor"] == f"sponsor-{k}" and
                            all(job[key] == value for key, value in terms.items() if key != "job") and
                            job["evidence"] == delivery["evidence"] and
                            job["verdict"] == trial.codec.digest("sort-check-v1", delivery),
                            "incorrect obligation or evidence")
                    payouts.add(name)
        evidence = arm["replay"]
        require(index.hashes.hexdigest() == evidence["digest"] and b.pin(sorted(rows)) == evidence["blocks_sha256"]
                and len(payouts) == evidence["verified_payouts"] and
                [trial.c.checkpoint(x) for x in chains] == evidence["checkpoints"] and
                base.audit([trial.SimpleNamespace(chain=x) for x in chains], index.history.registry) == arm["totals"],
                "native history does not match measured payouts")
        return dict(archive=ref, blocks=len(index.order), payouts=len(payouts), totals=arm["totals"])


def arm_data(folder, mode, width, *, pinned, old=False):
    key = f"{mode}-{width}"
    arm = read(folder/f"{key}.json")
    require((arm["mode"],arm["width"]) == (mode,width), "different arm")
    rows, paid = [], []
    for wave in range(base.WAVES):
        sample = read(folder/f"{key}-wave{wave}.json")
        lanes = sample["lanes"]
        require(len(lanes) == 2, "missing lane")
        overlap = min(p[-1]["payout_ns"] for _,p in lanes)-max(p[0]["begin_ns"] for _,p in lanes)
        require(sample["overlap_ns"] == max(0, overlap) and (mode == "parallel") == (overlap > 0),
                "different overlap")
        for i,(blocks, outcomes) in enumerate(lanes):
            require(len(blocks)*width == 10 and len(outcomes) == 2 and
                    all((r["wave"],r["slot"]) == (wave,i) for r in blocks+outcomes), "incorrect lane")
            for row in blocks:
                require(row.get("logical_cpu") == (7+i if pinned else None) and
                        all(row["sign_"+k] == 13+width and row["relay"]["check_"+k] >= 4+width
                            for k in ledger.PQ_ONLY_ALGORITHMS), "missing signature or relay verification")
                if not old:
                    require(row["stage_ns"] >= row["ready_to_seal_ns"] >=
                            row["admission_ns"]+row["envelopes_ns"]+row["block_ns"] and
                            (row.get("helper_cpu_ns",0)>0) == (width == 2), "inconsistent phase clocks")
            rows.extend(blocks)
            paid.extend(outcomes)
    replay = arm["replay"]
    total, stats = arm["totals"], arm["resources"]
    require(total == replay["totals"] and total["supply"] == total["spendable"] == 120000 and
            total["application_escrow"] == total["in_transit"] == 0 and
            total["entitlements"] == dict(settled=2,refunded=2,pending=0,cancelled=0,claimed=0) and
            len(arm["exits"]) == len(replay["checkpoints"]) == 2 and
            all((a["tip"],a["height"]) == (z["tip"],z["height"]) for a,z in
                zip(arm["exits"],replay["checkpoints"])), "ownership or checkpoint mismatch")
    require(stats["journal_count"] == 4*len(rows) and stats["journal_bytes"] > 0 and
            sum(r["relay"]["raw_bytes"] for r in rows) == stats["relay_bytes"] and
            base.breakdown(rows) == arm["breakdown"], "incorrect cost or journals")
    score = base.score(rows,paid,width,stats["cpu_ns"],arm["recovery_ns"])
    require(score == arm["score"], "wrong score")
    if not old:
        require(trial.extra(rows, paid, score, stats["cpu_ns"], arm["total_cpu_ns"]) == arm["extra"]
                and replay["blocks_sha256"] == trial.bind_rows(rows) and replay["verified_payouts"] == len(paid),
                "keyless payout binding or cost differs")
    return arm


def verify(folder, wheel, histories=None):
    profile = folder.name
    old = profile in HISTORIC
    trial.configure("short" if old else profile)
    if old:
        expected = read(OLD/HISTORIC[profile]/"plan.json")
        expected["cpus"] = [7,8]
        if "logical_cpus_by_slot" in expected:
            expected["logical_cpus_by_slot"] = [7,8]
        pinned = "logical_cpus_by_slot" in expected
    else:
        expected = json.loads(b.encode(trial.plan([7,8],wheel)))
        pinned = expected["pin"]
    require(read(folder/"plan.json") == expected, "schedule, funding, build, or resources changed")
    summary = read(folder/"summary.json")
    require(summary["evidence"] == {p.name:sha(p) for p in folder.iterdir() if p.name != "summary.json"}
            and summary["promotion"] is False and summary["live_credit"] == 0, "changed measurements")
    arms = [arm_data(folder,m,w,pinned=pinned,old=old) for m,w in base.ORDER]
    result = (base.assess if old else trial.assess)(arms)
    require(result == summary["comparison"], "different gates")
    signed_results = []
    if histories is not None and not old:
        for arm in arms:
            signed_results.append(signed(histories/f'{profile}-{arm["mode"]}-{arm["width"]}.zip', arm))
    return dict(comparison=result, native=signed_results, payouts=sum(a["score"]["confirmed"] for a in arms))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--inventory-sha256", required=True)
    parser.add_argument("--histories", type=Path, help="unpacked signer-free archives, all fourteen ZIPs")
    args = parser.parse_args()
    require(sha(ROOT/"inventory.json") == args.inventory_sha256, "wrong inventory")
    inventory = read(ROOT/"inventory.json")
    require(inventory == {p.name:sha(p) for p in ROOT.iterdir() if p.name != "inventory.json"}, "changed evidence")
    decision = read(ROOT/"decision.json")
    wheel = decision["wheel_sha256"]
    with redirect_stdout(sys.stderr):
        trial.useful_regression.check(args.wheel, wheel)
    require(b.digest(trial.os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]) == b.PROVIDER,
            "different library")
    checks = {}
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        unpack(ROOT/"measurements.zip",folder)
        require({x.name for x in folder.iterdir()} == set(trial.PROFILES) | set(HISTORIC), "missing comparison")
        for name in (*HISTORIC,*trial.PROFILES):
            checks[name] = verify(folder/name,wheel,args.histories)
    require(all(x["native"] or not args.histories or name in HISTORIC for name,x in checks.items()),
            "missing signed outcome replay")
    witness = read(ROOT/"witness.json")
    original = read(OLD/"keyless49.json")
    require(all(witness[k] == original[k] for k in ("checkpoints","jobs","terminal","balances","payout_receipts"))
            and witness["live_credit"] == 0 and not witness["fault_clock_started"]
            and len(witness["refused"]) == 6 and sha(ROOT/"witness.json") == read(ROOT/"49-measure.json")["receipt_sha256"],
            "wrong reordered proof cut or scope")
    users = read(ROOT/"firstuse.json")
    agent = read(ROOT/"clients.json")
    require(users["wheel_sha256"] == wheel and users["human_participants"] == 0 and len(users["events"]) == 48
            and users["operator"]["retired"]["eligible"] is False and not agent["human_acceptance"]
            and [t["case"] for t in agent["traces"]] == ["en","fr","agent"]
            and all(t["audit"]["balances"] == agent["traces"][0]["audit"]["balances"] for t in agent["traces"]),
            "different automation outcome")
    print(json.dumps(dict(comparisons=checks, human_credit=0, live_credit=0, launch_credit=0),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
