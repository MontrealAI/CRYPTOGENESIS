"""Read #184 installed shared-proof archives. No signer, peer or network access.

Use Python 3.12+ and OpenSSL 3.5+, python3 -I -B sovereign.py --smoke-zip FILE.
For other runs point --native at the exported native/ directory and --wheel
at the already pinned 1.1.0 wheel. Application duties alone are counted here.
"""
import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = "9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e"
TREE = "570e9654cee342a214a0eb1c9beb7fea059ccf9c"
WHEEL = "db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc"
SMOKE = "638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0"
FAMILIES = {"ml-dsa-65", "slh-dsa-sha2-128f"}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def unique(pairs):
    out = dict(pairs)
    require(len(out) == len(pairs), "duplicate JSON member")
    return out


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def check_team(workers, eligible, resulting, height, tip, previous):
    require(workers.keys() == eligible, "different runtime roster")
    pids = {r: w["pid"] for r, w in workers.items()}
    require(all(type(pid) is int and pid > 0 for pid in pids.values())
            and len(set(pids.values())) == len(eligible)
            and (previous is None or previous == pids), "worker absent, reused or replaced")
    for role, worker in workers.items():
        require(worker["height"] == height and worker["tip"] == tip
                and worker["active"] is (role in resulting), "worker outside common position")
    return pids


def tally(assigned, included, outbox, unreadable, missing):
    """Call only after replaying the seal and validating every exported vote."""
    done = included | outbox
    require(done <= assigned and unreadable <= assigned and not unreadable & outbox,
            "inconsistent outbox or unscheduled vote")
    require(missing == sorted(assigned - done), "inconsistent missing votes")
    return {r: dict(assigned=1, performed=int(r in done), included=int(r in included),
                    missed=int(r not in done and r not in unreadable),
                    unknown=int(r not in done and r in unreadable)) for r in assigned}


