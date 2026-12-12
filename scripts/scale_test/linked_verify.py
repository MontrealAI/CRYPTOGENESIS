"""Recheck #184 measurements and replay signed public TEST cuts without a signer.

Use installed Python -IB. Pin inventory.json from the docket, separately from
the evidence directory. Production, real-site and participant credit are zero.
"""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification.validation_transcendence import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import linked_192 as c1
import linked_cost as cost
import linked_federation as federation
import useful_regression
import useful_readback


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def measurements(directory, wheel, provider, pinned):
    long_pair = directory.name == "long"
    cost.select_profile(long_pair)
    cpus = [7, 8] if long_pair else [0, 1]
    plan = read(directory/"plan.json")
    require(plan["seed"] == cost.SEED and plan.get("test_per_role", 150) == cost.OPENING, "wrong funding")
    summary = read(directory/"summary.json")
    require(summary["evidence"] == {p.name: sha(p) for p in directory.glob("*.json") if p.name != "summary.json"}
            and not summary["promotion"] and summary["live_credit"] == 0, "changed measurement file")
    require(plan["cpus"] == cpus and plan["wheel"] == wheel and plan["provider"] == provider and
            plan["order"] == list(map(list, cost.ORDER)) and plan["policy"] == cost.POLICY and
            plan.get("logical_cpus_by_slot") == (cpus if pinned else None) and
            plan["limits"] == cost.LIMITS and plan["step_ns"] == cost.STEP and plan["waves"] == cost.WAVES
            and plan["offer_sha256"] == cost.b.pin([list(cost.tasks(i, w))
                                                  for w in range(cost.WAVES) for i in (0, 1)]),
            "changed workload, CPU budget or execution policy")
    arms, metrics = [], {}
    for mode, width in cost.ORDER:
        key = f"{mode}-{width}"
        result = read(directory/(key+".json"))
        rows, paid = [], []
        for wave in range(cost.WAVES):
            raw = read(directory/f"{key}-wave{wave}.json")
            lanes = raw["lanes"]
            require(len(lanes) == 2, "missing service lane")
            overlap = min(p[-1]["payout_ns"] for _, p in lanes)-max(p[0]["begin_ns"] for _, p in lanes)
            require(raw["overlap_ns"] == max(0, overlap) and (mode == "parallel") == (overlap > 0),
                    "concurrency differs")
            for i, (blocks, served) in enumerate(lanes):
                require(len(served) == 2 and len(blocks)*width == 10 and
                        all(r["slot"] == i and r["wave"] == wave for r in blocks+served),
                        "wrong assignment")
                for r in blocks:
                    require(r.get("logical_cpu") == (cpus[i] if pinned else None) and
                            all(r["sign_"+k] == 13+width and r["relay"]["check_"+k] >= 4+width
                                for k in PQ_ONLY_ALGORITHMS), "missing signing or validation")
                rows.extend(blocks)
                paid.extend(served)
        resource = result["resources"]
        replay = result["replay"]
        totals = result["totals"]
        require(totals == replay["totals"] and totals["supply"] == totals["spendable"] == 120000 and
                totals["application_escrow"] == totals["in_transit"] == totals["entitlements"]["pending"] == 0 and
                len(replay["checkpoints"]) == len(result["exits"]) == 2 and
                all((e["tip"], e["height"]) == (h["tip"], h["height"])
                    for e, h in zip(result["exits"], replay["checkpoints"], strict=True)), "replay or exits differ")
        require(resource["journal_count"] == len(rows)*4 and
                resource["relay_bytes"] == sum(r["relay"]["raw_bytes"] for r in rows) and
                cost.breakdown(rows) == result["breakdown"], "accounting differs")
        score = cost.score(rows, paid, width, resource["cpu_ns"], result["recovery_ns"])
        require(score == result["score"], "reported cutoff, tail, cost or recovery differs")
        # Keep deadline misses distinct from drain and from the absolute block gate.
        cutoff = cost.STEP * cost.WAVES
        punctual = [r for r in paid if r["payout_ns"] <= min(cutoff, r["due_ns"] + cost.LIMITS["job_ns"])]
        arms.append(result)
        stage = result["breakdown"]
        phases = [stage[name] for name in cost.job_cohort.STAGES]
        metrics[key] = dict(confirmed=score["confirmed"], by_cutoff=score["cutoff"], on_time=len(punctual),
                            on_time_per_second=len(punctual)*cost.S/cutoff,
                            job_deadline_misses=sum(r["payout_ns"]-r["due_ns"] > cost.LIMITS["job_ns"] for r in paid),
                            block_misses=sum(r["block_ns"] > cost.LIMITS["block_ns"] for r in rows),
                            sign_cpu_ns=sum(p["sign_cpu_ns"] for p in phases),
                            proof_verify_cpu_ns=sum(p["verify_cpu_ns"] for p in phases)+stage["relay"]["verify_cpu_ns"],
                            journal_cpu_ns=sum(p["journal_cpu_ns"] for p in phases),
                            seal_write_cpu_ns=sum(p["seal_write_cpu_ns"] for p in phases),
                            archive_write_cpu_ns=sum(p["archive_write_cpu_ns"] for p in phases),
                            seal_fetch_cpu_ns=sum(p["seal_fetch_cpu_ns"] for p in phases),
                            relay_wait_ns=sum(p["relay_wait_ns"] for p in phases),
                            relay_cpu_ns=stage["relay"]["relay_cpu_ns"], relay_fetch_ns=stage["relay"]["fetch_ns"],
                            queue_p99_ns=score["queue_ns"]["p99"], drain_ns=score["drain_ns"],
                            pending=score["outstanding_by_quarter"], after_drain=score["after_drain"],
                            cpu_ns_per_paid=score["cpu_ns_per_confirmed"],
                            all_phases_cpu_ns_per_paid=result["total_cpu_ns"]/score["confirmed"],
                            block_p99_ns=score["block_ns"]["p99"], job_p99_ns=score["scheduled_ns"]["p99"],
                            relay_bytes=resource["relay_bytes"], growth_bytes=resource["storage_growth_bytes"],
                            cold_ns=result["recovery_ns"], failures=score["flags"])
    require(cost.assess(arms) == summary["comparison"], "changed assessment")
    return dict(arms=metrics, comparison=summary["comparison"])


