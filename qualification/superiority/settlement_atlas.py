"""Compare shared-link settlement policies in a bounded, exact-integer Atlas."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from .atlas import AU_METRES, LIGHT_SPEED, REGION_SHARES, STEP, Edge, ceildiv, require


HERE = Path(__file__).parent
PLAN = HERE / "settlement-atlas-plan.json"
MAX_REPORT = 6 * 1024 * 1024
COUNTS = ("domains", "per_step_service", "offered", "local_done", "local_refused", "remote_offered",
          "remote_admitted", "remote_refused", "remote_effects", "remote_acknowledged", "pending",
          "unacknowledged_effects", "peak_pending", "midpoint_pending", "request_bytes", "ack_bytes",
          "connected_wire_budget_bytes")


def anchor(plan, path):
    require(path.stat().st_size <= 512 * 1024, "native demonstration input exceeds its byte budget")
    raw = path.read_bytes()
    pin = plan["native_anchor"]
    require(sha256(raw).hexdigest() == pin["report_sha256"], "native demonstration input differs from the registered hash")
    report = json.loads(raw)
    observations = report["measurement"][pin["profile"]]["observations"]
    require(report["all_exact"] and len(observations) == 2, "native anchor requires two exact measured runs")
    require(all(sum(len(block["transactions"]) for block in row["blocks"]) == 5 for row in observations),
            "native anchor requires five certified economic effects per run")
    durations = [row["batch_whole_worker_wall_ns"] for row in observations]
    service = 5 * STEP * 1_000_000_000 // max(durations)
    require(service > 0, "native anchor rounded to zero")
    return {"certified_effects_per_trial": 5, "worker_durations_ns": durations, "service_per_tick": service,
            "source": pin["source"], "report_sha256": pin["report_sha256"],
            "boundary": "This sensitivity uses the slower of the two observed 2400 ms whole-worker runs."}


def dispatch(available_requests, available_acks, budget, request_size, ack_size, policy):
    if policy == "request-first":
        requests = min(available_requests, budget // request_size)
        return requests, min(available_acks, (budget - requests * request_size) // ack_size)
    require(policy in ("ack-first", "reserve-ack-third"), "unknown settlement transport policy")
    reserve = budget if policy == "ack-first" else budget // 3
    acks = min(available_acks, reserve // ack_size)
    requests = min(available_requests, (budget - acks * ack_size) // request_size)
    return requests, acks + min(available_acks - acks, (budget - requests * request_size - acks * ack_size) // ack_size)


def parameters(population, share, rate, profile, anchor_per_tick):
    people = [population * fraction // 100 for fraction in REGION_SHARES]
    require(sum(people) == population, "population is not represented exactly")
    machines = [count * share // 100 for count in people]
    demand = [machine * rate * STEP + (count - machine) * (STEP // 60)
              for count, machine in zip(people, machines, strict=True)]
    service = profile["domain_service_per_step"]
    domains = [ceildiv(count, 100_000) for count in people]
    if profile["provision"] == "nominal":
        domains = [max(floor, ceildiv(10 * offered, 9 * service)) for floor, offered in zip(domains, demand, strict=True)]
    else:
        service = anchor_per_tick
    capacity = [service * count for count in domains]
    link_bytes = [min(domains[i], domains[(i + 1) % 4]) * profile["wire_bits_per_second"] * STEP // 8 for i in range(4)]
    delay = max(1, ceildiv(profile["distance_au"] * AU_METRES, STEP * LIGHT_SPEED))
    return demand, domains, capacity, link_bytes, delay


def simulate(population, share, rate, profile, ticks, frame, policy, native_service):
    demand, domains, capacity, links, delay = parameters(population, share, rate, profile, native_service)
    down = {int(idx): bounds for idx, bounds in profile["down"].items()}
    bursts = {int(idx): bounds for idx, bounds in profile["bursts"].items()}
    edges = [Edge() for _ in range(4)]
    demand_carry = [0] * 4
    result = dict.fromkeys(COUNTS, 0)
    result.update(domains=sum(domains), per_step_service=sum(capacity))
    for tick in range(ticks):
        connected = [i not in down or not down[i][0] <= tick < down[i][1] for i in range(4)]
        for ex, edge in enumerate(edges):
            if connected[ex]:
                result["remote_acknowledged"] += edge.settle(tick)
        spare, remote = [], []
        for i, mean in enumerate(demand):
            lo, hi, scale = bursts.get(i, (0, 0, 1))
            offered = mean * (scale if lo <= tick < hi else 1)
            n, demand_carry[i] = divmod(offered * profile["remote_basis_points"] + demand_carry[i], 10_000)
            local = offered - n
            finished = min(local, capacity[i])
            result["offered"] += offered
            result["local_done"] += finished
            result["local_refused"] += local - finished
            result["remote_offered"] += n
            remote.append(n)
            spare.append(capacity[i] - finished)
        for dest, free in enumerate(spare):
            edge = edges[(dest + 3) % 4]
            effects = min(edge.inbound, free)
            edge.inbound -= effects
            edge.reply += effects
            edge.executed += effects
            result["remote_effects"] += effects
            spare[dest] -= effects
        for i, edge in enumerate(edges):
            room = capacity[i] * 6 - edge.pending
            n = min(remote[i], spare[i], room)
            require(n >= 0, "attempt to exceed the bounded origin queue")
            edge.outgoing += n
            edge.accepted += n
            result["remote_admitted"] += n
            result["remote_refused"] += remote[i] - n
            if connected[i]:
                req, ack = dispatch(edge.outgoing, edge.reply, links[i], frame["request"], frame["ack"], policy)
                request_bytes, ack_bytes = req * frame["request"], ack * frame["ack"]
                require(request_bytes + ack_bytes <= links[i], "shared link exceeded its budget")
                require(req <= edge.outgoing and ack <= edge.reply, "transport invented an event")
                edge.dispatch(tick + delay, req, ack)
                result["request_bytes"] += request_bytes
                result["ack_bytes"] += ack_bytes
                result["connected_wire_budget_bytes"] += links[i]
            require(edge.accepted == edge.pending + edge.completed and 0 <= edge.pending <= 6 * capacity[i],
                    "outstanding origin accounting differs")
            require(edge.executed == edge.completed + edge.reply + edge.reply_in_flight,
                    "economic effects and acknowledgements differ")
        pending = sum(edge.pending for edge in edges)
        result["peak_pending"] = max(result["peak_pending"], pending)
        if tick == ticks // 2 - 1:
            result["midpoint_pending"] = pending
    result["pending"] = sum(edge.pending for edge in edges)
    result["unacknowledged_effects"] = sum(edge.reply + edge.reply_in_flight for edge in edges)
    return result


def audit(result, population, share, rate, profile, duration, native_service):
    local = result["local_done"] + result["local_refused"]
    n = result["remote_offered"]
    demand, _, _, _, _ = parameters(population, share, rate, profile, native_service)
    bursts = {int(i): counts for i, counts in profile["bursts"].items()}
    expected = sum(offer * (duration + (bursts[i][1] - bursts[i][0]) * (bursts[i][2] - 1)) if i in bursts
                   else offer * duration for i, offer in enumerate(demand))
    require(expected == result["offered"] == local + n, "offered amount fails independent closed-form accounting")
    require(n == result["remote_admitted"] + result["remote_refused"], "remote intake accounting differs")
    require(result["remote_admitted"] == result["remote_acknowledged"] + result["pending"],
            "an admitted effect was lost or released early")
    require(result["remote_effects"] == result["remote_acknowledged"] + result["unacknowledged_effects"],
            "remote effect represented as final too early")
    require(result["request_bytes"] + result["ack_bytes"] <= result["connected_wire_budget_bytes"], "wire totals differ")


def campaign(plan, native):
    groups = product(plan["populations"], plan["machine_shares"], plan["machine_rates"], plan["resource_profiles"])
    profiles = plan["resource_profiles"]
    tasks = [(pop, share, rate, regime, profiles[regime], plan["duration_steps"]) for pop, share, rate, regime in groups]
    confirmation = profiles["correlated-outage"] | plan["confirmation_changes_to_correlated_profile"]
    tasks.extend((pop, share, rate, "confirmation-week", confirmation, plan["one_week_confirmation_steps"])
                 for pop, share, rate in plan["one_week_confirmation"])
    rows, verdicts = [], []
    winners = Counter()
    frame = plan["physical_bytes"]
    lane = native["service_per_tick"]
    for pop, share, rate, profile, inputs, ticks in tasks:
        outcomes = []
        for policy in plan["transport_policies"]:
            result = simulate(int(pop), share, rate, inputs, ticks, frame, policy, lane)
            audit(result, int(pop), share, rate, inputs, ticks, lane)
            outcomes.append(result)
            rows.append([pop, share, rate, profile, ticks, policy, *(str(result[key]) for key in COUNTS)])
        best_ack = max(row["remote_acknowledged"] for row in outcomes)
        winners.update(policy for policy, row in zip(plan["transport_policies"], outcomes, strict=True)
                       if row["remote_acknowledged"] == best_ack)
        if profile == "confirmation-week":
            limits = outcomes[:2]
            candidate = outcomes[2]
            baseline = max(row["remote_acknowledged"] for row in limits)
            candidate_ack = candidate["remote_acknowledged"]
            noninferior = (candidate_ack >= baseline and candidate["local_done"] >= max(r["local_done"] for r in limits)
                           and candidate["local_refused"] + candidate["remote_refused"] <=
                           min(r["local_refused"] + r["remote_refused"] for r in limits))
            margin = baseline > 0 and candidate_ack * 10 >= baseline * 11
            verdicts.append({"population": pop, "share": share, "rate": rate, "stronger_control_acknowledged": str(baseline),
                             "candidate_acknowledged": str(candidate_ack), "noninferior": noninferior, "margin_met": margin})
    passing = all(row["noninferior"] for row in verdicts) and sum(row["margin_met"] for row in verdicts) >= 4
    return {"schema": plan["schema"], "decision": "PASS_MODEL_ONLY" if passing else "NO-GO_MODEL_CANDIDATE",
            "plan_sha256": sha256(PLAN.read_bytes()).hexdigest(), "native_anchor": native,
            "matched_scenarios": len(tasks), "policy_runs": len(rows), "populations": len(plan["populations"]),
            "outcomes_tied_for_most_acknowledged": dict(winners), "confirmation": verdicts,
            "columns": ["population", "machine_share", "machine_rate", "profile", "ticks", "policy", *COUNTS], "rows": rows}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--native-report", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", type=Path)
    group.add_argument("--verify", type=Path)
    args = parser.parse_args()
    plan = json.loads(PLAN.read_bytes())
    result = campaign(plan, anchor(plan, args.native_report))
    data = (json.dumps(result, separators=(",", ":"), sort_keys=True) + "\n").encode()
    require(len(data) <= MAX_REPORT, "the complete model receipt exceeds its declared byte budget")
    if args.verify:
        require(args.verify.stat().st_size <= MAX_REPORT and args.verify.read_bytes() == data, "exact regeneration differs")
    else:
        with args.output.open("xb") as stream:
            stream.write(data)
    print(result["decision"], result["policy_runs"], sha256(data).hexdigest())


if __name__ == "__main__":
    main()