def replay(native, n, first, last, epochs):
    from qualification.consensus_scale_ramp import checkpoint
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    from qualification.validator_certificate_duties import read_archive
    from cryptogenesis import native_committee_handoff as election

    genesis, fetch = read_archive(native, "component")
    chain = StandardNativeLedger(genesis)
    require(chain.committee_test and genesis["native_asset"]["symbol"] == "TEST"
            and genesis["launch_profile"] == "pq-only-valueless-v1", "expected private TEST")
    report = read(native / "report.json")
    window = read(native / "duty-coverage.json")
    plan = read(native / "rotation-preflight.json")
    eligible = {f"seat-{i}" for i in range(n)}
    require(report["peer_instances"] == n and report["shared_runtime_code"] is True
            and report["shared_public_proofs"] is True and report["hosts"] == report["administrators"] == 1
            and report["source"] == SOURCE and report["tree"] == TREE
            and report["scope"] == "valueless local TEST on one host and administrator",
            "incorrect source, topology or scope")
    require(1 < first <= last and first == window["start_after_height"] + 1 and last == window["end_height"]
            and report["duty_coverage"] == window and plan["chain_id"] == chain.chain_id
            and plan["generated_at_ms"] <= window["start_utc_ms"] < window["end_utc_ms"]
            and plan["eligible"] == window["common_synchronized"] == sorted(eligible)
            and len(plan["rotations"]) == epochs == plan["last_epoch"] == window["last_selection_epoch"]
            == window["selection_epoch_limit"] and not plan["missing"], "window or schedule mismatch")
    schedule = {r["height"]: r for r in plan["rotations"]}
    require([r["epoch"] for r in plan["rotations"]] == list(range(1, epochs + 1))
            and len(schedule) == epochs and plan["rotations"][-1]["height"] == last
            and plan["rotations"][1]["height"] + 4 == first, "incomplete rotations")
    require(sorted(p.name for p in (native / "duties").glob("*.json"))
            == [f"{h:08d}.json" for h in range(first, last + 1)], "noncontiguous duty export")
    terminal = read(native / "terminal-checkpoint.json")
    require(terminal["height"] == len(report["blocks"]) == last + 3, "incomplete lifecycle")
    totals = {r: Counter() for r in sorted(eligible)}
    committees = Counter()
    previous = None
    observed = window["start_utc_ms"]
    with (native / "local-runtime-samples.jsonl").open("rb") as stream:
        for h, (line, logged) in enumerate(zip(stream, report["blocks"], strict=True), 1):
            sample = json.loads(line, object_pairs_hook=unique)
            seal = fetch(chain, h)
            advanced = verify_certified(chain, seal)
            block = seal["native_block"]
            before = set(chain._state["validators"])
            after = set(advanced._state["validators"])
            require(sample["height"] == logged["height"] == h and sample["tip"] == advanced.tip
                    and checkpoint(advanced) == logged["checkpoint"]
                    and logged["outgoing"] == sorted(before) and logged["resulting"] == sorted(after),
                    f"sample or ledger mismatch at {h}")
            old_epoch = chain._state[election.FIELD]["selection_epoch"]
            new_epoch = advanced._state[election.FIELD]["selection_epoch"]
            if h in schedule:
                require(new_epoch == old_epoch + 1 and schedule[h] == dict(
                    epoch=new_epoch, height=h, outgoing=sorted(before), incoming=sorted(after),
                    tip=advanced.tip), f"election mismatch at {h}")
            else:
                require(new_epoch == old_epoch and before == after, f"unscheduled change at {h}")
            if first <= h <= last:
                require(observed <= sample["observed_at_ms"] <= window["end_utc_ms"], "sample timing")
                observed = sample["observed_at_ms"]
                previous = check_team(sample["runtimes"], eligible, after, h, advanced.tip, previous)
                row = read(native / "duties" / f"{h:08d}.json")
                certificate = block["certificate"]
                require(before <= eligible and row["height"] == h and row["parent"] == chain.tip
                        and row["proposal"] == advanced.tip and row["scheduled"] == sorted(before)
                        and row["included"] == sorted(certificate) == logged["application_signers"]
                        and len(certificate) == chain.quorum
                        and all(set(sigs) == FAMILIES for sigs in certificate.values()),
                        f"duty or quorum mismatch at {h}")
                for role, signatures in row["performed_outbox"].items():
                    require(set(signatures) == FAMILIES, "missing signature family")
                    chain.validate_vote(block["body"], dict(validator=role, block_id=advanced.tip,
                                                            signatures=signatures))
                votes = tally(before, set(certificate), set(row["performed_outbox"]),
                              set(row["outbox_unreadable"]), row["without_matching_application_duty"])
                for role, counts in votes.items():
                    totals[role].update(counts)
                committees[f"{chain.quorum}/{len(before)}"] += 1
            chain = advanced
    require(checkpoint(chain) == terminal == report["checkpoint"], "terminal checkpoint mismatch")
    for label, field in [("scheduled", "assigned"), ("performed", "performed"), ("certificate_included", "included")]:
        require(window[label] == sorted(r for r, v in totals.items() if v[field]), "identity mismatch")
    return dict(scope="application votes and sampled synchronization only", comparison_credit=False,
                source=SOURCE, wheel_sha256=WHEEL, first=first, last=last, terminal=terminal,
                quorum_by_height_count=dict(committees), identities=n,
                all_performed=all(v["assigned"] and v["assigned"] == v["performed"] for v in totals.values()),
                totals={k: sum(v[k] for v in totals.values()) for k in
                        ("assigned", "performed", "included", "missed", "unknown")}, per_identity=totals)


def extract_checked(archive, digest, destination):
    with archive.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == digest, "wrong pinned file")
        stream.seek(0)
        with ZipFile(stream) as package:
            package.extractall(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke-zip", type=Path)
    mode.add_argument("--native", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--identities", choices=(7, 25, 37, 64, 100), type=int)
    for name in ("first", "last", "epochs"):
        parser.add_argument("--" + name, type=int)
    args = parser.parse_args()
    require(sys.flags.isolated and __debug__, "use python3 -I without optimization")
    with TemporaryDirectory() as folder:
        base = Path(folder)
        options = [args.wheel, args.identities, args.first, args.last, args.epochs]
        if args.smoke_zip:
            require(all(v is None for v in options), "fixed historical profile")
            extract_checked(args.smoke_zip, SMOKE, base)
            native = base / "smoke/native"
            wheel, n, first, last, epochs = base / "cryptogenesis_omega-1.1.0-py3-none-any.whl", 7, 15, 44, 12
        else:
            require(all(v is not None for v in options), "pin wheel, identities, first, last and epochs")
            native = args.native
            wheel, n, first, last, epochs = options
        extract_checked(wheel, WHEEL, base / "lib")
        sys.path.insert(0, str(base / "lib"))
        result = replay(native, n, first, last, epochs)
        if args.smoke_zip:
            result["historical_smoke_sha256"] = SMOKE
        print(json.dumps(result, indent=2, sort_keys=True))
        if not result["all_performed"]:
            raise SystemExit(2)


if __name__ == "__main__":
    main()