def signed(root, members, scratch):
    raw = read(root/f"fed{members}.json")
    source = root/("public" if members == 9 else "rotating49")
    archive = scratch/f"replay-{members}.zip"
    with archive.open("xb") as out:
        for part in sorted(source.glob("rotating.zip.*")):
            out.write(part.read_bytes())
    require(archive.stat().st_size == raw["archive_bytes"] and
            raw["profile"]["members"] == members and not raw["stage_pass"] and
            not raw["live_duties"] and not raw["sites_authenticated"] and
            raw["fault"]["valid_votes"] == 3 < raw["fault"]["quorum"] == 4 and
            raw["pending"]["in_transit"] == 24 and raw["after_destination"]["in_transit"] == 7 and
            all(p["fixture_performers"] == members for p in raw["pools"]), "incorrect TEST scope or cut")
    replayed = federation.replay(archive, raw["archive_sha256"])
    require(all(raw[k] == v for k, v in replayed.items()), "different signed terminal cut")
    require({r["job"]:(r["amount"], r["status"], r["payout_count"]) for r in replayed["payout_receipts"]} ==
            {"paid-sort": (17, "final", 1), "declined-sort": (7, "refunded", 0)}, "wrong disposition")
    return dict(archive=raw["archive_sha256"], totals=replayed["terminal"], heads=replayed["checkpoints"])


