"""Read a retained two-pool TEST forecast and exercise the real file barriers offline.

No election is drawn. No site authority, deployment, worker startup, network
operation, enrollment, live result or pilot credit. Only disposable public
forecasts may be used here. All reservations and owner labels are synthetic.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import wallet
from qualification.federation_schedule import Profile
from qualification.validation_transcendence import require

if __package__:
    from . import site_preflight as site
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import site_preflight as site


def check(root, source, tree, forecast_pin):
    raw = (root / "forecast.json").read_bytes()
    require(sha256(raw).hexdigest() == forecast_pin, "changed fixture")
    forecast = wallet.read_json(root / "forecast.json")
    profile = Profile(**forecast["profile"])
    require(profile in (Profile(2), Profile(2, members=49)) and forecast["preflight_pass"] is True and forecast["live_performers"] == 0
            and forecast["launch_authorized"] is False and len(forecast["pools"]) == 2,
            "expected a complete two-pool offline forecast")
    groups, draws = [], []
    for i, row in enumerate(forecast["pools"]):
        directory = root / f"domain-{i}"
        for name, field in (("members.json", "members_sha256"), ("rotation-preflight.json", "schedule_sha256")):
            require(sha256((directory / name).read_bytes()).hexdigest() == row[field], "changed forecast material")
        groups.append(dict(genesis=wallet.read_json(directory / "unbound.json"),
                           members=wallet.read_json(directory / "members.json"),
                           source=source, tree=tree, profile=forecast["profile"]))
        draws.append(wallet.read_json(directory / "rotation-preflight.json"))
        require(draws[-1]["chain_id"] == row["chain_id"] and row["slot"] == i, "changed fixture slot")
    # Only emulate public drop semantics. Deliberately omit every live admission receipt.
    fp = site.cap.fingerprint
    start = min(d["generated_at_ms"] for d in draws)
    end = site.pool.now() + 30000
    plan = dict(source=source, tree=tree, profile=forecast["profile"], run_id="offline-schedule-test",
                valid_from_ms=start, expires_ms=end, clock_uncertainty_ms=0)
    if profile.members == 49 and all("exit" in d for d in draws):
        plan["contract"] = {"fixture": "projected-exit"}
    pin = fp(plan)
    slots = [dict(slot=i, reservation_sha256=fp(["fixture", i]), measured_at_ms=start,
                  measurement_valid_until_ms=end) for i in range(2)]
    with TemporaryDirectory() as temp:
        root = Path(temp)
        transport = root / "exchange"
        transport.mkdir()
        def worker(i):
            dest = root / f"capture-{i}"
            dest.mkdir()
            exchange = site.SiteExchange(transport, plan, pin, profile, slots, i, dest)
            require(exchange.barrier("enroll.json", groups[i]) == groups, "membership changed in transit")
            require(exchange.barrier("schedule.json", draws[i]) == draws, "draw changed in transit")
            return wallet.read_json(dest / "site-ready.json")
        with ThreadPoolExecutor(max_workers=2) as workers:
            a, b = workers.map(worker, range(2))
        require(a["manifest"] == b["manifest"] and a["confirmations"] == b["confirmations"],
                "different preflight views")
        try:
            site.SiteExchange(transport, plan, pin, profile, slots, 0, root)
        except FileExistsError:
            pass
        else:
            raise ValueError("a slot could be opened twice")

    refused = ["duplicate_slot"]
    for name in ("wrong_chain", "missing_epoch", "shifted_height", "stale_draw", "cross_slot_identity",
                 "expired_measurement", "mixed_tree", "absent_confirmation", "divergent_manifest"):
        packets, schedules, assignments, replies = deepcopy((groups, draws, slots, a["confirmations"]))
        if name == "wrong_chain":
            schedules[1]["chain_id"] = schedules[0]["chain_id"]
        elif name == "missing_epoch":
            schedules[1]["rotations"].pop()
        elif name == "shifted_height":
            schedules[0]["rotations"][50]["height"] -= 1
        elif name == "stale_draw":
            schedules[0]["generated_at_ms"] = start - 1
        elif name == "cross_slot_identity":
            packets[1]["members"][1]["credentials"] = packets[0]["members"][1]["credentials"]
        elif name == "expired_measurement":
            assignments[1]["measurement_valid_until_ms"] = start
        elif name == "mixed_tree":
            packets[1]["tree"] = "f" * 40
        elif name == "absent_confirmation":
            replies.pop()
        else:
            replies[1]["manifest_sha256"] = "a" * 64
        try:
            manifest = site.schedules(plan, pin, profile, assignments, packets, schedules)
            site.agreement(manifest, replies)
        except ValueError:
            refused.append(name)
        else:
            raise ValueError(f"accepted {name}")
    return dict(scope="Offline TEST schedule exchange with synthetic slots. No real site or launch credit.",
                forecast_sha256=forecast_pin, forecast_source=source, forecast_tree=tree,
                schedule_sha256=[row["schedule_sha256"] for row in forecast["pools"]],
                accepted_views=2, distinct_fixture_members=profile.pools*profile.members,
                confirmed_disjoint_handoffs=2, planned_duties_per_pool=profile.count, epochs_per_pool=profile.epochs,
                first_duty_height=draws[0]["rotations"][2]["height"]-1,
                last_duty_height=draws[0]["rotations"][-1]["height"],
                refused=refused, launch_authorized=False, live_performers=0, sites_authenticated=0, trials_credited=0)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--forecast-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.directory, args.source, args.tree, args.forecast_sha256), sort_keys=True, indent=2))
