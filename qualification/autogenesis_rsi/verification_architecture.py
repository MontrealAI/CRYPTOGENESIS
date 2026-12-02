"""Matched, loopback-only study of two verification-program architectures."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from http.client import HTTPConnection
from itertools import product
import json
from pathlib import Path
from random import Random
import re
import subprocess
from time import monotonic

BUDGET = 5
SEEDS = (436621, 436623, 436627)
DOMAINS = {
    "source-restoration": (
        ("manifest", "signed_archive", "archive_replay", "pinned_anchor", "replica_a", "replica_b", "scope"),
        "Authorize only after manifest, signed archive, replay, anchor, and scope are established and at least one replica is available.",
    ),
    "reviewer-corroboration": (
        ("scope", "docket", "source_replay", "node_a", "node_b", "node_c", "shared_ab"),
        "Authorize only with scope, docket, source replay, and two eligible reviewing nodes. When A and B share an administrator they count as one.",
    ),
}
ARMS = ("adaptive-tree", "composed-certificates")


def oracle(domain, world):
    if domain == "source-restoration":
        return all(world[name] for name in ("manifest", "signed_archive", "archive_replay", "pinned_anchor", "scope")) \
            and any(world[name] for name in ("replica_a", "replica_b"))
    if not all(world[name] for name in ("scope", "docket", "source_replay")):
        return False
    reviewer_count = sum(world[name] for name in ("node_a", "node_b", "node_c"))
    if world["shared_ab"] and world["node_a"] and world["node_b"]:
        reviewer_count -= 1
    return reviewer_count >= 2


def workload(domain, seed):
    names, _ = DOMAINS[domain]
    rng = Random(seed)
    worlds = [dict(zip(names, bits, strict=True)) for bits in product((False, True), repeat=len(names))]
    selected = rng.sample(worlds, 64)
    return [(world, frozenset(name for name in names if rng.randrange(5))) for world in selected]


def exact(domain):
    names, _ = DOMAINS[domain]
    worlds = tuple(product((False, True), repeat=len(names)))
    targets = tuple(oracle(domain, dict(zip(names, row, strict=True))) for row in worlds)

    @cache
    def solve(live, eligible, left):
        answers = {targets[i] for i in live}
        if len(answers) == 1:
            return len(live), 0, answers.pop()
        best = (0, 0, None)
        if left == 0:
            return best
        for column in eligible:
            low, high = (tuple(i for i in live if worlds[i][column] is bit) for bit in (False, True))
            if not low or not high:
                continue
            remaining = tuple(j for j in eligible if j != column)
            branches = [solve(side, remaining, left - 1) for side in (low, high)]
            candidate = (sum(x[0] for x in branches), sum(x[1] for x in branches) - len(live),
                         [names[column], branches[0][2], branches[1][2]])
            if candidate[:2] > best[:2]:
                best = candidate
        return best

    return lambda allowed, budget: solve(tuple(range(len(worlds))),
                                        tuple(i for i, name in enumerate(names) if name in allowed), budget)[2]


def validate(plan, arm, names):
    if arm == "adaptive-tree":
        def walk(node, depth):
            if node is None or type(node) is bool:
                return 1
            if (depth >= 7 or type(node) is not list or len(node) != 3
                    or type(node[0]) is not str or node[0] not in names):
                raise ValueError("invalid decision node")
            return 1 + walk(node[1], depth + 1) + walk(node[2], depth + 1)
        if walk(plan, 0) > 63:
            raise ValueError("decision tree too large")
        return
    if type(plan) is not dict or set(plan) != {"support", "refute"}:
        raise ValueError("expected certificate families")
    for terms in plan.values():
        if type(terms) is not list or len(terms) > 24:
            raise ValueError("too many terms")
        for conjunction in terms:
            if type(conjunction) is not dict or not conjunction or not set(conjunction) <= set(names) \
                    or any(type(v) is not bool for v in conjunction.values()):
                raise ValueError("invalid evidence term")


def evaluate(plan, arm, world, allowed, budget=BUDGET):
    observed = {}

    def read(name):
        if name in observed:
            return observed[name]
        if name not in allowed or len(observed) >= budget:
            return None
        observed[name] = world[name]
        return observed[name]

    if arm == "adaptive-tree":
        while type(plan) is list:
            name, low, high = plan
            value = read(name)
            if value is None:
                return None, len(observed)
            plan = high if value else low
        return plan, len(observed)
    terms = [(len(term), group, tuple(sorted(term.items()))) for group, family in plan.items() for term in family]
    for _, group, term in sorted(terms):
        if all(name in allowed for name, _ in term) and all(read(name) is bit for name, bit in term):
            return group == "support", len(observed)
    return None, len(observed)


def score(domain, arm, plan, cases):
    counts = dict(correct=0, false_support=0, false_refutation=0, abstained=0, probes=0)
    for world, allowed in cases:
        selected = plan(allowed, BUDGET) if callable(plan) else plan
        value, probes = evaluate(selected, arm, world, allowed)
        counts["probes"] += probes
        truth = oracle(domain, world)
        metric = "abstained" if value is None else "correct" if value is truth \
            else "false_support" if value else "false_refutation"
        counts[metric] += 1
    return counts


def preflight():
    trials = {}
    for domain, (names, _) in DOMAINS.items():
        incumbent = exact(domain)
        all_worlds = [(dict(zip(names, row, strict=True)), set(names))
                      for row in product((False, True), repeat=len(names))]
        for world, allowed in all_worlds:
            assert evaluate(incumbent(allowed, len(names)), ARMS[0], world, allowed, len(names))[0] is oracle(domain, world)
        assert incumbent(frozenset(), BUDGET) is None
        validate({"support": [{names[0]: True}], "refute": [{names[0]: False}]}, ARMS[1], names)
        trials[domain] = {"exhaustive_controls":len(all_worlds), "exact_heldout": [
            score(domain, ARMS[0], incumbent, workload(domain, seed)) for seed in SEEDS[1:]
        ]}
    return {"schema": "autogenesis.verification-architecture.preflight.v1",
            "probes_per_case": BUDGET, "domains": trials, "gpu_inference": False}


def check_devices(ports, pids):
    if len(set(ports)) != 2 or len(set(pids)) != 2:
        raise ValueError("select two separate ports and model server processes")
    def nvidia(query):
        return subprocess.check_output(["nvidia-smi", query, "--format=csv,noheader,nounits"], text=True, timeout=10)
    cards = {uuid for line in nvidia("--query-gpu=uuid,name").splitlines()
             for uuid, name in [line.split(", ", 1)] if name == "NVIDIA TITAN RTX" or name == "TITAN RTX"}
    if len(cards) < 2:
        raise ValueError("two physical TITAN RTX cards must be available")
    apps = [tuple(x.strip() for x in line.split(",")) for line in
            nvidia("--query-compute-apps=gpu_uuid,pid").splitlines() if "," in line]
    devices = [{uuid for uuid, pid in apps if pid == str(value) and uuid in cards} for value in pids]
    if any(len(group) != 1 for group in devices) or devices[0] == devices[1]:
        raise ValueError("each server must already own a different TITAN RTX device")
    sockets = subprocess.check_output(["ss", "-ltnp"], text=True, timeout=10).splitlines()
    for port, pid in zip(ports, pids, strict=True):
        if not any(re.search(rf"\b127\.0\.0\.1:{port}\s", line) and f"pid={pid}," in line for line in sockets):
            raise ValueError("model process is not the declared loopback listener")


def infer(port, key, prompt, round_number):
    body = json.dumps({"messages": [{"role": "user", "content": prompt}], "temperature": 0.5,
                       "seed": round_number + 20261201, "reasoning_effort": "high"}).encode()
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    started = monotonic()
    connection = HTTPConnection("127.0.0.1", port, timeout=480)
    try:
        connection.request("POST", "/v1/chat/completions", body=body, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("loopback model returned a non-success status")
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("model response exceeds its evidence budget")
        result = json.loads(raw)
    finally:
        connection.close()
    content = result["choices"][0]["message"]["content"]
    if not isinstance(content, str) or len(content) > 65536:
        raise ValueError("model returned no bounded verification program")
    model = result.get("model")
    usage = result.get("usage", {})
    if type(model) is not str or not 1 <= len(model) <= 192 or type(usage) is not dict:
        raise ValueError("missing model identity or usage")
    tokens = {field: value for field in ("prompt_tokens", "completion_tokens")
              if type(value := usage.get(field)) is int and value >= 0}
    return json.loads(content), {"model": model, "usage": tokens,
                                 "elapsed_ms": int((monotonic() - started) * 1000)}


def quality(result):
    return (-result["false_support"], -result["false_refutation"], result["correct"], -result["probes"])


def research(ports, pids, key, rounds, output):
    check_devices(ports, pids)
    report = preflight()
    report.update(gpu_inference=True, physical_cards=2, paired_attempts_per_domain=rounds, results={})
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    observed_models = set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        for domain, (names, rule) in DOMAINS.items():
            development = workload(domain, SEEDS[0])
            picked, records = {}, []
            feedback = {arm: None for arm in ARMS}
            for i in range(rounds):
                pending = {}
                for j, arm in enumerate(ARMS):
                    shape = '[factName, falseBranch, trueBranch], with true, false or null leaves' \
                        if j == 0 else '{"support":[{"fact":true}],"refute":[{"fact":false}]} with conjunctions of typed facts'
                    prompt = (f"Construct a data-only verification program for {domain}. {rule} Valid facts: {names}. "
                              f"At most {BUDGET} facts can be read. Some facts are unavailable. Abstain when uncertain. "
                              f"Return exactly a JSON value using {shape}. No code, commentary or Markdown. "
                              f"Previous development counterexample, if any: {feedback[arm]}.")
                    pending[arm] = pool.submit(infer, ports[(i + j) % 2], key, prompt, i)
                for arm, answer in pending.items():
                    try:
                        plan, costs = answer.result(timeout=490)
                        observed_models.add(costs["model"])
                        validate(plan, arm, names)
                        measured = score(domain, arm, plan, development)
                        previous = picked.get(arm)
                        if previous is None or quality(measured) > quality(previous[0]):
                            picked[arm] = (measured, plan)
                        feedback[arm] = next((
                            json.dumps({"previously_authorized_values": {n: w[n] for n in allowed},
                                        "independent_expected": oracle(domain, w)})
                            for w, allowed in development if evaluate(plan, arm, w, allowed)[0] is not None
                            and evaluate(plan, arm, w, allowed)[0] is not oracle(domain, w)
                        ), None)
                        records.append({"round":i,"arm":arm,"valid":True,"candidate":plan,"development":measured,**costs})
                    except (ValueError, OSError, KeyError, TypeError, TimeoutError) as error:
                        records.append({"round":i,"arm":arm,"valid":False,"failure":type(error).__name__})
                (output / (domain + "-attempts.json")).write_text(json.dumps(records, indent=2) + "\n")
            (output / (domain + "-frozen-programs.json")).write_text(json.dumps(picked, indent=2) + "\n")
            report["results"][domain] = {arm: [
                score(domain, arm, picked[arm][1], workload(domain, seed)) for seed in SEEDS[1:]
            ] if arm in picked else None for arm in ARMS}
    check_devices(ports, pids)
    report["matched_model_identity"] = len(observed_models) == 1
    report["scored_as_matched"] = len(observed_models) == 1 and all(
        all(outcomes is not None for outcomes in domain.values()) for domain in report["results"].values())
    (output / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main():
    parser = ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="command", required=True)
    prep = command.add_parser("preflight")
    prep.add_argument("--output", type=Path, required=True)
    run = command.add_parser("run")
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--ports", type=int, nargs=2, default=[39180,39181])
    run.add_argument("--pids", type=int, nargs=2, required=True)
    run.add_argument("--key-file", type=Path)
    run.add_argument("--rounds", type=int, default=12)
    args = parser.parse_args()
    if args.command == "preflight":
        with args.output.open("x") as out:
            print(json.dumps(preflight(), indent=2, sort_keys=True), file=out)
    else:
        if args.rounds < 1 or any(not 1024 <= p <= 65535 for p in args.ports):
            parser.error("provide positive rounds and two loopback model ports")
        key = args.key_file.read_text().strip() if args.key_file else ""
        research(args.ports, args.pids, key, args.rounds, args.output)


if __name__ == "__main__":
    main()