def clients(root):
    report = read(root/"clients.json")
    en, fr, agent = report["traces"]
    require([r["case"] for r in (en, fr, agent)] == ["en", "fr", "agent"] and
            not report["human_acceptance"] and not report["independent_sites"] and
            report["agent_archive_sha256"] == sha(root/"agent-public.zip") and
            agent["checks"]["owner_retries"] == 6 and agent["checks"]["refusals"] == 4,
            "incorrect authorization or retry observations")
    with TemporaryDirectory() as temporary, ZipFile(root/"agent-public.zip") as z:
        files = ["genesis.json", *(f"stage-{i:04d}.json" for i in range(1, 14))]
        require(sorted(z.namelist()) == files, "unexpected public agent record")
        for name in files:
            require(z.getinfo(name).file_size < 2**21, "oversized agent evidence")
            (Path(temporary)/name).write_bytes(z.read(name))
        view = useful_readback.audit(Path(temporary), agent["audit"]["pin"])
    require(all(view[k] == agent["audit"][k] for k in ("chain_id", "tip", "state_root", "height",
            "stages", "balances", "supply", "fees")) and
            agent["checks"]["txids"] == [s["txid"] for s in view["stages"]] and
            all([s["balances"] for s in r["audit"]["stages"]] ==
                [s["balances"] for s in view["stages"]] for r in (en, fr)), "unmatched journey")
    return dict(stages=view["height"], supply=view["supply"], balances=view["balances"], fees=view["fees"])


def verify(wheel, root, pin):
    require(sha(root/"inventory.json") == pin, "unexpected inventory")
    meta = read(root/"inventory.json")
    actual = {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*")
              if p.is_file() and p != root/"inventory.json" and not p.is_symlink()}
    require(meta["files"] == actual and not any(p.is_symlink() for p in root.rglob("*")), "evidence differs")
    require(all(sha(HERE/name) == value for name, value in meta["runners"].items()),
            "different evidence readers")
    with redirect_stdout(sys.stderr):
        useful_regression.check(wheel, meta["wheel"])
    screen = {name: measurements(root/name, meta["wheel"], meta["provider"], name != "cost")
              for name in ("cost", "bound", "long")}
    cost.select_profile()
    require(c1.schedules() == read(root/"schedule-192.json") and
            {str(n): c1.diagnose(n) for n in (2, 3, 4)} == read(root/"diagnosis-192.json")
            and json.loads(json.dumps(c1.report())) == read(root/"scorecard.json"), "192 readback mismatch")
    before, after = read(root/"ux-errors.json"), read(root/"ux.json")
    ready, retired = (after["operator"][x] for x in ("ready", "retired"))
    require(before["generated_package_pyc"] == 146 and not after["generated_package_pyc"] and
            after["wheel_sha256"] == meta["wheel"] and not after["human_participants"] and
            len(after["events"]) == 48 and ready["eligible"] and not retired["eligible"] and
            ready["payee_balance_test"] == retired["payee_balance_test"] == 12 and
            retired["roster_status"] == "retired", "different first-use control")
    control = read(root/"routes.json")
    require(control["scheduled_c1_offers"] == 0 and not control["live_credit"] and
            [(e["offer"]["route"], len(e["stages"]), e["confirmed"]) for e in control["events"]] ==
            [("local", 5, 1), ("cross", 7, 1)] and control["remote"]["payout_count"] == 1 and
            control["terminal"]["supply"] == control["terminal"]["spendable"] == 120000, "wrong route control")
    with TemporaryDirectory() as tmp:
        signed_jobs = {str(n): signed(root, n, Path(tmp)) for n in (9, 49)}
    return dict(wheel=meta["wheel"], agent=clients(root), public_replay=signed_jobs, local_cost=screen, c1_traces=36,
                scripted_checks=48, live_credit=0, human_participants=0, promotion=False)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("wheel", type=Path)
    cli.add_argument("--inventory-sha256", required=True)
    args = cli.parse_args()
    print(json.dumps(verify(args.wheel, HERE/"receipts"/"linked-jobs", args.inventory_sha256),
                     sort_keys=True, indent=2))
